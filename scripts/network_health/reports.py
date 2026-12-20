"""Portable text, machine-readable and offline browser reports."""
import csv
from dataclasses import asdict
import io
import json

from .core import Sample, state, summarize, transitions


def report(samples, source, threshold=50):
    if source not in ("demo", "lab"):
        raise ValueError("invalid source")
    if not samples:
        raise ValueError("at least one sample required")
    return {"version": 1, "source": source, "threshold_ms": threshold,
            "samples": [asdict(s) for s in samples],
            "links": summarize(samples, threshold), "events": transitions(samples, threshold)}


def serialize(data):
    return json.dumps(data, allow_nan=False, indent=2)


def replay(text, threshold=None):
    data = json.loads(text)
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("unsupported capture version")
    items = data.get("samples")
    if not isinstance(items, list) or not 1 <= len(items) <= 120:
        raise ValueError("invalid capture length")
    try:
        samples = [Sample(**item) for item in items]
    except (TypeError, OverflowError) as exc:
        raise ValueError("invalid capture record") from exc
    limit = data.get("threshold_ms") if threshold is None else threshold
    return report(samples, data.get("source"), limit)
