#!/usr/bin/env python3
"""Read the Kiri project-adoption YAML and emit a safe, actionable plan.

Stdlib only. Never mutates a project unless --write is passed, and even then
refuses to overwrite files it did not create.
"""

import argparse
import json
import os
import pathlib
import re
import sys
from datetime import datetime, timezone
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "project-adoption.yaml"
COMPOSE_NAMES = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")
OTHER_RUNTIME = re.compile(r"orbstack|docker[ -]?desktop|podman|containerd", re.IGNORECASE)


def strip_comment(line):
    quote = None
    for index, char in enumerate(line):
        if char in "\"'" and (index == 0 or line[index - 1] != "\\"):
            if quote is None:
                quote = char
            elif quote == char:
                quote = None
        if char == "#" and quote is None and (index == 0 or line[index - 1].isspace()):
            return line[:index]
    return line


def scalar(value):
    text = value.strip()
    if text == "[]":
        return []
    if text == "{}":
        return {}
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    lowered = text.lower()
    if lowered in ("true", "yes"):
        return True
    if lowered in ("false", "no"):
        return False
    if lowered in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def parse_yaml(text: str) -> dict[str, Any]:
    """Minimal YAML subset: maps, sequences, nested blocks. No anchors/tags."""
    root: dict[str, Any] = {}
    lines = []
    for raw in text.splitlines():
        cleaned = strip_comment(raw).rstrip()
        if cleaned.strip():
            lines.append((len(cleaned) - len(cleaned.lstrip()), cleaned.strip(), raw))
    stack: list[tuple[int, Any]] = [(-1, root)]
    for index, (indent, content, raw) in enumerate(lines):
        while stack and indent <= stack[-1][0]:
            stack.pop()
        if not stack:
            raise ValueError("invalid indentation at: " + raw)
        parent: Any = stack[-1][1]
        if content.startswith("- "):
            item_text = content[2:].strip()
            if not isinstance(parent, list):
                raise ValueError("sequence outside list at: " + raw)
            if ":" in item_text and not item_text.startswith(("\"", "'")):
                key, _, value = item_text.partition(":")
                item = {key.strip(): scalar(value)}
                parent.append(item)
                stack.append((indent, item))
            else:
                parent.append(scalar(item_text))
            continue
        if ":" not in content:
            raise ValueError("expected key: value at: " + raw)
        key, _, value = content.partition(":")
        key = key.strip()
        if value.strip():
            parent[key] = scalar(value)
        else:
            # Child container type is decided by the next meaningful line.
            child = {}
            if index + 1 < len(lines):
                next_indent, next_content, _ = lines[index + 1]
                if next_indent > indent and next_content.startswith("- "):
                    child = []
            parent[key] = child
            stack.append((indent, child))
    return root


def detect(project):
    root = pathlib.Path(project)
    if not root.is_dir():
        raise SystemExit(f"project directory not found: {root}")
    try:
        entries = list(root.iterdir())
    except OSError as exc:
        raise SystemExit(f"cannot read project directory {root}: {exc}")
    compose = next((name for name in COMPOSE_NAMES if (root / name).exists()), None)
    signals: dict[str, Any] = {
        "has_compose": compose is not None,
        "has_dockerfile": (root / "Dockerfile").exists(),
        "has_package_json": (root / "package.json").exists(),
        "no_compose": compose is None,
        "no_dockerfile": not (root / "Dockerfile").exists(),
        "no_package_json": not (root / "package.json").exists(),
    }
    references = []
    for path in entries:
        if path.is_file() and path.suffix.lower() in (".md", ".yml", ".yaml", ".toml", ".json", ".txt"):
            try:
                text = path.read_text(errors="ignore")
            except OSError:
                continue
            if OTHER_RUNTIME.search(text):
                references.append(str(path.name))
    signals["has_other_runtime_reference"] = bool(references)
    signals["other_runtime_files"] = references
    signals["compose_file"] = compose
    return signals


def profile_matches(profile, signals):
    detect = profile.get("detect", {})
    rules = detect.get("any", []) if isinstance(detect, dict) else []
    if isinstance(rules, str):
        rules = [rules]
    return any(bool(signals.get(rule)) for rule in rules) if rules else False


def auto_mode(signals, contract=None):
    profiles = (contract or {}).get("profiles", {})
    if profiles:
        for name in ("migrate", "adopt", "greenfield"):
            profile = profiles.get(name)
            if profile and profile_matches(profile, signals):
                return name

    # Fallback for callers that only pass signals (tests, older integrations).
    if signals["has_other_runtime_reference"]:
        return "migrate"
    if signals["has_compose"] or signals["has_dockerfile"] or signals["has_package_json"]:
        return "adopt"
    return "greenfield"


def resolve_command(command, values, project, compose):
    mapping = {
        "IMAGE": values.get("image", "<image>"),
        "PORT": values.get("port", "<port>"),
        "PROJECT": values.get("project", pathlib.Path(project).name),
        "EXISTING_COMPOSE": compose or values.get("compose", "<compose>"),
    }
    for key, value in mapping.items():
        command = command.replace(key, str(value))
    return command


def project_name(project):
    name = pathlib.Path(project).resolve().name
    return name or "kiri-project"


def build_plan(mode, project, values, contract):
    signals = detect(project)
    selected = mode if mode != "auto" else auto_mode(signals, contract)
    profile = contract.get("profiles", {}).get(selected)
    if not profile:
        raise SystemExit(f"unknown profile: {selected}")
    compose = signals.get("compose_file")
    defaults = contract.get("defaults", {})
    resolved_values = dict(values)
    resolved_values.setdefault("project", project_name(project))
    resolved_values["compose"] = resolved_values.get("compose") or compose or ""
    blockers = [name for name in profile.get("required_values", []) if not resolved_values.get(name)]
    steps = []
    for step in profile.get("steps", []):
        entry = dict(step)
        if "command" in entry:
            entry["command"] = resolve_command(entry["command"], resolved_values, project, compose)
        steps.append(entry)
    verification_source = profile.get("verification", contract.get("verification", []))
    verification = [
        resolve_command(item, resolved_values, project, compose)
        for item in verification_source
    ]
    artifacts = [defaults.get("config_file", "kiri.project.yaml")]
    if selected == "greenfield":
        artifacts.append(defaults.get("overlay_file", "docker-compose.kiri.yaml"))
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "contract": contract.get("name"),
        "mode": selected,
        "intent": profile.get("intent"),
        "project": str(pathlib.Path(project).resolve()),
        "signals": signals,
        "defaults": defaults,
        "required_values": profile.get("required_values", []),
        "blockers": blockers,
        "steps": steps,
        "safety": contract.get("safety", {}),
        "verification": verification,
        "artifacts": artifacts,
    }


GENERATED_MARKER = "generated by kiri_apply.py"


def yaml_scalar(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    unsafe = (
        not text
        or text.strip() != text
        or text.lower() in {"null", "true", "false", "yes", "no", "~"}
        or re.fullmatch(r"-?\d+(?:\.\d+)?", text) is not None
        or re.search(r"""[:#\[\]{},&*!|>'"%@`]""", text)
    )
    return json.dumps(text, ensure_ascii=False) if unsafe else text


def dump_yaml(value, indent=0):
    pad = "  " * indent
    lines = []
    if isinstance(value, dict):
        for key, val in value.items():
            if isinstance(val, (dict, list)) and val:
                lines.append(f"{pad}{key}:")
                lines.extend(dump_yaml(val, indent + 1))
            else:
                lines.append(f"{pad}{key}: {yaml_scalar(val)}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item:
                first = True
                for key, val in item.items():
                    prefix = f"{pad}- " if first else f"{pad}  "
                    if isinstance(val, (dict, list)) and val:
                        lines.append(f"{prefix}{key}:")
                        lines.extend(dump_yaml(val, indent + 2))
                    else:
                        lines.append(f"{prefix}{key}: {yaml_scalar(val)}")
                    first = False
            else:
                lines.append(f"{pad}- {yaml_scalar(item)}")
    return lines


def can_write(path, force):
    if not path.exists():
        return True, None
    if not force:
        return False, f"{path.name} exists; use --force only for files generated by this tool"
    try:
        content = path.read_text(errors="ignore")
    except OSError as exc:
        return False, f"{path.name} cannot be read: {exc}"
    if GENERATED_MARKER not in content:
        return False, f"{path.name} was not generated by this tool; refusing to overwrite"
    return True, None


def write_artifacts(plan, project, contract, values, force):
    root = pathlib.Path(project)
    config_name = contract.get("defaults", {}).get("config_file", "kiri.project.yaml")
    overlay_name = contract.get("defaults", {}).get("overlay_file", "docker-compose.kiri.yaml")
    written = []
    warnings = []
    config = root / config_name
    allowed, warning = can_write(config, force)
    if not allowed:
        return written, [warning]
    payload = {
        "version": contract.get("version", 1),
        "name": contract.get("name"),
        "mode": plan["mode"],
        "project": plan["project"],
        "context": contract.get("defaults", {}).get("context", "kiri"),
        "compose_project": values.get("project") or project_name(project),
        "values": values,
        "steps": plan["steps"],
        "verification": plan["verification"],
    }
    config.write_text(f"# {GENERATED_MARKER}\n" + "\n".join(dump_yaml(payload)) + "\n")
    written.append(config_name)

    if plan["mode"] == "greenfield" and values.get("image") and values.get("port"):
        overlay = root / overlay_name
        allowed, warning = can_write(overlay, force)
        if not allowed:
            return written, [warning]
        text = (
            "services:\n"
            "  app:\n"
            f"    image: {values['image']}\n"
            "    ports:\n"
            f"      - \"{values['port']}:8080\"\n"
            "    restart: unless-stopped\n"
        )
        overlay.write_text(f"# {GENERATED_MARKER}\n" + text)
        written.append(overlay_name)
    return written, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".", help="project directory")
    parser.add_argument("--mode", choices=("auto", "greenfield", "adopt", "migrate"), default="auto")
    parser.add_argument("--image", help="image name for greenfield")
    parser.add_argument("--port", help="host port for greenfield")
    parser.add_argument("--migration-target", help="engine being migrated from")
    parser.add_argument("--compose", help="existing compose file for adopt/migrate")
    parser.add_argument("--write", action="store_true", help="write kiri.project.yaml")
    parser.add_argument("--force", action="store_true", help="overwrite files created by this tool")
    parser.add_argument("--contract", default=str(TEMPLATE))
    args = parser.parse_args()

    contract = parse_yaml(pathlib.Path(args.contract).read_text())
    values = {
        "image": args.image,
        "port": args.port,
        "migration_target": args.migration_target,
        "compose": args.compose,
        "project": project_name(args.project),
    }
    plan = build_plan(args.mode, args.project, values, contract)
    result: dict[str, Any] = {"plan": plan}
    if args.write:
        if plan["blockers"]:
            result["write_error"] = "missing required values: " + ", ".join(plan["blockers"])
        else:
            written, result["write_warnings"] = write_artifacts(
                plan, args.project, contract, values, args.force
            )
            result["written"] = written
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
