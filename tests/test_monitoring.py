import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.validate_monitoring import validate_monitoring


class MonitoringValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / "netauto" / "monitoring", self.root / "netauto" / "monitoring")
        (self.root / "inventory").mkdir()
        shutil.copy2(ROOT / "inventory" / "lab_hosts.yml", self.root / "inventory" / "lab_hosts.yml")

    def tearDown(self):
        self.temp.cleanup()

    @property
    def monitoring(self):
        return self.root / "netauto" / "monitoring"

    def read_yaml(self, path):
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    def write_yaml(self, path, document):
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")

    def test_repository_monitoring_configuration_passes(self):
        self.assertEqual(validate_monitoring(self.root), [])

    def test_rejects_docker_socket_mount(self):
        path = self.monitoring / "docker-compose.yml"
        compose = self.read_yaml(path)
        compose["services"]["prometheus"]["volumes"].append("/var/run/docker.sock:/var/run/docker.sock")
        self.write_yaml(path, compose)
        errors = validate_monitoring(self.root)
        self.assertTrue(any("Docker socket" in error for error in errors))

    def test_rejects_non_loopback_dashboard_port(self):
        path = self.monitoring / "docker-compose.yml"
        compose = self.read_yaml(path)
        compose["services"]["grafana"]["ports"] = ["3000:3000"]
        self.write_yaml(path, compose)
        errors = validate_monitoring(self.root)
        self.assertTrue(any("loopback only" in error for error in errors))

    def test_rejects_icmp_targets_outside_inventory(self):
        path = self.monitoring / "prometheus" / "prometheus.yml"
        config = self.read_yaml(path)
        config["scrape_configs"][1]["static_configs"][0]["targets"] = ["192.0.2.10"]
        self.write_yaml(path, config)
        errors = validate_monitoring(self.root)
        self.assertTrue(any("exactly match router management IPs" in error for error in errors))

    def test_rejects_unpinned_container_image(self):
        path = self.monitoring / "docker-compose.yml"
        compose = self.read_yaml(path)
        compose["services"]["grafana"]["image"] = "grafana/grafana:latest"
        self.write_yaml(path, compose)
        errors = validate_monitoring(self.root)
        self.assertTrue(any("explicit pinned tag" in error for error in errors))

    def test_rejects_missing_dashboard_metric(self):
        path = self.monitoring / "grafana" / "dashboards" / "network-availability.json"
        dashboard = json.loads(path.read_text(encoding="utf-8"))
        dashboard["panels"] = dashboard["panels"][:1]
        path.write_text(json.dumps(dashboard), encoding="utf-8")
        errors = validate_monitoring(self.root)
        self.assertTrue(any("reachability, latency, and scrape-status" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
