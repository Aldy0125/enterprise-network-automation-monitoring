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
