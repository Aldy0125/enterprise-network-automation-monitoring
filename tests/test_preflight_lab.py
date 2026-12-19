import sys
import unittest
from pathlib import Path
from subprocess import CompletedProcess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.preflight_lab import REQUIRED_IMAGES, run_preflight


class PreflightLabTests(unittest.TestCase):
    def test_reports_missing_binaries_without_running_commands(self):
        checks = run_preflight(which=lambda name: None, runner=lambda *args, **kwargs: self.fail("must not run"))
        self.assertEqual([item.status for item in checks], ["FAIL", "FAIL", "WARN"])
        self.assertIn("executable not found", checks[0].detail)

    def test_docker_daemon_failure_skips_image_inspection(self):
        calls = []

        def runner(command, **kwargs):
            calls.append(command)
            if command == ["docker", "--version"]:
                return CompletedProcess(command, 0, stdout="Docker version 28.0.0", stderr="")
            if command == ["containerlab", "version"]:
                return CompletedProcess(command, 0, stdout="containerlab version 0.80.0", stderr="")
            return CompletedProcess(command, 1, stdout="", stderr="Cannot connect to Docker daemon")

        checks = run_preflight(which=lambda name: f"/usr/bin/{name}", runner=runner)
        self.assertEqual(calls[-1], ["docker", "info", "--format", "{{.ServerVersion}}"])
        self.assertFalse(any(command[:3] == ["docker", "image", "inspect"] for command in calls))
        self.assertEqual(next(item.status for item in checks if item.name == "docker daemon"), "FAIL")
        self.assertEqual(next(item.status for item in checks if item.name == "container images"), "WARN")

    def test_missing_images_are_warnings_and_never_pulled_automatically(self):
        calls = []

        def runner(command, **kwargs):
            calls.append(command)
            if command[:3] == ["docker", "image", "inspect"]:
                return CompletedProcess(command, 1, stdout="", stderr="No such image")
            return CompletedProcess(command, 0, stdout="available", stderr="")

        checks = run_preflight(which=lambda name: f"/usr/bin/{name}", runner=runner)
        image_checks = [item for item in checks if item.name.startswith("image ")]
        self.assertEqual(len(image_checks), len(REQUIRED_IMAGES))
        self.assertTrue(all(item.status == "WARN" for item in image_checks))
        self.assertFalse(any(command[:2] == ["docker", "pull"] for command in calls))
        self.assertFalse(any(command[:2] == ["containerlab", "deploy"] for command in calls))

    def test_all_local_prerequisites_present(self):
        def runner(command, **kwargs):
            if command[:3] == ["docker", "image", "inspect"]:
                return CompletedProcess(command, 0, stdout="sha256:abc123", stderr="")
            return CompletedProcess(command, 0, stdout="version 1.0", stderr="")

        checks = run_preflight(which=lambda name: f"/usr/bin/{name}", runner=runner)
        self.assertTrue(all(item.status == "PASS" for item in checks))


if __name__ == "__main__":
    unittest.main()
