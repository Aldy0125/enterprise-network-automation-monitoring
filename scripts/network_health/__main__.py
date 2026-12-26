"""Inspect sample data by default or opt in to read-only FRR probes."""
import argparse
import os
from pathlib import Path
import sys

from . import dashboard, probe, reports
from .core import Sample, state, validate_threshold

FORMATS = {"html": dashboard.html, "text": reports.console, "json": reports.serialize, "csv": reports.csv_text,
           "prometheus": reports.prometheus, "events": reports.timeline}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="use synthetic data (default)")
    mode.add_argument("--input", type=Path, help="replay a JSON capture without contacting routers")
    mode.add_argument("--live", action="store_true", help="ping the two isolated FRR peers")
    parser.add_argument("--rounds", type=int)
    parser.add_argument("--count", type=int)
    parser.add_argument("--interval", type=int)
    parser.add_argument("--threshold", type=float, help="degraded RTT in ms (default 50 or saved value)")
    parser.add_argument("--max-loss-pct", type=float,
                        help="exit 1 if any selected link exceeds this window loss percentage (0-100)")
    parser.add_argument("--fail-on", choices=["latest", "window"],
                        help="exit 1 for non-healthy latest links or any non-healthy probe")
    parser.add_argument("--output", type=Path, help="write a new private report without overwriting")
    parser.add_argument("--node", choices=list(probe.ROUTERS), help="filter the report after collection")
    parser.add_argument("--format", choices=FORMATS, default="text")
    args = parser.parse_args(argv)
    try:
        options = {key: getattr(args, key) for key in ("rounds", "count", "interval")
                   if getattr(args, key) is not None}
        if options and not args.live:
            raise ValueError("probe options require --live")
        limit = 50 if args.threshold is None else args.threshold
        validate_threshold(limit)
        if args.max_loss_pct is not None and not 0 <= args.max_loss_pct <= 100:
            raise ValueError("--max-loss-pct must be between 0 and 100")
        if args.input:
            if not args.input.is_file():
                raise ValueError("expected a capture file")
            with args.input.open("rb") as stream:
                raw = stream.read(262145)
            if len(raw) > 262144:
                raise ValueError("capture exceeds 256 KiB")
            data = reports.replay(raw.decode("utf-8"), args.threshold)
        elif args.live:
            data = reports.report(probe.collect(**options), "lab", limit)
        else:
            data = reports.report(probe.demo(), "demo", limit)
        if args.node:
            samples = [Sample(**item) for item in data["samples"] if item["node"] == args.node]
            data = reports.report(samples, data["source"], data["threshold_ms"])
        content = FORMATS[args.format](data)
        if args.output:
            def private_file(path, flags):
                return os.open(path, flags, 0o600)

            with open(args.output, "x", encoding="utf-8", opener=private_file) as stream:
                stream.write(content + "\n")
        else:
            print(content)
        if args.max_loss_pct is not None and any(
            link["loss_pct"] > args.max_loss_pct for link in data["links"]
        ):
            return 1
        if args.fail_on == "latest":
            return int(any(link["latest"] != "healthy" for link in data["links"]))
        if args.fail_on == "window":
            return int(any(state(Sample(**item), data["threshold_ms"]) != "healthy"
                           for item in data["samples"]))
        return 0
    except (OSError, ValueError, RuntimeError, OverflowError) as exc:
        print(f"Monitor error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
