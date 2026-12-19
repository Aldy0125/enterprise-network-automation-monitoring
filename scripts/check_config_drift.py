#!/usr/bin/env python3
"""Compare a generated FRR baseline with a captured running configuration."""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

IGNORED_PREFIXES = (
    "building configuration",
    "current configuration",
    "frr version ",
)


@dataclass(frozen=True)
class DriftReport:
    missing: tuple[str, ...]
    unexpected: tuple[str, ...]

    @property
    def clean(self) -> bool:
        return not self.missing and not self.unexpected


def normalize_config(text: str) -> tuple[str, ...]:
    """Normalize whitespace and remove FRR display wrappers and comments."""
    lines = []
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line.strip())
        if not line or line in {"!", "end"} or line.startswith(("!", "#")):
            continue
        if line.lower().startswith(IGNORED_PREFIXES):
            continue
        lines.append(line)
    return tuple(lines)


def compare_configs(expected_text: str, actual_text: str) -> DriftReport:
    """Return missing baseline directives and unexpected running directives.

    Directive order is ignored because FRR may serialize equivalent contexts
    in a different order. Duplicate directives are still counted.
    """
    expected = Counter(normalize_config(expected_text))
    actual = Counter(normalize_config(actual_text))
    missing = tuple(sorted((expected - actual).elements()))
    unexpected = tuple(sorted((actual - expected).elements()))
    return DriftReport(missing=missing, unexpected=unexpected)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", required=True, type=Path, help="generated FRR baseline")
    parser.add_argument("--actual", required=True, type=Path, help="captured running configuration")
    args = parser.parse_args()

    try:
        expected_text = args.expected.read_text(encoding="utf-8")
        actual_text = args.actual.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Unable to read configuration: {exc}", file=sys.stderr)
        return 1

    report = compare_configs(expected_text, actual_text)
    if report.clean:
        print("No configuration drift detected.")
        return 0

    print("Configuration drift detected.")
    for directive in report.missing:
        print(f"MISSING   {directive}")
    for directive in report.unexpected:
        print(f"UNEXPECTED {directive}")
    print("Review the diff before applying any corrective change.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
