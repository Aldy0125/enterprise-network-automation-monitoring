import sys
import subprocess
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.check_config_drift import compare_configs, normalize_config


class ConfigDriftTests(unittest.TestCase):
    def test_normalization_ignores_comments_wrappers_and_whitespace(self):
        expected = """Building configuration...
!
frr defaults traditional
hostname CORE-ROUTER-01
interface eth1
 ip address 10.254.0.1/29
!
end
"""
        actual = """frr version 10.7.1
frr defaults   traditional
hostname CORE-ROUTER-01

interface eth1
    ip address 10.254.0.1/29
end
"""
        report = compare_configs(expected, actual)
        self.assertTrue(report.clean)
        self.assertEqual(
            normalize_config(expected),
            (
                "frr defaults traditional",
                "hostname CORE-ROUTER-01",
                "interface eth1",
                "ip address 10.254.0.1/29",
            ),
        )

    def test_reports_missing_expected_directives(self):
        report = compare_configs(
            "hostname CORE-ROUTER-01\nrouter ospf\nnetwork 10.254.0.0/29 area 0\n",
            "hostname CORE-ROUTER-01\nrouter ospf\n",
        )
        self.assertFalse(report.clean)
        self.assertEqual(report.missing, ("network 10.254.0.0/29 area 0",))
        self.assertEqual(report.unexpected, ())

    def test_reports_unexpected_running_directives(self):
        report = compare_configs(
            "hostname CORE-ROUTER-01\nrouter ospf\n",
            "hostname CORE-ROUTER-01\nrouter ospf\nservice password-encryption\n",
        )
        self.assertEqual(report.missing, ())
        self.assertEqual(report.unexpected, ("service password-encryption",))

    def test_detects_duplicate_directive_count(self):
        report = compare_configs(
            "hostname CORE-ROUTER-01\ninterface eth1\ninterface eth1\n",
            "hostname CORE-ROUTER-01\ninterface eth1\n",
        )
        self.assertEqual(report.missing, ("interface eth1",))

    def test_ignores_order_only_differences(self):
        report = compare_configs(
            "hostname CORE-ROUTER-01\nrouter ospf\ninterface lo\n",
            "interface lo\nhostname CORE-ROUTER-01\nrouter ospf\n",
        )
        self.assertTrue(report.clean)


    def test_detects_addresses_swapped_between_interfaces(self):
        expected = (
            "interface eth1\n ip address 10.254.0.1/29\n"
            "interface eth2\n ip address 10.254.1.1/29\n"
        )
        actual = (
            "interface eth1\n ip address 10.254.1.1/29\n"
            "interface eth2\n ip address 10.254.0.1/29\n"
        )
        report = compare_configs(expected, actual)
        self.assertFalse(report.clean)
        self.assertEqual(report.missing, (
            "interface eth1 > ip address 10.254.0.1/29",
            "interface eth2 > ip address 10.254.1.1/29",
        ))
        self.assertEqual(report.unexpected, (
            "interface eth1 > ip address 10.254.1.1/29",
            "interface eth2 > ip address 10.254.0.1/29",
        ))
        with TemporaryDirectory() as folder:
            baseline, running = Path(folder) / "base.conf", Path(folder) / "run.conf"
            baseline.write_text(expected)
            running.write_text(actual)
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/check_config_drift.py"),
                 "--expected", str(baseline), "--actual", str(running)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 2)
        self.assertIn("MISSING   interface eth1 > ip address", result.stdout)

    def test_context_preserves_nested_hierarchy(self):
        expected = (
            "router bgp 65001\n address-family ipv4 unicast\n  redistribute connected\n"
            " address-family ipv6 unicast\n"
        )
        actual = (
            "router bgp 65001\n address-family ipv4 unicast\n"
            " address-family ipv6 unicast\n  redistribute connected\n"
        )
        report = compare_configs(expected, actual)
        self.assertEqual(report.missing, (
            "router bgp 65001 > address-family ipv4 unicast > redistribute connected",
        ))
        self.assertEqual(report.unexpected, (
            "router bgp 65001 > address-family ipv6 unicast > redistribute connected",
        ))

    def test_reordered_sections_and_relative_indentation_are_equivalent(self):
        expected = (
            "interface eth1\n description uplink\n ip address 10.254.0.1/29\n!\n"
            "interface lo\n ip address 10.255.0.1/32\n"
        )
        actual = (
            "interface lo\n    ip address 10.255.0.1/32\n!\n"
            "interface eth1\n    ip address 10.254.0.1/29\n    description uplink\n"
        )
        self.assertTrue(compare_configs(expected, actual).clean)


if __name__ == "__main__":
    unittest.main()
