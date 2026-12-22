"""Offline analysis of cumulative full-duplex interface counters."""
import argparse
import csv
from datetime import datetime
from itertools import groupby
import io
import json
from pathlib import Path
import re
import sys

EXAMPLE = Path(__file__).resolve().parents[1] / "netauto/monitoring/counters.csv"
COUNTERS = ("rx_bytes", "tx_bytes", "rx_packets", "tx_packets", "errors", "discards")
FIELDS = ("timestamp", "node", "interface", "epoch", "speed_mbps", "bits", *COUNTERS)


def parse(row):
    if set(row) != set(FIELDS) or not all(isinstance(v, str) and v for v in row.values()):
        raise ValueError("invalid fields")
    data = row.copy()
    for name in ("speed_mbps", "bits", *COUNTERS):
        if not re.fullmatch("[0-9]{1,20}", row[name]):
            raise ValueError(f"expected unsigned integer for {name}")
        data[name] = int(row[name])
    return data
