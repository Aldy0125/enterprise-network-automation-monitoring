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
