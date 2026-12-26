"""Portable text, machine-readable and offline browser reports."""
import csv
from dataclasses import asdict
import io
import json

from .core import Sample, state, summarize, transitions


def report(samples, source, threshold=50):
    if source not in ("demo", "lab"):
        raise ValueError("invalid source")
    # Serialization, per-link statistics and events need the same ordered input.
    samples = list(samples)
    if not samples:
        raise ValueError("at least one sample required")
    return {"version": 1, "source": source, "threshold_ms": threshold,
            "samples": [asdict(s) for s in samples],
            "links": summarize(samples, threshold), "events": transitions(samples, threshold)}


def serialize(data):
    return json.dumps(data, allow_nan=False, indent=2)


def replay(text, threshold=None):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate JSON key")
        return result

    try:
        data = json.loads(text, object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError("excessively nested capture") from exc
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("unsupported capture version")
    items = data.get("samples")
    if not isinstance(items, list) or not 1 <= len(items) <= 120:
        raise ValueError("invalid capture length")
    try:
        samples = [Sample(**item) for item in items]
    except (TypeError, OverflowError) as exc:
        raise ValueError("invalid capture record") from exc
    if any(sample.sent > 10 for sample in samples):
        raise ValueError("packet count exceeds live probe bounds")
    limit = data.get("threshold_ms") if threshold is None else threshold
    return report(samples, data.get("source"), limit)


def number(value):
    return "n/a" if value is None else f"{value:.2f}"


def console(data):
    lines = [f"Network health | {data['source'].upper()} | threshold {data['threshold_ms']} ms"]
    for row in data["links"]:
        lines.append(f"{row['node']} -> {row['peer']}  {row['latest']}  "
                     f"{row['received']}/{row['sent']} replies  loss {number(row['loss_pct'])}%  "
                     f"mean {number(row['mean_ms'])} ms  p95 {number(row['p95_ms'])} ms")
        lines.append(f"  {row['probes']} probes · longest outage {row['longest_down']} probes · "
                     f"timed replies {row['timed_replies']}/{row['received']} · "
                     f"mean absolute change {number(row['variation_ms'])} ms")
    return "\n".join(lines)


def csv_text(data):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["source", "sample", "node", "sent", "received", "avg_ms", "loss_pct", "state"])
    for index, item in enumerate(data["samples"], 1):
        s = Sample(**item)
        writer.writerow([data["source"], index, s.node, s.sent, s.received, s.avg_ms,
                         round(s.loss, 4), state(s, data["threshold_ms"])])
    return output.getvalue().rstrip()


def prometheus(data):
    lines = []
    metrics = {"loss_pct": ("loss_ratio", 0.01), "mean_ms": ("mean_rtt_seconds", 0.001),
               "p95_ms": ("p95_probe_rtt_seconds", 0.001), "down_probes": ("down_probes", 1)}
    for key, (suffix, scale) in metrics.items():
        name = "frr_window_" + suffix
        descriptions = {
            "loss_pct": "Fraction of packets lost in the sampled window.",
            "mean_ms": "Reply-weighted average round-trip time in seconds.",
            "p95_ms": "Nearest-rank 95th percentile of probe means in seconds.",
            "down_probes": "Probes with no replies in the current window.",
        }
        lines.append(f"# HELP {name} {descriptions[key]}")
        lines.append(f"# TYPE {name} gauge")
        for row in data["links"]:
            labels = f'node="{row["node"]}",peer="{row["peer"]}",source="{data["source"]}"'
            if row[key] is not None:
                lines.append(f"{name}{{{labels}}} {row[key] * scale:.10g}")
    return "\n".join(lines)


def timeline(data):
    lines = [f"State changes | {data['source'].upper()}"]
    for event in data["events"]:
        lines.append(f"#{event['sample']} {event['node']}: {event['before']} -> {event['after']}")
    if not data["events"]:
        lines.append("No state changes")
    return "\n".join(lines)
