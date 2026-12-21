from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.telemetry import __main__ as cli


class TelemetryCLI(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "stream.jsonl"

    def call(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = cli.main(list(args))
        return status, out.getvalue(), err.getvalue()

    def test_audit(self):
        status, out, _ = self.call("audit")
        self.assertEqual(status, 0)
        self.assertEqual(len(json.loads(out)), 6)
        self.assertEqual(self.call("--inventory", str(self.path), "audit")[0], 2)

    def test_acl(self):
        self.assertIn("user collector", self.call("acl")[1])
        self.assertEqual(self.call("acl")[1].count("topic write"), 3)

    def test_generate(self):
        args = ("generate", "--count", "3")
        out = self.call(*args)[1]
        self.assertEqual(len(out.splitlines()), 9)
        self.assertNotEqual(out, self.call(*args, "--seed", "9")[1])
        self.assertEqual(self.call("generate", "--count", "0")[0], 2)

    def test_device(self):
        out = self.call("generate", "--count", "3", "--device", "lab-east")[1]
        self.assertEqual([json.loads(line)["device"] for line in out.splitlines()], ["lab-east"] * 3)
        self.assertEqual(self.call("generate", "--device", "bad")[0], 2)

    def test_episode(self):
        args = ("generate", "--device", "lab-east", "--count", "4", "--episode", "2")
        out = self.call(*args, "2")[1]
        self.assertEqual(sum(json.loads(r)["pm25"] > 75 for r in out.splitlines()), 2)
        self.assertEqual(self.call(*args, "4")[0], 2)

    def test_faults(self):
        args = ("generate", "--device", "lab-east", "--count", "4")
        out = self.call(*args, "--drop", "3", "--duplicate", "2", "--reorder")[1]
        self.assertEqual([json.loads(r)["sequence"] for r in out.splitlines()], [2, 1, 4, 2, 4])
        self.assertEqual(self.call(*args, "--drop", "1")[0], 2)

    def test_inspect(self):
        out = self.call("generate", "--count", "2")[1]
        self.path.write_text(out)
        stats = json.loads(self.call("inspect", str(self.path), "--expected", "4")[1])
        self.assertEqual(stats["lab-east"]["loss_pct"], 50)
        self.path.write_text(out + "bad")
        self.assertIn("line 7", self.call("inspect", str(self.path))[2])

    def test_fleet(self):
        self.path.write_text("")
        args = ("inspect", str(self.path), "--fleet")
        self.assertEqual(self.call(*args)[0], 2)
        stats = json.loads(self.call(*args, "--expected", "2")[1])
        self.assertEqual(stats["lab-west"]["missing"], 2)

    def test_budget(self):
        self.path.write_text(self.call("generate", "--count", "9")[1])
        args = ("inspect", str(self.path), "--expected", "10", "--max-loss")
        self.assertEqual(self.call(*args, "10")[0], 0)
        status, out, err = self.call(*args, "9")
        self.assertEqual(status, 1)
        self.assertIn("budget", err)
        self.assertEqual(len(json.loads(out)), 3)

    def test_private(self):
        args = ("generate", "--count", "1", "--output", str(self.path))
        self.assertEqual(self.call(*args)[0], 0)
        self.assertEqual(self.call(*args)[0], 2)
        self.assertEqual(len(self.path.read_text().splitlines()), 3)

    def test_bounds(self):
        for payload in (b"x" * 9000, b"\xff"):
            self.path.write_bytes(payload)
            self.assertEqual(self.call("inspect", str(self.path))[0], 2)

    def test_summary_csv(self):
        self.path.write_text(self.call("generate", "--count", "2")[1])
        csv = self.call("inspect", str(self.path), "--format", "csv")[1]
        self.assertIn("lab-east,2,2,0,0.0", csv)
        self.assertEqual(len(csv.splitlines()), 4)

    def test_metric(self):
        self.path.write_text(self.call("generate", "--count", "2")[1])
        text = self.call("inspect", str(self.path), "--expected", "4", "--format", "prometheus")[1]
        self.assertIn('campus_capture_loss_ratio{device="lab-west"} 0.5', text)

    def test_timeline(self):
        self.path.write_text(self.call("generate", "--count", "4", "--device", "lab-east",
                                       "--drop", "3", "--episode", "1", "4")[1])
        out = self.call("inspect", str(self.path), "--format", "events")[1]
        self.assertIn("lab-east,3,3,missing", out)
        self.assertIn("lab-east,1,2,pm25", out)
