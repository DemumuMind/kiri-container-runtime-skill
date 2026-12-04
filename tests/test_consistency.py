"""Executable consistency contract for one source of truth."""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = [path for path in (ROOT / "README.md", ROOT / "README.ru.md", ROOT / "SKILL.md") if path.is_file()]
DOCS.extend(sorted((ROOT / "references").glob("*.md")))
UPSTREAM_VERSION = re.compile(r"(?<![\d.])0\.\d+\.\d+\b")


class DocsContractTests(unittest.TestCase):
    def test_no_hardcoded_upstream_version_in_docs(self):
        offenders = []
        for path in DOCS:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if UPSTREAM_VERSION.search(line):
                    offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
        self.assertEqual(offenders, [])

    def test_secret_location_is_unambiguous(self):
        text = (ROOT / "references" / "integrations.md").read_text(encoding="utf-8")
        self.assertNotIn("never in the skill", text)
        self.assertIn("KIRI_ENV_FILE", text)

    def test_skill_references_exist(self):
        missing = []
        for name in ("SKILL.md", "README.md", "README.ru.md"):
            path = ROOT / name
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            for match in re.findall(r"`((?:references|scripts|templates|tests)/[^`]+)`", text):
                if "<" in match or "*" in match:
                    continue
                if not (ROOT / match).exists():
                    missing.append(f"{name}: {match}")
        self.assertEqual(missing, [])


class CiContractTests(unittest.TestCase):
    def test_live_and_template_call_one_reusable_workflow(self):
        live = ROOT / ".github" / "workflows" / "kiri-smoke.yml"
        template = ROOT / "templates" / "github-actions.yml"
        reusable = ROOT / ".github" / "workflows" / "kiri-smoke-reusable.yml"
        if not live.is_file() or not template.is_file():
            self.skipTest("repository-only workflow files are not installed with the skill")

        self.assertTrue(reusable.is_file(), "missing reusable workflow")
        self.assertIn("uses: ./.github/workflows/kiri-smoke-reusable.yml", live.read_text(encoding="utf-8"))
        self.assertIn(
            "uses: DemumuMind/kiri-container-runtime-skill/.github/workflows/kiri-smoke-reusable.yml@main",
            template.read_text(encoding="utf-8"),
        )
        self.assertIn("workflow_call:", reusable.read_text(encoding="utf-8"))


class ScriptContractTests(unittest.TestCase):
    def test_brief_uses_normal_sibling_import(self):
        text = (ROOT / "scripts" / "kiri_brief.py").read_text(encoding="utf-8")
        self.assertNotIn("importlib.util", text)
        self.assertIn("import kiri_facts", text)

    def test_workflow_uses_the_apply_contract_path(self):
        text = (ROOT / "scripts" / "kiri_workflow.py").read_text(encoding="utf-8")
        self.assertNotIn("CONTRACT = ROOT", text)
        self.assertIn("kiri_apply.TEMPLATE", text)


if __name__ == "__main__":
    unittest.main()
