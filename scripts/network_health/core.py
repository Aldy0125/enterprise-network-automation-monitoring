"""Measurement and aggregation primitives for FRR lab probes."""
from dataclasses import dataclass
import math
import re
import statistics

from scripts.verify_frr_lab import ROUTERS


@dataclass(frozen=True)
class Sample:
    node: str
    sent: int
    received: int
    avg_ms: float | None = None

    def __post_init__(self):
        if not isinstance(self.node, str) or self.node not in ROUTERS:
            raise ValueError("unexpected router")
        if type(self.sent) is not int or type(self.received) is not int:
            raise ValueError("expected integer counters")
        if not 0 <= self.received <= self.sent or self.sent == 0:
            raise ValueError("invalid packet counts")
        if self.avg_ms is not None:
            if type(self.avg_ms) not in (int, float) or not math.isfinite(self.avg_ms) or not 0 <= self.avg_ms <= 35000:
                raise ValueError("invalid round trip time")
            if not self.received:
                raise ValueError("latency requires a reply")

    @property
    def loss(self):
        return 100 * (self.sent - self.received) / self.sent


def parse(node, output):
    matches = re.findall(r"(?m)^\s*(\d+) packets? transmitted,\s*(\d+) (?:packets? )?received\b", output)
    if len(matches) != 1:
        raise ValueError("expected exactly one ping summary")
    sent, received = map(int, matches[0])
    timings = [line.strip() for line in output.splitlines()
               if re.match(r"\s*(?:round-trip|rtt)\s+min/avg/max", line)]
    if len(timings) > 1:
        raise ValueError("multiple ping timing summaries")
    average = None
    if timings:
        timing = re.fullmatch(
            r"(?:round-trip|rtt)\s+min/avg/max(/mdev|/stddev)?\s*=\s*([\d./]+)\s*ms(?:,.*)?",
            timings[0],
        )
        if not timing:
            raise ValueError("invalid ping timing")
        values = list(map(float, timing[2].split("/")))
        expected = 4 if timing[1] else 3
        if (len(values) != expected or not all(map(math.isfinite, values))
                or not 0 <= values[0] <= values[1] <= values[2]):
            raise ValueError("inconsistent ping timing")
        average = values[1]
    return Sample(node, sent, received, average)


def validate_threshold(threshold):
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("threshold must be positive and finite")


def state(sample, threshold=50.0):
    validate_threshold(threshold)
    if not sample.received:
        return "down"
    if sample.loss or (sample.avg_ms is not None and sample.avg_ms >= threshold):
        return "degraded"
    return "unknown" if sample.avg_ms is None else "healthy"


def summarize(samples, threshold=50.0):
    groups = {node: [] for node in ROUTERS}
    for sample in samples:
        groups[sample.node].append(sample)
    rows = []
    for node, peer in ROUTERS.items():
        group = groups[node]
        if not group:
            continue
        sent = sum(s.sent for s in group)
        received = sum(s.received for s in group)
        rows.append({"node": node, "peer": peer["peer_loopback"], "probes": len(group),
                     "sent": sent, "received": received, "loss_pct": 100 * (sent - received) / sent,
                     "latest": state(group[-1], threshold)})
        timed = [s for s in group if s.avg_ms is not None]
        replies = sum(s.received for s in timed)
        rows[-1]["timed_replies"] = replies
        rows[-1]["mean_ms"] = sum(s.received * s.avg_ms for s in timed) / replies if replies else None
        delays = sorted(s.avg_ms for s in timed)
        rows[-1]["median_ms"] = statistics.median(delays) if delays else None
        rows[-1]["p95_ms"] = delays[math.ceil(0.95 * len(delays)) - 1] if delays else None
        delta = [abs(a.avg_ms - b.avg_ms) for a, b in zip(group, group[1:])
                 if a.avg_ms is not None and b.avg_ms is not None]
        rows[-1]["variation_ms"] = statistics.mean(delta) if delta else None
        longest = streak = 0
        for sample in group:
            streak = 0 if sample.received else streak + 1
            longest = max(longest, streak)
        rows[-1]["longest_down"] = longest
        rows[-1]["down_probes"] = sum(s.received == 0 for s in group)
    return rows


def transitions(samples, threshold=50.0):
    last = {}
    events = []
    for index, sample in enumerate(samples, 1):
        current = state(sample, threshold)
        previous = last.get(sample.node)
        if previous and previous != current:
            events.append({"sample": index, "node": sample.node, "before": previous, "after": current})
        last[sample.node] = current
    return events
