"""Bounded probes restricted to the FRR peers already defined by the lab."""
import subprocess
import time

from scripts.verify_frr_lab import CONTAINER_PREFIX, ROUTERS
from .core import Sample, parse


def command(node, count):
    if node not in ROUTERS or type(count) is not int or not 1 <= count <= 10:
        raise ValueError("expected a lab router and 1 to 10 packets")
    return ["docker", "exec", "-e", "LC_ALL=C", CONTAINER_PREFIX + node,
            "ping", "-c", str(count), "-W", "2", ROUTERS[node]["peer_loopback"]]


def measure(node, count=3, run=subprocess.run):
    args = command(node, count)
    try:
        result = run(args, text=True, capture_output=True, timeout=count * 3 + 5, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"{node}: probe unavailable") from exc
    if result.returncode not in (0, 1):
        raise RuntimeError(f"{node}: Docker or ping failed ({result.returncode})")
    sample = parse(node, result.stdout)
    if sample.sent != count or (result.returncode == 1 and sample.received > 0):
        raise ValueError(f"{node}: inconsistent packet summary")
    return sample


def collect(rounds=1, count=3, interval=2, probe=measure, sleep=time.sleep):
    if type(rounds) is not int or not 1 <= rounds <= 60:
        raise ValueError("rounds must be between 1 and 60")
    if type(interval) is not int or not 1 <= interval <= 60:
        raise ValueError("interval must be between 1 and 60 seconds")
    samples = []
    for index in range(rounds):
        if index:
            sleep(interval)
        samples.extend(probe(node, count) for node in ROUTERS)
    return samples


def demo():
    first, second = ROUTERS
    samples = []
    for i, delay in enumerate([3, 4, 3, 12, 32, 66, 82, None, None, 38, 7, 4]):
        replies = 0 if delay is None else (2 if i in (5, 6, 9) else 3)
        samples.append(Sample(first, 3, replies, delay))
        samples.append(Sample(second, 3, 3, 4 + i % 3))
    return samples
