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

    def test_scale(self):
        self.assertEqual(self.html.count("0–82.00 ms"), 2)
        self.assertEqual(self.html.count("<rect "), 24)
        self.assertIn("Probe 8: n/a", self.html)

    def test_strip(self):
        self.assertEqual(self.html.count('class="down" title='), 2)
        self.assertIn("Longest outage 2 probes", self.html)

    def test_events(self):
        self.assertIn("down → degraded", self.html)
        self.assertIn("degraded → healthy", self.html)

    def test_table(self):
        self.assertEqual(self.html.count("<tr><td>"), 24)
        self.assertIn("<td>0/3</td><td>100.00</td><td>n/a</td>", self.html)

    def test_missing_latency(self):
        data = reports.report([core_sample for core_sample in probe.demo() if core_sample.received == 0], "lab")
        html = dashboard.html(data)
        self.assertIn("n/a ms", html)
        self.assertNotIn("Synthetic data", html)
        self.assertIn("No state changes", html)
