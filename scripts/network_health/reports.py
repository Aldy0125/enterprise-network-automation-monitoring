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
