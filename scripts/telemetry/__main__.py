"""Simulate the IoT VLAN locally or inspect a JSON Lines capture."""
import argparse
import json
import os
import sys
from pathlib import Path

from . import analysis, model, output, simulate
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
        if args.drop or args.duplicate or args.reorder:
            if not args.device:
                raise ValueError("select a device to simulate delivery faults")
            rows = simulate.transport(rows, args.device, args.drop, args.duplicate)
            if args.reorder:
                rows = simulate.reorder(rows, args.device)
            rows = list(rows)
            if not rows:
                raise ValueError("all samples dropped")
        return "\n".join(model.encode(row) for row in rows), 0
    if args.action == "inspect":
        if not args.capture.is_file() or args.capture.stat().st_size > 32 * 1024**2:
            raise ValueError("expected a capture file up to 32 MiB")
        with args.capture.open("rb") as source:
            lines = iter(lambda: source.readline(4097), b"")
            items = list(analysis.capture(line.decode("utf-8") for line in lines))
        if args.fleet:
            if args.expected is None:
                raise ValueError("fleet inspection requires --expected")
            stats = analysis.reconcile(items, data, args.expected)
        else:
            stats = analysis.report(items, args.expected)
        if set(stats) - set(data["devices"]):
            raise ValueError("unregistered device in capture")
        errors = analysis.violations(stats, args.max_loss) if args.max_loss is not None else []
        for error in errors:
            print(error, file=sys.stderr)
        if args.format == "prometheus":
            return output.metrics(stats), int(bool(errors))
        if args.format == "events":
            return output.timeline(stats), int(bool(errors))
        if args.format == "csv":
            return output.summary(stats), int(bool(errors))
        return json.dumps(stats, indent=2), int(bool(errors))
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
    gen.add_argument("--drop", type=int, default=0, help="drop every Nth sample")
    gen.add_argument("--duplicate", type=int, default=0, help="repeat every Nth delivered sequence")
    gen.add_argument("--reorder", action="store_true", help="swap adjacent deliveries")
    replay = commands.add_parser("inspect", help="analyze a JSON Lines file")
    replay.add_argument("capture", type=Path)
    replay.add_argument("--expected", type=int, help="samples per sensor including lost packets")
    replay.add_argument("--fleet", action="store_true", help="include silent inventory members")
    replay.add_argument("--max-loss", type=float, help="return 1 for clock faults or excess percentage lost")
    for command in commands.choices.values():
        command.add_argument("--output", type=Path, help="create a private file without overwriting")
    replay.add_argument("--format", choices=["json", "csv", "prometheus", "events"], default="json")
    args = parser.parse_args(argv)
    try:
        text, status = run(args)
        if args.output:
            def private(path, flags):
                return os.open(path, flags, 0o600)

            with open(args.output, "x", encoding="utf-8", opener=private) as stream:
                stream.write(text + "\n")
        else:
            print(text)
        return status
    except (ValueError, OSError, RecursionError) as error:
        print(f"Telemetry error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
