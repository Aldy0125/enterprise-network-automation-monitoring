import unittest

from scripts.network_health import core, probe, reports

R1, R2 = core.ROUTERS


class HealthTests(unittest.TestCase):
    def test_packet_loss(self):
        self.assertEqual(core.Sample(R1, 5, 4, 1.2).loss, 20)
        with self.assertRaises(ValueError):
            core.Sample(R1, 3, 4)
        with self.assertRaises(ValueError):
            core.Sample(R2, 2, 0, 0)

    def test_ping_flavors(self):
        for received in ("2 received", "2 packets received"):
            sample = core.parse(R1, "3 packets transmitted, " + received + ", 33% packet loss")
            self.assertAlmostEqual(sample.loss, 100 / 3)

    def test_rtt(self):
        base = "3 packets transmitted, 3 received\n"
        for rtt in ("round-trip min/avg/max = 0.1/0.2/0.3 ms", "rtt min/avg/max/mdev = 0.1/0.2/0.3/0.0 ms"):
            self.assertEqual(core.parse(R2, base + rtt).avg_ms, 0.2)
        with self.assertRaises(ValueError):
            core.parse(R2, base + "rtt min/avg/max = 3/1/2 ms")

    def test_stddev_ping(self):
        output = ("3 packets transmitted, 3 packets received, 0.0% packet loss\r\n"
                  "round-trip min/avg/max/stddev = 41.0/51.0/61.0/8.2 ms\r\n")
        sample = core.parse(R1, output)
        self.assertEqual(sample.avg_ms, 51.0)
        self.assertEqual(core.state(sample), "degraded")

    def test_ping_with_trailing_statistics(self):
        output = ("3 packets transmitted, 3 received\n"
                  "rtt min/avg/max/mdev = 1/2/3/0.8 ms, pipe 2, ipg/ewma 1/2 ms")
        self.assertEqual(core.parse(R2, output).avg_ms, 2.0)

    def test_ambiguous_or_incomplete_timing(self):
        base = "3 packets transmitted, 3 received\n"
        for timing in ("rtt min/avg/max = 1/2/3 ms\nrtt min/avg/max = 100/200/300 ms",
                       "rtt min/avg/max/mdev = 1/2/3 ms",
                       "round-trip min/avg/max/stddev = 1/2/3/invalid ms",
                       "rtt min/avg/max = 1/2/3/4 ms"):
            with self.subTest(timing=timing), self.assertRaises(ValueError):
                core.parse(R1, base + timing)

    def test_state(self):
        for sent, replies, delay, expected in [
            (3, 0, None, "down"), (3, 2, 1, "degraded"), (3, 3, 50, "degraded"),
            (3, 3, None, "unknown"), (3, 3, 0, "healthy")
        ]:
            self.assertEqual(core.state(core.Sample(R1, sent, replies, delay)), expected)

    def test_weighted(self):
        rows = core.summarize([core.Sample(R1, 1, 0), core.Sample(R1, 9, 9, 2)])
        self.assertEqual(rows[0]["loss_pct"], 10)
        self.assertEqual(rows[0]["latest"], "healthy")

    def test_single_pass_samples(self):
        samples = probe.demo()
        self.assertEqual(core.summarize(iter(samples)), core.summarize(samples))
        self.assertEqual(reports.report(iter(samples), "lab"), reports.report(samples, "lab"))
        with self.assertRaisesRegex(ValueError, "at least one sample"):
            reports.report(iter(()), "lab")

    def test_mean(self):
        samples = [core.Sample(R1, 3, 3, 10), core.Sample(R1, 1, 1, 2), core.Sample(R1, 1, 1)]
        row = core.summarize(samples)[0]
        self.assertEqual(row["timed_replies"], 4)
        self.assertEqual(row["mean_ms"], 8)

    def test_quantiles(self):
        row = core.summarize([core.Sample(R2, 1, 1, i) for i in range(1, 21)])[0]
        self.assertEqual(row["p95_ms"], 19)
        self.assertEqual(row["median_ms"], 10.5)
        self.assertIsNone(core.summarize([core.Sample(R2, 3, 0)])[0]["p95_ms"])

    def test_variation(self):
        samples = [core.Sample(R1, 2, 2, 1), core.Sample(R1, 2, 2, 5),
                   core.Sample(R1, 2, 0), core.Sample(R1, 2, 2, 90)]
        self.assertEqual(core.summarize(samples)[0]["variation_ms"], 4)

    def test_streak(self):
        samples = [core.Sample(R1, 2, n) for n in (0, 0, 1, 0)]
        row = core.summarize(samples)[0]
        self.assertEqual((row["longest_down"], row["down_probes"]), (2, 3))

    def test_transitions(self):
        samples = [core.Sample(R1, 2, 0), core.Sample(R2, 2, 2, 5), core.Sample(R1, 2, 2, 5)]
        self.assertEqual(core.transitions(samples), [
            {"sample": 3, "node": R1, "before": "down", "after": "healthy"}
        ])

    def test_target(self):
        self.assertEqual(probe.command(R1, 3)[-1], "10.255.0.2")
        with self.assertRaises(ValueError):
            probe.command("other", 2)
        with self.assertRaises(ValueError):
            probe.command(R2, 11)

    def test_exit_status(self):
        from subprocess import CompletedProcess

        def fake(args, **kwargs):
            self.assertEqual(kwargs["timeout"], 14)
            return CompletedProcess(args, 1, "3 packets transmitted, 0 received")

        self.assertEqual(probe.measure(R1, run=fake).loss, 100)
        with self.assertRaises(RuntimeError):
            probe.measure(R1, run=lambda *a, **kw: CompletedProcess([], 125))

    def test_interval(self):
        sleeps = []
        samples = probe.collect(3, 2, 5, lambda node, n: core.Sample(node, n, n, 1), sleeps.append)
        self.assertEqual([s.node for s in samples], [R1, R2] * 3)
        self.assertEqual(sleeps, [5, 5])

    def test_demo(self):
        rows = core.summarize(probe.demo())
        self.assertEqual(rows[0]["longest_down"], 2)
        self.assertEqual(rows[0]["latest"], "healthy")
        self.assertEqual(rows[1]["loss_pct"], 0)

    def test_json(self):
        import json
        result = json.loads(reports.serialize(reports.report(probe.demo(), "demo")))
        self.assertEqual(result["version"], 1)
        self.assertEqual(len(result["samples"]), 24)
        self.assertEqual(result["source"], "demo")

    def test_replay(self):
        data = reports.report(probe.demo(), "demo")
        data["links"] = []
        result = reports.replay(reports.serialize(data), 2)
        self.assertEqual(result["links"][0]["latest"], "degraded")
        self.assertEqual(result["source"], "demo")

    def test_console(self):
        result = reports.console(reports.report([core.Sample(R1, 3, 0)], "lab"))
        self.assertIn("mean n/a ms", result)
        self.assertIn("100.00%", result)

    def test_csv(self):
        data = reports.report([core.Sample(R1, 3, 0)], "demo")
        self.assertIn("demo,1,router-core-01,3,0,,100.0,down", reports.csv_text(data))

    def test_metrics(self):
        data = reports.report([core.Sample(R2, 4, 3, 20)], "lab")
        text = reports.prometheus(data)
        self.assertIn('source="lab"} 0.25', text)
        self.assertIn('source="lab"} 0.02', text)

    def test_timeline(self):
        text = reports.timeline(reports.report(probe.demo(), "demo"))
        self.assertIn("down -> degraded", text)
        self.assertIn("degraded -> healthy", text)

    def test_capture_bounds(self):
        for node, delay in [([], 1), (R1, 1e308), (R1, float("nan")), (R1, float("inf"))]:
            with self.subTest(node=node, delay=delay), self.assertRaises(ValueError):
                core.Sample(node, 1, 1, delay)

    def test_combined_transcript(self):
        first = "3 packets transmitted, 0 received\n"
        second = "3 packets transmitted, 3 received\n"
        for text in ("", "ping: not found", first + second):
            with self.assertRaises(ValueError):
                core.parse(R1, text)

    def test_transport_failures(self):
        import subprocess
        from unittest.mock import Mock

        for error in (FileNotFoundError(), subprocess.TimeoutExpired(["docker"], 12)):
            with self.assertRaises(RuntimeError):
                probe.measure(R1, run=Mock(side_effect=error))
        for rc, output in [(1, "3 packets transmitted, 3 received"), (0, "1 packet transmitted, 1 received")]:
            run = Mock(return_value=subprocess.CompletedProcess([], rc, output))
            with self.assertRaises(ValueError):
                probe.measure(R1, count=3, run=run)

    def test_scheduler_bounds(self):
        from unittest.mock import Mock

        runner, sleeper = Mock(), Mock()
        for rounds, seconds in [(0, 2), (61, 1), (1, 0), (1, 61), (True, 2)]:
            with self.assertRaises(ValueError):
                probe.collect(rounds=rounds, interval=seconds, probe=runner, sleep=sleeper)
        runner.assert_not_called()
        sleeper.assert_not_called()
