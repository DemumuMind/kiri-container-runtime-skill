"""Single access point for secrets used by the Kiri skill.

Resolution order:
1. process environment (CI injects GITHUB_TOKEN from the GitHub token)
2. one local env file: KIRI_ENV_FILE, or .env next to the skill root

No secret is written to disk by this module, and no caller should print a
secret. The only GitHub credential the skill needs is a token for
api.github.com; it is never sent to other hosts.
"""

import os
import pathlib

SKILL_ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_ENV_FILE = SKILL_ROOT / ".env"
ENV_FILE_VAR = "KIRI_ENV_FILE"


def env_file_path():
    configured = os.environ.get(ENV_FILE_VAR)
    return pathlib.Path(configured) if configured else DEFAULT_ENV_FILE


def load_env_file(path=None):
    """Load KEY=VALUE pairs into os.environ without overriding real env vars."""
    env_path = pathlib.Path(path) if path else env_file_path()
    if not env_path.is_file():
        return False
    try:
        lines = env_path.read_text(errors="ignore").splitlines()
    except OSError:
        return False
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or not key:
            continue
        value = value.strip().strip("'\"")
        if key not in os.environ:
            os.environ[key] = value
    return True


def get(name, default=None):
    load_env_file()
    return os.environ.get(name, default)


def github_token():
    load_env_file()
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
