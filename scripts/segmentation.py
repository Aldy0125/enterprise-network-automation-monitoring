"""Offline campus segmentation planner. No deployment or network access."""
import argparse
import json
import re
import sys
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "netauto/policy/campus.json"


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def load(path=DEFAULT):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
