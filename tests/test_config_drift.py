import sys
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


if __name__ == "__main__":
    unittest.main()
