import json
import unittest

from scripts.telemetry import analysis, model, simulate


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.data = model.inventory()

    def test_inventory(self):
        self.assertEqual(len(self.data["devices"]), 3)
        self.data["devices"]["lab/#"] = "10.10.40.11"
        with self.assertRaises(ValueError):
            model.validate(self.data)

    def test_duplicates(self):
        self.data["devices"]["lab-west"] = self.data["devices"]["lab-east"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            model.validate(self.data)

    def test_placement(self):
        plan = model.segmentation.load()
        for bad in ("10.10.40.1", "10.10.50.7", "10.10.40.255"):
            self.data["devices"]["lab-east"] = bad
            with self.assertRaises(ValueError):
                model.placement(self.data, plan)

    def test_flows(self):
        plan = model.segmentation.load()
        self.assertEqual(len(model.audit(self.data, plan)), 6)
        plan["grants"]["IOT"]["SERVERS"].remove("mqtt-tls")
        with self.assertRaisesRegex(ValueError, "8883"):
            model.audit(self.data, plan)

    def test_topics(self):
        acl = model.broker_acl(self.data)
        self.assertIn("topic write campus/lab-east/readings", acl)
        self.assertNotIn("write campus/+", acl)
        self.assertEqual(acl.count("topic read"), 1)

    def sample(self):
        return dict(version=1, device="lab-east", sequence=1, timestamp="2026-01-01T00:00:00Z",
                    temperature=29, humidity=70, pm25=25, co2=450, light=90, noise=45)

    def test_envelope(self):
        item = self.sample()
        for key, bad in [("version", True), ("sequence", -1), ("device", "lab/+"), ("sequence", 2**31)]:
            with self.assertRaises(ValueError):
                model.reading({**item, key: bad})

    def test_timestamps(self):
        for bad in ("2026-02-30T12:00:00Z", "2026-01-01", None):
            with self.assertRaises(ValueError):
                model.reading({**self.sample(), "timestamp": bad})

    def test_channels(self):
        for key, bad in [("humidity",101), ("pm25",-1), ("temperature",float("inf")), ("light",True)]:
            with self.assertRaises(ValueError):
                model.reading({**self.sample(), key: bad})

    def test_codec(self):
        text = model.encode(self.sample())
        self.assertEqual(model.decode(text), self.sample())
        with self.assertRaises(ValueError):
            model.decode('{"sequence":2,' + text[1:])

    def test_cycle(self):
        rows = list(simulate.stream("lab-east"))
        self.assertEqual(len(rows), 144)
        self.assertGreater(rows[72]["light"], rows[0]["light"])
        self.assertEqual(rows, list(simulate.stream("lab-east")))
        self.assertNotEqual(rows[0]["pm25"], next(simulate.stream("lab-west"))["pm25"])

    def test_fleet(self):
        rows = list(simulate.fleet(self.data, 2))
        self.assertEqual(len(rows), 6)
        self.assertEqual([r["sequence"] for r in rows], [1, 1, 1, 2, 2, 2])
        self.assertEqual(rows[3]["timestamp"], "2026-01-01T00:10:00Z")

    def test_episode(self):
        rows = list(simulate.fleet(self.data, 3))
        out = list(simulate.episode(rows, "lab-east", 2, 1))
        self.assertEqual([i for i in range(9) if out[i] != rows[i]], [3])
        self.assertGreater(out[3]["pm25"], 100)

    def test_transport(self):
        out = simulate.transport(simulate.stream("lab-east", 6), "lab-east", 3, 2)
        self.assertEqual([r["sequence"] for r in out], [1, 2, 2, 4, 4, 5])

    def test_reorder(self):
        items = simulate.reorder(simulate.stream("lab-east", 5), "lab-east")
        self.assertEqual([r["sequence"] for r in items], [2, 1, 4, 3, 5])

    def test_capture(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            list(analysis.capture([model.encode(self.sample()), "bad"]))

    def test_conflict(self):
        row = self.sample()
        self.assertEqual(analysis.groups([row, row])["lab-east"], [row])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            analysis.groups([row, {**row, "pm25": 0}])

    def test_late(self):
        a, b = simulate.stream("lab-east", 2)
        self.assertEqual(analysis.delivery([b, a, b])["lab-east"], {"late": 1, "duplicates": 1})

    def test_gaps(self):
        rows = list(simulate.stream("lab-east", 5))
        self.assertEqual(analysis.gaps([rows[1], rows[4]], 6), [[1, 1], [3, 4], [6, 6]])
        self.assertEqual(analysis.gaps([], 2**31 - 1), [[1, 2**31 - 1]])

    def test_loss(self):
        rows = simulate.transport(simulate.stream("lab-east", 10), "lab-east", 5, 3)
        s = analysis.quality(rows, 10)["lab-east"]
        self.assertEqual((s["unique"], s["duplicates"], s["loss_pct"]), (8, 3, 20))

    def test_clock(self):
        a, _, b = simulate.stream("lab-east", 3)
        self.assertEqual(analysis.clock_errors([a, b]), [])
        b["timestamp"] = a["timestamp"]
        self.assertEqual(analysis.clock_errors([a, b])[0]["offset_seconds"], -1200)

    def test_channels_summary(self):
        a, b = simulate.stream("lab-east", 2)
        a["temperature"], b["temperature"] = 26, 32
        rows = analysis.groups([a, b, b])["lab-east"]
        self.assertEqual(analysis.channels(rows)["temperature"]["mean"], 29)

    def test_excursions(self):
        a, b, _, d = simulate.episode(simulate.stream("lab-east", 4), "lab-east", 1, 4)
        events = analysis.excursions([a, b, d])
        self.assertEqual([(e["start"], e["end"]) for e in events], [(1, 2), (4, 4)])

    def test_summary(self):
        result = analysis.report(simulate.fleet(self.data, 3))
        self.assertEqual(len(result), 3)
        self.assertEqual(result["lab-east"]["clock_errors"], [])
        self.assertEqual(result["server-room"]["last"], "2026-01-01T00:20:00Z")

    def test_silent(self):
        stats = analysis.reconcile(simulate.stream("lab-east", 2), self.data, 2)
        self.assertEqual(stats["lab-west"]["loss_pct"], 100)
        with self.assertRaisesRegex(ValueError, "unregistered"):
            analysis.reconcile(simulate.stream("unknown", 2), self.data, 2)

    def test_budget(self):
        stats = analysis.quality(simulate.stream("lab-east", 9), 10)
        self.assertFalse(analysis.violations(stats, 10))
        self.assertTrue(analysis.violations(stats, 9.9))

    def test_reserved(self):
        self.data["devices"]["collector"] = "10.10.40.10"
        with self.assertRaises(ValueError):
            model.validate(self.data)
        with self.assertRaises(ValueError):
            model.reading({**self.sample(), "device": "collector"})

    def test_cardinality(self):
        rows = [{**self.sample(), "device": f"sensor-{n}"} for n in range(33)]
        with self.assertRaisesRegex(ValueError, "device count"):
            analysis.report(rows)

    def test_recovery(self):
        for count in (5, 30, 144):
            source = simulate.stream("lab-west", count)
            delivered = simulate.transport(source, "lab-west", drop=5, duplicate=3)
            out = analysis.report(simulate.reorder(delivered, "lab-west"), count)["lab-west"]
            self.assertEqual(out["loss_pct"], round(100 * (count // 5) / count, 4))
            self.assertEqual(out["duplicates"], count // 3 - count // 15)
            self.assertEqual(out["clock_errors"], [])

    def test_week(self):
        rows = list(simulate.stream("server-room", count=1008))
        self.assertEqual(rows[144]["timestamp"], "2026-01-02T00:00:00Z")
        self.assertEqual(rows[-1]["timestamp"], "2026-01-07T23:50:00Z")
        self.assertFalse(analysis.clock_errors(rows))
        with self.assertRaises(ValueError):
            list(simulate.stream("server-room", count=1009))

    def test_fixture(self):
        rows = simulate.episode(simulate.stream("lab-east", 8), "lab-east", 4, 2)
        out = simulate.reorder(simulate.transport(rows, "lab-east", 7, 3), "lab-east")
        fixture = model.DEFAULT.with_name("example.jsonl").read_text().splitlines()
        self.assertEqual(list(out), list(analysis.capture(fixture)))
        stats = analysis.report(analysis.capture(fixture), 8)["lab-east"]
        self.assertEqual((stats["unique"], stats["missing"], stats["duplicates"]), (7, 1, 2))
