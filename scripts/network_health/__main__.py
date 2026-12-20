"""Inspect sample data by default or opt in to read-only FRR probes."""
import argparse
from pathlib import Path
import sys

from . import probe, reports

FORMATS = {"text": reports.console, "json": reports.serialize, "csv": reports.csv_text,
           "prometheus": reports.prometheus, "events": reports.timeline}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="use synthetic data (default)")
    parser.add_argument("--format", choices=FORMATS, default="text")
    args = parser.parse_args(argv)
    try:
        data = reports.report(probe.demo(), "demo")
        print(FORMATS[args.format](data))
        return 0
    except (OSError, ValueError, RuntimeError, OverflowError) as exc:
        print(f"Monitor error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
