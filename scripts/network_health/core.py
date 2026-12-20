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
        if self.node not in ROUTERS:
            raise ValueError("unexpected router")
        if type(self.sent) is not int or type(self.received) is not int:
            raise ValueError("expected integer counters")
        if not 0 <= self.received <= self.sent or self.sent == 0:
            raise ValueError("invalid packet counts")
        if self.avg_ms is not None:
            if type(self.avg_ms) not in (int, float) or not math.isfinite(self.avg_ms) or self.avg_ms < 0:
                raise ValueError("invalid round trip time")
            if not self.received:
                raise ValueError("latency requires a reply")

    @property
    def loss(self):
        return 100 * (self.sent - self.received) / self.sent


def parse(node, output):
    match = re.search(r"(?m)^\s*(\d+) packets? transmitted,\s*(\d+) (?:packets? )?received\b", output)
    if not match:
        raise ValueError("missing ping summary")
    sent, received = map(int, match.groups())
    timing = re.search(r"(?:round-trip|rtt)\s+min/avg/max(?:/mdev)?\s*=\s*([\d./]+)\s*ms", output)
    average = None
    if timing:
        values = list(map(float, timing[1].split("/")))
        if len(values) not in (3, 4) or not 0 <= values[0] <= values[1] <= values[2]:
            raise ValueError("inconsistent ping timing")
        average = values[1]
    return Sample(node, sent, received, average)
