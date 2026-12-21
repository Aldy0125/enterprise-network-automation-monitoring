"""Deterministic ten-minute sensor streams. No sockets or broker required."""
from datetime import datetime, timedelta, timezone
from math import cos, pi, sin
from random import Random

from .model import reading, validate


def stream(device, count=144, seed=42):
    if type(count) is not int or not 1 <= count <= 1008:
        raise ValueError("expected 1 to 1008 readings per sensor")
    if type(seed) is not int:
        raise ValueError("expected integer seed")
    rng = Random(f"{device}:{seed}")
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for index in range(count):
        stamp = start + timedelta(minutes=10 * index)
        phase = 2 * pi * (index % 144) / 144
        daylight = max(0, -cos(phase))
        row = dict(version=1, device=device, sequence=index + 1,
                   timestamp=stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   temperature=round(26 + 5 * daylight + rng.uniform(-1, 1), 2),
                   humidity=round(75 - 12 * daylight + rng.uniform(-2, 2), 2),
                   pm25=round(23 + rng.uniform(-5, 5), 2),
                   co2=round(430 + daylight * 200 + rng.uniform(-10, 10), 2),
                   light=round(15 + daylight * 750, 2),
                   noise=round(40 + daylight * 19 + rng.uniform(-3, 3), 2))
        yield reading(row)


def fleet(data, count=144, seed=42):
    devices = sorted(validate(data)["devices"])
    streams = [stream(device, count, seed) for device in devices]
    for batch in zip(*streams):
        yield from batch


def episode(items, device, start, length):
    if type(start) is not int or type(length) is not int or min(start, length) < 1:
        raise ValueError("invalid episode range")
    for item in items:
        if item["device"] == device and start <= item["sequence"] < start + length:
            item = {**item, "pm25": round(item["pm25"] + 95, 2), "co2": round(item["co2"] + 650, 2)}
        yield reading(item)


def transport(items, device, drop=0, duplicate=0):
    if any(type(v) is not int or v < 0 for v in (drop, duplicate)):
        raise ValueError("expected nonnegative packet intervals")
    for item in items:
        match = item["device"] == device
        if match and drop and item["sequence"] % drop == 0:
            continue
        yield item
        if match and duplicate and item["sequence"] % duplicate == 0:
            yield item.copy()


def reorder(items, device):
    pending = None
    for item in items:
        if item["device"] != device:
            yield item
        elif pending is None:
            pending = item
        else:
            yield item
            yield pending
            pending = None
    if pending is not None:
        yield pending
