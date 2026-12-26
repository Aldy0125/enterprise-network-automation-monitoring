import csv
from contextlib import redirect_stdout
from io import StringIO
import json
import unittest

from scripts import interfaces as m


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(csv.DictReader(m.EXAMPLE.read_text().splitlines()))
        self.raw = self.rows[0]
        self.a, self.b = [m.parse(row) for row in self.rows[:2]]

    def test_numeric_fields(self):
        self.assertEqual(self.b["rx_bytes"], 10000000)
        for bad in ("-1", "1.0", "1e6", "0" * 21):
            with self.assertRaises(ValueError):
                m.parse({**self.raw, "errors": bad})

    def test_identities(self):
        row = {**self.raw, **{'interface': '=formula'}}
        with self.assertRaises(ValueError):
            m.parse(row)

    def test_stamp(self):
        row = {**self.raw, **{'timestamp': '2026-02-29T00:00:00Z'}}
        with self.assertRaises(ValueError):
            m.parse(row)

    def test_capacity(self):
        row = {**self.raw, **{'speed_mbps': '0'}}
        with self.assertRaises(ValueError):
            m.parse(row)

    def test_overflow(self):
        row = {**self.raw, **{'bits': '32', 'tx_bytes': '4294967296'}}
        with self.assertRaises(ValueError):
            m.parse(row)

    def test_file(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path

        self.assertEqual(len(m.load()), 12)
        with TemporaryDirectory() as directory:
            invalid = Path(directory) / "bad.csv"
            invalid.write_text(m.EXAMPLE.read_text().splitlines()[0] + "\ninvalid\n")
            with self.assertRaisesRegex(ValueError, "line 2"):
                m.load(invalid)

    def test_series(self):
        self.assertEqual(m.series(reversed(m.load()))[("router-core-01","eth1")][0], {'timestamp': '2026-01-01T00:00:00Z', 'node': 'router-core-01', 'interface': 'eth1', 'epoch': '0', 'bits': 64, 'speed_mbps': 10, 'rx_bytes': 0, 'tx_bytes': 0, 'rx_packets': 0, 'tx_packets': 0, 'errors': 0, 'discards': 0})

    def test_repeated(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            m.series([self.a, self.a])

    def test_elapsed(self):
        self.assertEqual(m.elapsed(self.a, self.b), 10)

    def test_discontinuity(self):
        self.assertEqual(m.discontinuity(self.a, {**self.b,"epoch":"boot2"}), 'reset')

    def test_renegotiate(self):
        self.assertEqual(m.discontinuity(self.a, {**self.b, "speed_mbps":100}), "reconfigured")

    def test_difference(self):
        self.assertEqual(m.difference({**self.a,"bits":32,"rx_bytes":2**32-9},{**self.b,"bits":32,"rx_bytes":1})["rx_bytes"], 10)

    def test_interval(self):
        self.assertEqual(m.interval(self.a, self.b)["tx_bps"], 4000000)

    def test_frames(self):
        row = m.interval(self.a, self.b)
        self.assertEqual(row["rx_pps"], 1000)
        self.assertEqual(row["rx_mean_bytes"], 1000)

    def test_utilization(self):
        row = m.interval(self.a, self.b)
        self.assertEqual((row["rx_pct"], row["tx_pct"]), (80, 40))

    def test_ambiguous(self):
        a, b = [{**x, "bits":32, "speed_mbps":10000} for x in (self.a,self.b)]
        self.assertEqual(m.interval(a,b)["reason"], "ambiguous_wrap")

    def test_overload(self):
        bad = {**self.b, "rx_bytes": 13000000}
        self.assertEqual(m.interval(self.a, bad)["reason"], "above_capacity")

    def test_reset(self):
        a = {**self.a, "errors": 12}
        self.assertEqual(m.interval(a, self.b)["reason"], "counter_decrease")

    def test_faults(self):
        row = m.interval(self.a, self.b)
        self.assertEqual((row["errors"], row["discards"], row["wraps"]), (1, 0, []))

    def test_intervals(self):
        self.assertEqual(len(m.intervals(m.load())), 10)

    def test_summary(self):
        self.assertEqual(m.summary(m.intervals(m.load())[5:])["coverage_pct"], 80)

    def test_weighted(self):
        self.assertEqual(m.summary([m.interval(self.a,self.b),{**m.interval(self.a,self.b),"rx_pct":20,"seconds":20}])["mean_rx_pct"], 40)

    def test_peak(self):
        self.assertEqual(m.summary(m.intervals(m.load())[:5])["peak_rx_pct_end"], '2026-01-01T00:00:10Z')

    def test_errors(self):
        self.assertEqual(m.summary(m.intervals(m.load())[:5])["errors"], 5)

    def test_reasons(self):
        self.assertEqual(m.summary(m.intervals(m.load())[5:])["excluded"], {'reset': 1})

    def test_saturation(self):
        self.assertEqual(m.saturation(m.intervals(m.load())[:5])[0]["seconds"], 50)

    def test_report(self):
        self.assertEqual(m.report([self.a])[0]["summary"]["mean_tx_bps"], None)

    def test_alerts(self):
        self.assertEqual(m.alerts(m.report(m.load())), ['router-core-01/eth1: sustained utilization', 'router-core-02/eth1: low coverage'])

    def test_text_report(self):
        self.assertEqual(m.text_report(m.report(m.load())).splitlines()[-1], 'router-core-02/eth1 | 8.00% | 4.00% | 80.00% | 4/5')

    def test_export_csv(self):
        self.assertEqual(len(m.export_csv(m.report(m.load())).splitlines()), 11)

    def test_prometheus(self):
        text = m.exposition(m.report(m.load()))
        self.assertIn('interface="eth1"} 0.8', text)
        self.assertNotIn('interface="eth1"', m.exposition(m.report([self.a])))

    def test_compare(self):
        self.assertEqual(m.compare(m.report([self.a,self.b]), m.report(m.load()))[-1]["state"], 'added')

    def test_linux(self):
        self.assertEqual(m.linux([{"ifname":"eth1","stats64":dict.fromkeys(("rx","tx"),dict(bytes=10,packets=1,errors=2,dropped=1))}], "r1",self.a["timestamp"],"1",{"eth1":100})[0]["errors"], 4)

    def test_linux_fields(self):
        bad = dict(bytes=0, packets=0, errors=-1, dropped=0)
        with self.assertRaises(ValueError):
            m.linux([{"ifname":"eth1","stats64":{"rx":bad,"tx":bad}}], "r1", self.a["timestamp"], "1", {"eth1":100})

    def test_convert(self):
        self.assertEqual(m.convert([dict(node="r1",timestamp=self.a["timestamp"],epoch="a",speeds={"eth1":100},links=[{"ifname":"eth1","stats64":dict.fromkeys(("rx","tx"),dict(bytes=4,packets=1,errors=0,dropped=1))}])]).splitlines()[1].split(",")[-1], '2')

    def run_cli(self, *args):
        with redirect_stdout(StringIO()) as out:
            code = m.main(list(args))
        return code, out.getvalue()

    def test_cli(self):
        self.assertEqual(self.run_cli()[0], 0)
        self.assertEqual(len(json.loads(self.run_cli("--format","json")[1])), 2)

    def test_filter(self):
        self.assertNotIn("router-core-02", self.run_cli("--node","router-core-01","--port","eth1")[1])

    def test_gate(self):
        from contextlib import redirect_stderr

        with redirect_stderr(StringIO()):
            self.assertEqual(self.run_cli("--check")[0], 1)
            self.assertEqual(self.run_cli("--check","--threshold","90","--coverage","80")[0], 0)

    def test_baseline(self):
        self.assertEqual(json.loads(self.run_cli("--baseline",str(m.EXAMPLE))[1])[0]["mean_rx_bps_delta"], 0)

    def test_convert_cli(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from contextlib import redirect_stderr

        with TemporaryDirectory() as folder, redirect_stderr(StringIO()):
            path = Path(folder) / "snapshot.json"
            path.write_text("[]")
            self.assertEqual(self.run_cli(str(path), "--convert")[0], 2)

    def test_wrapped_rate(self):
        a = {**self.a, "bits":32, "rx_bytes": 2**32 - 100}
        b = {**self.b, "bits":32, "rx_bytes": 100}
        row = m.interval(a, b)
        self.assertEqual(row["rx_bps"], 160)
        self.assertEqual(row["wraps"], ["rx_bytes"])

    def test_streak(self):
        rows = m.intervals(m.load())[:5]
        rows[2]["reason"] = "reset"
        self.assertEqual([e["seconds"] for e in m.saturation(rows)], [20, 20])

    def test_idle(self):
        idle = {**self.a, "timestamp": self.b["timestamp"]}
        s = m.summary([m.interval(self.a, idle)])
        self.assertEqual(s["mean_rx_bps"], 0)
        self.assertEqual(s["coverage_pct"], 100)
        self.assertIsNone(m.summary([])["coverage_pct"])

    def test_renumber(self):
        for field, value in (("epoch","reset"), ("bits",32), ("speed_mbps",100)):
            report = m.interval(self.a, {**self.b,field:value})
            self.assertNotIn("rx_bps", report)
            self.assertIsNotNone(report["reason"])

    def test_deltas(self):
        before = m.report([self.a,self.b])
        after = m.report([self.a,{**self.b,"rx_bytes":7500000}])
        delta = m.compare(before, after)[0]
        self.assertEqual(delta["mean_rx_bps_delta"], -2000000)
        self.assertEqual(delta["mean_tx_bps_delta"], 0)

    def test_linux_roundtrip(self):
        example = m.EXAMPLE.with_name("linux-sample.json")
        code, csv_text = self.run_cli(str(example), "--convert")
        self.assertEqual(code, 0)
        rows = [m.parse(row) for row in csv.DictReader(csv_text.splitlines())]
        self.assertEqual(m.intervals(rows)[0]["rx_bps"], 80000)
        data = json.loads(example.read_text())
        data[0]["epoch"] = None
        with self.assertRaises(ValueError):
            m.convert(data)

    def test_convert_rejects_duplicate_sample_without_partial_csv(self):
        from contextlib import redirect_stderr
        from pathlib import Path
        from tempfile import TemporaryDirectory

        data = json.loads(m.EXAMPLE.with_name("linux-sample.json").read_text())
        data.append({**data[0], "epoch": "boot2"})
        with TemporaryDirectory() as folder, redirect_stderr(StringIO()) as err:
            path = Path(folder) / "duplicate.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            code, output = self.run_cli(str(path), "--convert")
        self.assertEqual(code, 2)
        self.assertEqual(output, "")
        self.assertIn("duplicate timestamp", err.getvalue())
        self.assertIn("r1/eth1", err.getvalue())
        self.assertIn(data[0]["timestamp"], err.getvalue())

    def test_convert_allows_simultaneous_samples_on_distinct_ports_and_nodes(self):
        first, second = json.loads(m.EXAMPLE.with_name("linux-sample.json").read_text())
        other_port = {**first, "speeds": {"eth2": 100},
                      "links": [{**first["links"][0], "ifname": "eth2"}]}
        snapshots = [second, other_port, {**first, "node": "r2"}, first]
        rows = [m.parse(row) for row in csv.DictReader(m.convert(snapshots).splitlines())]
        self.assertEqual([row["timestamp"] for row in rows], [s["timestamp"] for s in snapshots])
        groups = m.series(rows)
        self.assertEqual({k: len(v) for k, v in groups.items()},
                         {("r1", "eth1"): 2, ("r1", "eth2"): 1, ("r2", "eth1"): 1})
