"""Tests for the single secret-access module (stdlib only)."""

import importlib.util
import os
import pathlib
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("kiri_secrets", ROOT / "scripts" / "kiri_secrets.py")
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load kiri_secrets.py")
secrets = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(secrets)


class SecretAccessTests(unittest.TestCase):
    def test_env_file_is_loaded_and_real_env_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            env_file = pathlib.Path(folder) / "secrets.env"
            env_file.write_text("GITHUB_TOKEN=from-file\nGH_TOKEN=from-gh\n")
            with mock.patch.dict(os.environ, {"KIRI_ENV_FILE": str(env_file)}, clear=False):
                os.environ.pop("GITHUB_TOKEN", None)
                os.environ.pop("GH_TOKEN", None)
                self.assertEqual(secrets.github_token(), "from-file")
                os.environ["GITHUB_TOKEN"] = "from-process"
                self.assertEqual(secrets.github_token(), "from-process")

    def test_missing_secret_is_none(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.dict(os.environ, {"KIRI_ENV_FILE": str(pathlib.Path(folder) / "missing.env")}, clear=False):
                os.environ.pop("GITHUB_TOKEN", None)
                os.environ.pop("GH_TOKEN", None)
                self.assertIsNone(secrets.github_token())


if __name__ == "__main__":
    unittest.main()
