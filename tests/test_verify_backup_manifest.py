import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.verify_backup_manifest import verify_backup


class VerifyBackupManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.backup = self.root / "20261219T120000Z"
        self.backup.mkdir()
        os.chmod(self.backup, 0o700)
        self.config = "hostname CORE-ROUTER-01\nrouter ospf\n"
        (self.backup / "router-core-01.conf").write_text(self.config, encoding="utf-8")
        os.chmod(self.backup / "router-core-01.conf", 0o600)
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self, checksum=None, filename="router-core-01.conf", node="router-core-01"):
        digest = checksum or hashlib.sha256(self.config.encode("utf-8")).hexdigest()
        manifest = {
            "created_at": self.backup.name,
            "source": "docker exec <container> vtysh -c 'show running-config'",
            "read_only": True,
            "routers": [{"node": node, "file": filename, "sha256": digest}],
        }
        path = self.backup / "manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        os.chmod(path, 0o600)

    def test_valid_snapshot_passes_hash_and_permission_checks(self):
        self.assertEqual(verify_backup(self.backup), [])

    def test_modified_configuration_fails_checksum_validation(self):
        (self.backup / "router-core-01.conf").write_text("hostname CHANGED\n", encoding="utf-8")
        errors = verify_backup(self.backup)
        self.assertTrue(any("SHA-256 mismatch" in error for error in errors))

    def test_rejects_manifest_path_traversal(self):
        self.write_manifest(filename="../outside.conf")
        errors = verify_backup(self.backup)
        self.assertTrue(any("file must be named" in error for error in errors))

    def test_rejects_unsupported_router(self):
        self.write_manifest(node="router-core-99", filename="router-core-99.conf")
        errors = verify_backup(self.backup)
        self.assertTrue(any("unsupported router" in error for error in errors))

    def test_rejects_unexpected_config_files(self):
        (self.backup / "router-core-02.conf").write_text("hostname unexpected\n", encoding="utf-8")
        os.chmod(self.backup / "router-core-02.conf", 0o600)
        errors = verify_backup(self.backup)
        self.assertTrue(any("unexpected configuration file" in error for error in errors))

    def test_rejects_overly_permissive_backup_files(self):
        os.chmod(self.backup / "router-core-01.conf", 0o644)
        errors = verify_backup(self.backup)
        self.assertTrue(any("permissions must be 0600" in error for error in errors))

    def test_rejects_overly_permissive_backup_directory(self):
        os.chmod(self.backup, 0o755)
        errors = verify_backup(self.backup)
        self.assertTrue(any("directory permissions must be 0700" in error for error in errors))

    def test_rejects_symlinked_configuration(self):
        original = self.backup / "router-core-01.conf"
        original.unlink()
        outside = self.root / "outside.conf"
        outside.write_text(self.config, encoding="utf-8")
        original.symlink_to(outside)
        errors = verify_backup(self.backup)
        self.assertTrue(any("not a regular file" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
