"""Simulate the IoT VLAN locally or inspect a JSON Lines capture."""
import argparse
import json
import sys
from pathlib import Path

from . import analysis, model, simulate
from scripts import segmentation


def run(args):
    data = model.inventory(args.inventory)
    plan = segmentation.load(args.plan)
    checks = model.audit(data, plan)
    if args.action == "acl":
        return model.broker_acl(data), 0
    if args.action == "generate":
        if args.device is not None:
            if args.device not in data["devices"]:
                raise ValueError("device not registered")
            rows = simulate.stream(args.device, args.count, args.seed)
        else:
            rows = simulate.fleet(data, args.count, args.seed)
        if args.episode:
            if not args.device or sum(args.episode) - 1 > args.count:
                raise ValueError("specify a device and an episode inside the simulated window")
            rows = simulate.episode(rows, args.device, *args.episode)
        return "\n".join(model.encode(row) for row in rows), 0
    return json.dumps(checks, indent=2), 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=model.DEFAULT)
    parser.add_argument("--plan", type=Path, default=segmentation.DEFAULT)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("audit", help="check the modeled broker flows")
    commands.add_parser("acl", help="preview Mosquitto topic permissions")
    gen = commands.add_parser("generate", help="emit one JSON object per sample")
    gen.add_argument("--count", type=int, default=144)
    gen.add_argument("--seed", type=int, default=42)
    gen.add_argument("--device", help="generate a single registered sensor")
    gen.add_argument("--episode", type=int, nargs=2, metavar=("FIRST", "LENGTH"))
    args = parser.parse_args(argv)
    try:
        text, status = run(args)
        print(text)
        return status
    except (ValueError, OSError, RecursionError) as error:
        print(f"Telemetry error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
