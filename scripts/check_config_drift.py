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


def _normalized_lines(text: str):
    """Yield indentation and normalized directives, skipping display wrappers."""
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line.strip())
        if not line or line in {"!", "end"} or line.startswith(("!", "#")):
            continue
        if line.lower().startswith(IGNORED_PREFIXES):
            continue
        expanded = raw_line.expandtabs(8)
        yield len(expanded) - len(expanded.lstrip()), line


def normalize_config(text: str) -> tuple[str, ...]:
    """Normalize whitespace and remove FRR display wrappers and comments."""
    return tuple(line for _, line in _normalized_lines(text))


def _contextual_directives(text: str):
    """Retain parent directives based on FRR's relative indentation."""
    stack = []
    for indent, line in _normalized_lines(text):
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, line))
        yield tuple(directive for _, directive in stack)


def compare_configs(expected_text: str, actual_text: str) -> DriftReport:
    """Return missing baseline directives and unexpected running directives.

    Directive order is ignored within the same indentation context because
    FRR may serialize equivalent sections in a different order. Directives
    in different sections are distinct, and duplicates are still counted.
    """
    expected = Counter(_contextual_directives(expected_text))
    actual = Counter(_contextual_directives(actual_text))
    missing = tuple(" > ".join(path) for path in sorted((expected - actual).elements()))
    unexpected = tuple(" > ".join(path) for path in sorted((actual - expected).elements()))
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
