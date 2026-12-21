import unittest

from scripts.network_health import dashboard, probe, reports


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.data = reports.report(probe.demo(), "demo")
        self.html = dashboard.html(self.data)

    def test_summary(self):
        self.assertEqual(self.html.count("<article>"), 2)
        self.assertIn("Synthetic data", self.html)
        self.assertIn("25.00%", self.html)
        self.assertNotIn("<script", self.html)
