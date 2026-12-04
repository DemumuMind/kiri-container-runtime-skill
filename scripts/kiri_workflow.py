#!/usr/bin/env python3
"""Return a reusable create/test/debug/optimize plan for a Kiri project.

Stdlib only. The plan is a JSON document with ordered steps, gates and
verification. It does not run commands, change the project, or print secrets.
"""

import argparse
import json
import pathlib
import shlex
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import kiri_apply  # noqa: E402

CONTRACT = ROOT / "templates" / "project-adoption.yaml"
DEFAULT_OVERLAY = "docker-compose.kiri.yaml"
UNRESOLVED_COMPOSE = "<compose file>"


def q(value):
    return shlex.quote(str(value))


def project_name(project):
    return kiri_apply.project_name(project)


def adoption_plan(project, image, port, compose=None, migration_target=None):
    contract = kiri_apply.parse_yaml(CONTRACT.read_text())
    values = {
        "image": image,
        "port": port,
        "compose": compose,
        "migration_target": migration_target,
    }
    return kiri_apply.build_plan("auto", project, values, contract)


def selected_compose(given, signals, mode):
    if given:
        return given
    detected = signals.get("compose_file")
    if detected:
        return detected
    if mode == "greenfield":
        return DEFAULT_OVERLAY
    return UNRESOLVED_COMPOSE


def selected_image(project, given):
    return given or f"{project_name(project)}:dev"


def plan(task, project, image=None, compose=None, command=None, port=None, migration_target=None):
    signals = kiri_apply.detect(project)
    name = project_name(project)
    image_name = selected_image(project, image)
    mode = None
    blockers = []
    compose_file = compose or signals.get("compose_file") or DEFAULT_OVERLAY
    if task == "create":
        adoption = adoption_plan(project, image, port, compose, migration_target)
        mode = adoption["mode"]
        blockers = adoption["blockers"]
        compose_file = selected_compose(compose, signals, mode)
    test_command = command or "<test command>"
    base = "docker --context kiri"
    common_start = {
        "name": "Read the current stage",
        "command": "python3 <skill_dir>/scripts/kiri_brief.py",
        "gate": "stage is readable and blockers are named",
    }

    if task == "create":
        write_values = ""
        if image:
            write_values += f" --image {q(image)}"
        if port:
            write_values += f" --port {q(port)}"
        if compose:
            write_values += f" --compose {q(compose)}"
        if migration_target:
            write_values += f" --migration-target {q(migration_target)}"
        steps = [
            common_start,
            {
                "name": "Plan project adoption",
                "command": "python3 <skill_dir>/scripts/kiri_apply.py --project . --mode auto",
                "gate": f"mode is {mode}; blockers: {', '.join(blockers) if blockers else 'none'}",
            },
            {
                "name": "Write the contract after blockers are resolved",
                "command": f"python3 <skill_dir>/scripts/kiri_apply.py --project . --mode auto --write{write_values}",
                "gate": "blockers are empty and kiri.project.yaml exists",
            },
            {
                "name": "Build and start the stack",
                "command": f"{base} compose -p {q(name)} -f {q(compose_file)} up -d --build",
                "gate": "compose ps shows the expected services",
                "notes": (
                    "Greenfield uses the generated overlay. Adopt and migrate must pass "
                    "--compose when no compose file is detected; never invent one."
                ),
            },
        ]
        verification = [
            "python3 <skill_dir>/scripts/kiri_brief.py",
            "bash <skill_dir>/scripts/kiri-doctor.sh",
            f"{base} compose -p {q(name)} -f {q(compose_file)} ps",
        ]

    elif task == "test":
        steps = [
            common_start,
            {
                "name": "Build a runnable test image",
                "command": f"{base} build --load -t {q(image_name)} .",
                "gate": f"{base} image inspect {q(image_name)} exits 0",
            },
            {
                "name": "Run the test command",
                "command": f"{base} run --rm {q(image_name)} {test_command}",
                "gate": "test command exits 0",
            },
            {
                "name": "Verify the image is local",
                "command": f"{base} image inspect {q(image_name)}",
                "gate": "one image record is returned",
            },
        ]
        verification = [
            f"{base} image inspect {q(image_name)}",
            "python3 <skill_dir>/scripts/kiri_brief.py",
        ]

    elif task == "debug":
        steps = [
            common_start,
            {
                "name": "List containers and health",
                "command": f"{base} ps -a --format 'table {{{{.Names}}}}\\t{{{{.Image}}}}\\t{{{{.Status}}}}'",
                "gate": "the failing service is identified",
            },
            {
                "name": "Read recent logs",
                "command": f"{base} logs --tail 200 <service>",
                "gate": "the first error or restart cause is identified",
            },
            {
                "name": "Open a shell only when needed",
                "command": f"{base} exec -it <service> sh",
                "gate": "the process, files or network are inspected without changing state",
            },
            {
                "name": "Read Kiri diagnostics",
                "command": "kiri diag logs --errors -n 100",
                "gate": "severity lines are separated from warnings",
            },
            {
                "name": "Collect a redacted report",
                "command": "kiri diag report --out <path>",
                "gate": "the report path is recorded",
            },
        ]
        verification = [
            f"{base} ps -a",
            f"{base} stats --no-stream",
            "kiri diag logs --errors -n 50",
            "python3 <skill_dir>/scripts/kiri_brief.py",
        ]

    elif task == "optimize":
        steps = [
            common_start,
            {
                "name": "Choose the build path",
                "command": "kiri builder",
                "gate": "Forge or BuildKit is selected deliberately",
            },
            {
                "name": "Build the candidate image",
                "command": f"kiri build -t {q(image_name)} .",
                "gate": "the build completes; use docker --context kiri build --load when BuildKit output must be local",
            },
            {
                "name": "Inspect image and history",
                "command": f"{base} image inspect {q(image_name)}",
                "gate": "size and layers are recorded",
            },
            {
                "name": "Measure runtime resources",
                "command": f"{base} stats --no-stream",
                "gate": "CPU, memory and I/O are recorded",
            },
            {
                "name": "Scan the image",
                "command": f"kiri scan --json {q(image_name)}",
                "gate": "the scan report is stored or summarized",
            },
            {
                "name": "Check disk usage",
                "command": f"{base} system df",
                "gate": "reclaimable space is quantified",
            },
        ]
        verification = [
            f"{base} image inspect {q(image_name)}",
            f"{base} stats --no-stream",
            f"kiri scan --json {q(image_name)}",
            f"{base} system df",
        ]
    else:
        raise SystemExit(f"unknown task: {task}")

    return {
        "task": task,
        "project": str(pathlib.Path(project).resolve()),
        "project_name": name,
        "mode": mode,
        "blockers": blockers,
        "image": image_name,
        "compose": compose_file,
        "signals": signals,
        "steps": steps,
        "verification": verification,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True, choices=("create", "test", "debug", "optimize"))
    parser.add_argument("--project", default=".")
    parser.add_argument("--image")
    parser.add_argument("--compose")
    parser.add_argument("--command", dest="test_command")
    parser.add_argument("--port")
    parser.add_argument("--migration-target")
    args = parser.parse_args()
    print(json.dumps(
        plan(
            args.task,
            args.project,
            args.image,
            args.compose,
            args.test_command,
            args.port,
            args.migration_target,
        ),
        indent=2,
        ensure_ascii=False,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
