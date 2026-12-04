"""Tests for the create/test/debug/optimize workflow planner (stdlib only)."""

import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("kiri_workflow", ROOT / "scripts" / "kiri_workflow.py")
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load kiri_workflow.py")
workflow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(workflow)


class WorkflowTests(unittest.TestCase):
    def test_all_tasks_have_steps_and_verification(self):
        with tempfile.TemporaryDirectory() as folder:
            for task in ("create", "test", "debug", "optimize"):
                report = workflow.plan(task, folder)
                self.assertEqual(report["task"], task)
                self.assertTrue(report["steps"])
                self.assertTrue(report["verification"])
                self.assertEqual(report["project_name"], pathlib.Path(folder).name)

    def test_test_plan_builds_runnable_image_and_uses_command(self):
        with tempfile.TemporaryDirectory() as folder:
            report = workflow.plan("test", folder, image="demo:test", command="pytest -q")
            commands = "\n".join(step["command"] for step in report["steps"])
            self.assertIn("build --load -t demo:test", commands)
            self.assertIn("run --rm demo:test pytest -q", commands)

    def test_debug_plan_covers_logs_shell_and_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            commands = "\n".join(step["command"] for step in workflow.plan("debug", folder)["steps"])
            self.assertIn("logs --tail 200", commands)
            self.assertIn("exec -it", commands)
            self.assertIn("kiri diag logs --errors", commands)

    def test_optimize_plan_uses_builder_scan_and_stats(self):
        with tempfile.TemporaryDirectory() as folder:
            commands = "\n".join(step["command"] for step in workflow.plan("optimize", folder)["steps"])
            self.assertIn("kiri builder", commands)
            self.assertIn("kiri scan --json", commands)
            self.assertIn("stats --no-stream", commands)

    def test_create_uses_detected_compose(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "docker-compose.yml").write_text("services: {}\n")
            report = workflow.plan("create", folder, image="demo:dev", port="8080")
            self.assertEqual(report["compose"], "docker-compose.yml")
            self.assertEqual(report["mode"], "adopt")
            self.assertEqual(report["blockers"], [])
            self.assertIn("--image demo:dev", report["steps"][2]["command"])
            self.assertIn("--port 8080", report["steps"][2]["command"])

    def test_create_without_compose_does_not_invent_overlay(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "Dockerfile").write_text("FROM alpine\n")
            report = workflow.plan("create", folder)
            self.assertEqual(report["mode"], "adopt")
            self.assertIn("compose", report["blockers"])
            self.assertEqual(report["compose"], "<compose file>")
            self.assertNotIn("docker-compose.kiri.yaml", report["steps"][3]["command"])
            self.assertIn("--compose", report["steps"][3]["notes"])

    def test_create_with_explicit_compose_clears_blocker(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "Dockerfile").write_text("FROM alpine\n")
            report = workflow.plan("create", folder, compose="custom-compose.yml")
            self.assertEqual(report["mode"], "adopt")
            self.assertEqual(report["blockers"], [])
            self.assertEqual(report["compose"], "custom-compose.yml")
            self.assertIn("--compose custom-compose.yml", report["steps"][2]["command"])

    def test_create_with_explicit_migration_target_clears_blocker(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "docker-compose.yml").write_text("services: {}\n")
            (root / "README.md").write_text("old Podman workflow\n")
            report = workflow.plan("create", folder, migration_target="podman")
            self.assertEqual(report["mode"], "migrate")
            self.assertEqual(report["blockers"], [])
            self.assertIn("--migration-target podman", report["steps"][2]["command"])

    def test_non_create_tasks_do_not_report_adoption_blockers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "Dockerfile").write_text("FROM alpine\n")
            for task in ("test", "debug", "optimize"):
                report = workflow.plan(task, folder)
                self.assertIsNone(report["mode"])
                self.assertEqual(report["blockers"], [])

    def test_create_greenfield_uses_generated_overlay(self):
        with tempfile.TemporaryDirectory() as folder:
            report = workflow.plan("create", folder, image="demo:dev", port="8080")
            self.assertEqual(report["mode"], "greenfield")
            self.assertEqual(report["blockers"], [])
            self.assertEqual(report["compose"], "docker-compose.kiri.yaml")


if __name__ == "__main__":
    unittest.main()
