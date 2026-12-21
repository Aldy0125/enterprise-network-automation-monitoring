"""Analyze a finite capture without assuming ordered delivery."""
from collections import defaultdict
from datetime import datetime
import statistics

from .model import CHANNELS, decode, reading


def capture(lines):
    for number, line in enumerate(lines, 1):
        if number > 65536:
            raise ValueError("too many records")
        try:
            yield decode(line)
        except ValueError as error:
            raise ValueError(f"line {number}: {error}") from error


def groups(items):
    result = defaultdict(dict)
    for item in items:
        reading(item)
        if item["device"] not in result and len(result) >= 32:
            raise ValueError("device count exceeds inventory limit")
        rows = result[item["device"]]
        seq = item["sequence"]
        if seq in rows and rows[seq] != item:
            raise ValueError(f"conflicting sequence {seq} for {item['device']}")
        rows[seq] = item
    if not result:
        raise ValueError("empty stream")
    return {name: [rows[k] for k in sorted(rows)] for name, rows in sorted(result.items())}


def delivery(items):
    seen = defaultdict(set)
    highest = defaultdict(int)
    out = {}
    for item in items:
        device, seq = item["device"], item["sequence"]
        stats = out.setdefault(device, {"duplicates": 0, "late": 0})
        if seq in seen[device]:
            stats["duplicates"] += 1
        elif seq < highest[device]:
            stats["late"] += 1
        highest[device] = max(highest[device], seq)
        seen[device].add(seq)
    return out


def gaps(rows, expected=None):
    missing = []
    previous = 0
    for row in rows:
        current = row["sequence"]
        if current > previous + 1:
            missing.append([previous + 1, current - 1])
        previous = current
    if expected is not None:
        if type(expected) is not int or not 1 <= expected <= 2**31 - 1 or expected < previous:
            raise ValueError("invalid expected count")
        if expected > previous:
            missing.append([previous + 1, expected])
    return missing


def quality(items, expected=None):
    items = list(items)
    by_device = groups(items)
    stats = delivery(items)
    for device, rows in by_device.items():
        ranges = gaps(rows, expected)
        missing = sum(end - start + 1 for start, end in ranges)
        total = len(rows) + missing
        stats[device].update(unique=len(rows), missing=missing, gaps=ranges, expected=total,
                             loss_pct=round(100 * missing / total, 4))
    return stats


def clock_errors(rows, period=600):
    errors = []
    for a, b in zip(rows, rows[1:]):
        delta = datetime.fromisoformat(b["timestamp"][:-1]) - datetime.fromisoformat(a["timestamp"][:-1])
        offset = int(delta.total_seconds()) - period * (b["sequence"] - a["sequence"])
        if offset:
            errors.append({"sequence": b["sequence"], "offset_seconds": offset})
    return errors


def channels(rows):
    result = {}
    for channel in CHANNELS:
        values = [row[channel] for row in rows]
        result[channel] = {"min": min(values), "max": max(values),
                           "mean": round(statistics.mean(values), 3),
                           "median": statistics.median(values)}
    return result


def excursions(rows, limit=75):
    events = []
    for row in rows:
        index, value = row["sequence"], row["pm25"]
        if value <= limit:
            continue
        if events and events[-1]["end"] + 1 == index:
            events[-1]["end"] = index
            events[-1]["peak"] = max(events[-1]["peak"], value)
        else:
            events.append({"start": index, "end": index, "peak": value})
    return events


def report(items, expected=None):
    items = list(items)
    result = quality(items, expected)
    for device, rows in groups(items).items():
        result[device].update(channels=channels(rows), clock_errors=clock_errors(rows),
                              excursions=excursions(rows), first=rows[0]["timestamp"],
                              last=rows[-1]["timestamp"])
    return result


def reconcile(items, inventory, expected):
    items = list(items)
    observed = report(items, expected) if items else {}
    devices = set(inventory["devices"])
    unknown = set(observed) - devices
    if unknown:
        raise ValueError(f"unregistered device: {sorted(unknown)[0]}")
    for device in sorted(devices - set(observed)):
        observed[device] = dict(unique=0, missing=expected, gaps=gaps([], expected),
                                expected=expected, loss_pct=100, duplicates=0, late=0)
    return observed


def violations(stats, max_loss=0):
    if not 0 <= max_loss <= 100:
        raise ValueError("invalid loss budget")
    failures = []
    for device, row in sorted(stats.items()):
        if not row["unique"]:
            failures.append(f"{device}: silent")
        elif row["missing"] * 100 > max_loss * row["expected"]:
            failures.append(f"{device}: loss budget exceeded")
        if row.get("clock_errors"):
            failures.append(f"{device}: inconsistent sampling clock")
    return failures
