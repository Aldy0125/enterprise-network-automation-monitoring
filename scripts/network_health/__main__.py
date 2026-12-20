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
    mode.add_argument("--live", action="store_true", help="ping the two isolated FRR peers")
    parser.add_argument("--rounds", type=int)
    parser.add_argument("--count", type=int)
    parser.add_argument("--interval", type=int)
    parser.add_argument("--format", choices=FORMATS, default="text")
    args = parser.parse_args(argv)
    try:
        options = {key: getattr(args, key) for key in ("rounds", "count", "interval")
                   if getattr(args, key) is not None}
        if options and not args.live:
            raise ValueError("probe options require --live")
        if args.live:
            data = reports.report(probe.collect(**options), "lab")
        else:
            data = reports.report(probe.demo(), "demo")
        print(FORMATS[args.format](data))
        return 0
    except (OSError, ValueError, RuntimeError, OverflowError) as exc:
        print(f"Monitor error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
