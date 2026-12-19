import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.backup_frr_configs import backup_configs


class BackupFrrConfigTests(unittest.TestCase):
    def test_creates_private_timestamped_backup_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []

            def runner(command, **kwargs):
                calls.append((command, kwargs))
                node = "router-core-01" if "router-core-01" in command[2] else "router-core-02"
                return CompletedProcess(command, 0, stdout=f"hostname {node}\nrouter ospf\n", stderr="")

            target = backup_configs(
                output_root=Path(directory),
                timestamp="20261219T120000Z",
                runner=runner,
            )

            self.assertEqual(target.name, "20261219T120000Z")
            self.assertEqual(len(calls), 2)
            self.assertEqual(
                (target / "router-core-01.conf").read_text(encoding="utf-8"),
                "hostname router-core-01\nrouter ospf\n",
            )
            manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["read_only"])
            self.assertEqual(len(manifest["routers"]), 2)
            self.assertEqual(len(manifest["routers"][0]["sha256"]), 64)
            self.assertEqual(os.stat(target).st_mode & 0o777, 0o700)
            self.assertEqual(os.stat(target / "router-core-01.conf").st_mode & 0o777, 0o600)
            self.assertEqual(os.stat(target / "manifest.json").st_mode & 0o777, 0o600)

    def test_rejects_unknown_or_duplicate_nodes_before_running_docker(self):
        with tempfile.TemporaryDirectory() as directory:
            def unexpected_runner(*args, **kwargs):
                self.fail("Docker must not be called for invalid node selection")

            for nodes, message in (
                (("router-core-99",), "Unsupported lab node"),
                (("router-core-01", "router-core-01"), "Duplicate router"),
                ((), "at least one router"),
            ):
                with self.subTest(nodes=nodes), self.assertRaisesRegex(ValueError, message):
                    backup_configs(nodes=nodes, output_root=Path(directory), runner=unexpected_runner)

    def test_rejects_path_like_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "UTC format"):
                backup_configs(
                    output_root=Path(directory),
                    timestamp="../latest",
                    runner=lambda *args, **kwargs: self.fail("Docker must not be called"),
                )

    def test_does_not_publish_partial_backup_when_a_router_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = 0

            def runner(command, **kwargs):
                nonlocal calls
                calls += 1
                if calls == 1:
                    return CompletedProcess(command, 0, stdout="hostname CORE-ROUTER-01\n", stderr="")
                return CompletedProcess(command, 1, stdout="", stderr="container is not running")

            with self.assertRaisesRegex(RuntimeError, "container is not running"):
                backup_configs(
                    output_root=Path(directory),
                    timestamp="20261219T120001Z",
                    runner=runner,
                )

            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_rejects_empty_running_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "configuration is empty"):
                backup_configs(
                    nodes=("router-core-01",),
                    output_root=Path(directory),
                    timestamp="20261219T120002Z",
                    runner=lambda command, **kwargs: CompletedProcess(command, 0, stdout="  ", stderr=""),
                )
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_refuses_to_overwrite_an_existing_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = Path(directory) / "20261219T120003Z"
            existing.mkdir()
            with self.assertRaises(FileExistsError):
                backup_configs(
                    nodes=("router-core-01",),
                    output_root=Path(directory),
                    timestamp=existing.name,
                    runner=lambda *args, **kwargs: self.fail("Docker must not be called"),
                )


if __name__ == "__main__":
    unittest.main()
