from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.network_health import __main__ as cli


class MonitorCLI(unittest.TestCase):
    def invoke(self, *args):
        output, error = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            code = cli.main(list(args))
        return code, output.getvalue(), error.getvalue()

    def test_default_is_offline(self):
        with patch.object(cli.probe, "collect", side_effect=AssertionError):
            code, text, _ = self.invoke()
        self.assertEqual(code, 0)
        self.assertIn("DEMO", text)

    def test_opt_in(self):
        self.assertEqual(self.invoke("--rounds", "3")[0], 2)
        with patch.object(cli.probe, "collect", return_value=cli.probe.demo()) as collect:
            code, text, _ = self.invoke("--live", "--rounds", "3")
            self.assertEqual(code, 0)
            collect.assert_called_once_with(rounds=3)
            self.assertIn("LAB", text)

    def test_replay(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "sample.json"
            path.write_text(self.invoke("--format", "json")[1])
            self.assertEqual(self.invoke("--input", str(path))[1], self.invoke()[1])
            path.write_bytes(b"x" * 262145)
            self.assertIn("256 KiB", self.invoke("--input", str(path))[2])

    def test_threshold(self):
        for value in ("nan", "inf", "0", "-2"):
            self.assertEqual(self.invoke("--threshold", value)[0], 2)
        self.assertIn("degraded", self.invoke("--threshold", "1")[1])

    def test_exit(self):
        self.assertEqual(self.invoke("--fail-on", "latest")[0], 0)
        self.assertEqual(self.invoke("--fail-on", "window")[0], 1)
        self.assertEqual(self.invoke("--threshold", "2", "--fail-on", "latest")[0], 1)

    def test_loss_limit_per_direction(self):
        self.assertEqual(self.invoke("--max-loss-pct", "25")[0], 0)
        code, report, _ = self.invoke("--max-loss-pct", "24.99", "--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(report)["links"][0]["loss_pct"], 25)
        self.assertEqual(self.invoke("--node", "router-core-02", "--max-loss-pct", "0")[0], 0)

    def test_loss_limit_and_status_both_apply(self):
        self.assertEqual(self.invoke("--max-loss-pct", "24", "--fail-on", "latest")[0], 1)
        self.assertEqual(self.invoke("--max-loss-pct", "100", "--fail-on", "window")[0], 1)

    def test_loss_limit_replay_weights_packets(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "capture.json"
            samples = [cli.Sample("router-core-01", 1, 0), cli.Sample("router-core-01", 9, 9, 2)]
            path.write_text(cli.reports.serialize(cli.reports.report(samples, "lab")))
            self.assertEqual(self.invoke("--input", str(path), "--max-loss-pct", "10")[0], 0)
            self.assertEqual(self.invoke("--input", str(path), "--max-loss-pct", "9")[0], 1)

    def test_invalid_loss_limit_before_collection(self):
        with patch.object(cli.probe, "collect") as collect:
            for invalid in ("nan", "inf", "-1", "100.1"):
                with self.subTest(value=invalid):
                    self.assertEqual(self.invoke("--live", "--max-loss-pct", invalid)[0], 2)
            collect.assert_not_called()

    def test_output(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "report.csv"
            self.assertEqual(self.invoke("--format", "csv", "--output", str(path))[0], 0)
            self.assertEqual(self.invoke("--output", str(path))[0], 2)
            self.assertTrue(path.read_text().startswith("source,sample"))

    def test_node(self):
        code, output, _ = self.invoke("--node", "router-core-02", "--format", "json", "--fail-on", "window")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(output)["samples"]), 12)

    def test_bad_json(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "capture"
            for bad in ('{"version": 1, "version": 1}', "[" * 3000, "{}"):
                path.write_text(bad)
                self.assertEqual(self.invoke("--input", str(path))[0], 2)

    def test_invalid_capture(self):
        sample = json.loads(self.invoke("--format", "json")[1])
        for key, invalid in [("sent", 20), ("avg_ms", -1), ("received", True), ("node", "<html>")]:
            data = json.loads(json.dumps(sample))
            data["samples"][0][key] = invalid
            with self.assertRaises(ValueError):
                cli.reports.replay(json.dumps(data))

    def test_details(self):
        text = self.invoke()[1]
        self.assertIn("longest outage 2 probes", text)
        self.assertIn("timed replies 36/36", text)

    def test_invalid_live_threshold(self):
        with patch.object(cli.probe, "collect") as collect:
            self.assertEqual(self.invoke("--live", "--threshold", "nan")[0], 2)
            collect.assert_not_called()

    def test_private_output(self):
        import os
        import stat

        if os.name != "posix":
            self.skipTest("POSIX permissions")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "private.json"
            alias = Path(folder) / "alias"
            alias.symlink_to(path)
            self.assertEqual(self.invoke("--output", str(alias))[0], 2)
            self.assertFalse(path.exists())
            self.assertEqual(self.invoke("--output", str(path))[0], 0)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode) & 0o077, 0)

    def test_formats(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "capture.json"
            self.assertEqual(self.invoke("--format", "json", "--output", str(path))[0], 0)
            for fmt in cli.FORMATS:
                with self.subTest(fmt=fmt):
                    replay = self.invoke("--input", str(path), "--format", fmt)
                    self.assertEqual(replay[0], 0)
                    self.assertEqual(replay, self.invoke("--demo", "--format", fmt))
