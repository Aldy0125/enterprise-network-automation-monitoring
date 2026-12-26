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
    for name in ("node", "interface", "epoch"):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}", data[name]):
            raise ValueError(f"invalid {name}")
    stamp = data["timestamp"]
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp):
        raise ValueError("expected UTC seconds")
    datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    if not 1 <= data["speed_mbps"] <= 1000000:
        raise ValueError("invalid speed in Mbps")
    if data["bits"] not in (32, 64) or any(data[k] >= 1 << data["bits"] for k in COUNTERS):
        raise ValueError("counter exceeds 32 or 64 bit range")
    return data


def load(path=EXAMPLE):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 8 * 1024**2:
        raise ValueError("expected a CSV up to 8 MiB")
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("wrong CSV header")
        rows = []
        for row in reader:
            try:
                rows.append(parse(row))
            except ValueError as exc:
                raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
    if not rows:
        raise ValueError("empty capture")
    return rows


def series(rows):
    def key(row):
        return row["node"], row["interface"]

    result = {}
    for identity, items in groupby(sorted(rows, key=lambda row: (*key(row), row["timestamp"])), key=key):
        batch = list(items)
        if len({item["timestamp"] for item in batch}) != len(batch):
            raise ValueError(f"duplicate timestamp for {identity}")
        result[identity] = batch
    return result


def elapsed(a, b):
    if (a["node"], a["interface"]) != (b["node"], b["interface"]):
        raise ValueError("mixed interfaces")
    seconds = (datetime.fromisoformat(b["timestamp"][:-1]) - datetime.fromisoformat(a["timestamp"][:-1])).total_seconds()
    if seconds <= 0:
        raise ValueError("non-increasing timestamps")
    return int(seconds)


def discontinuity(a, b):
    if a["epoch"] != b["epoch"]:
        return "reset"
    if a["speed_mbps"] != b["speed_mbps"] or a["bits"] != b["bits"]:
        return "reconfigured"
    return None


def difference(a, b):
    if discontinuity(a, b):
        raise ValueError("counter baseline changed")
    modulus = 1 << a["bits"]
    return {key: (b[key] - a[key]) % modulus for key in COUNTERS}


def interval(a, b):
    seconds = elapsed(a, b)
    reason = discontinuity(a, b)
    row = {"node": a["node"], "interface": a["interface"], "start": a["timestamp"],
           "end": b["timestamp"], "seconds": seconds, "reason": reason}
    if reason:
        return row
    capacity = a["speed_mbps"] * 1000000 * seconds // 8
    if capacity >= 1 << a["bits"]:
        return {**row, "reason": "ambiguous_wrap"}
    delta = difference(a, b)
    if max(delta["rx_bytes"], delta["tx_bytes"]) > capacity:
        return {**row, "reason": "above_capacity"}
    if any(b[key] < a[key] for key in ("rx_packets", "tx_packets", "errors", "discards")):
        return {**row, "reason": "counter_decrease"}
    row["errors"] = delta["errors"]
    row["discards"] = delta["discards"]
    row["wraps"] = [k for k in ("rx_bytes", "tx_bytes") if b[k] < a[k]]
    for direction in ("rx", "tx"):
        octets = delta[direction + "_bytes"]
        row[direction + "_bps"] = octets * 8 / seconds
        row[direction + "_pct"] = 100 * row[direction + "_bps"] / (a["speed_mbps"] * 1e6)
        packets = delta[direction + "_packets"]
        row[direction + "_pps"] = packets / seconds
        row[direction + "_mean_bytes"] = octets / packets if packets else None
    return row


def intervals(rows):
    return [interval(a, b) for items in series(rows).values() for a, b in zip(items, items[1:])]


def summary(items):
    valid = [row for row in items if not row["reason"]]
    total = sum(row["seconds"] for row in items)
    duration = sum(row["seconds"] for row in valid)
    result = {"intervals": len(items), "valid": len(valid), "seconds": total,
              "measured_seconds": duration, "coverage_pct": 100 * duration / total if total else None}
    for key in ("rx_bps", "tx_bps", "rx_pct", "tx_pct", "rx_pps", "tx_pps"):
        result["mean_" + key] = sum(r[key] * r["seconds"] for r in valid) / duration if duration else None
    for key in ("rx_pct", "tx_pct"):
        peak = max(valid, key=lambda row: row[key], default=None)
        result["peak_" + key] = peak[key] if peak else None
        result["peak_" + key + "_end"] = peak["end"] if peak else None
    for key in ("errors", "discards"):
        result[key] = sum(row[key] for row in valid) if valid else None
    result["excluded"] = {}
    for row in items:
        reason = row["reason"]
        if reason:
            result["excluded"][reason] = result["excluded"].get(reason, 0) + 1
    return result


def saturation(items, threshold=80):
    if not 0 < threshold <= 100:
        raise ValueError("utilization threshold must be in (0, 100]")
    spans = []
    for row in items:
        if row["reason"] or max(row["rx_pct"], row["tx_pct"]) < threshold:
            continue
        if spans and spans[-1]["end"] == row["start"]:
            spans[-1]["end"] = row["end"]
            spans[-1]["seconds"] += row["seconds"]
        else:
            spans.append({k: row[k] for k in ("start", "end", "seconds")})
    return spans


def report(rows, threshold=80):
    results = []
    for (node, port), samples in series(rows).items():
        history = intervals(samples)
        results.append({"node": node, "interface": port, "summary": summary(history),
                        "saturation": saturation(history, threshold), "intervals": history})
    return results


def alerts(results, duration=30, coverage=95):
    if duration <= 0 or not 0 <= coverage <= 100:
        raise ValueError("invalid duration or minimum coverage")
    issues = []
    for entry in results:
        key = f"{entry['node']}/{entry['interface']}"
        stats = entry["summary"]
        if not stats["valid"]:
            issues.append(f"{key}: no usable intervals")
        elif stats["coverage_pct"] < coverage:
            issues.append(f"{key}: low coverage")
        if any(s["seconds"] >= duration for s in entry["saturation"]):
            issues.append(f"{key}: sustained utilization")
    return issues


def text_report(results):
    def fmt(value):
        return "n/a" if value is None else f"{value:.2f}%"

    lines = ["Port | Mean RX | Mean TX | Coverage | Valid intervals"]
    for entry in results:
        s = entry["summary"]
        lines.append(f"{entry['node']}/{entry['interface']} | {fmt(s['mean_rx_pct'])} | "
                     f"{fmt(s['mean_tx_pct'])} | {fmt(s['coverage_pct'])} | {s['valid']}/{s['intervals']}")
    return "\n".join(lines)


def export_csv(results):
    buffer = io.StringIO()
    columns = ("node", "interface", "start", "end", "seconds", "reason", "rx_bps", "tx_bps",
               "rx_pps", "tx_pps", "rx_pct", "tx_pct", "rx_mean_bytes", "tx_mean_bytes",
               "errors", "discards", "wraps")
    writer = csv.DictWriter(buffer, columns, lineterminator="\n")
    writer.writeheader()
    for entry in results:
        for row in entry["intervals"]:
            writer.writerow({**row, "wraps": "|".join(row.get("wraps", []))})
    return buffer.getvalue().rstrip()


def exposition(results):
    lines = []
    for key, suffix, factor, help_text in [
        ("mean_rx_bps", "receive_bits_per_second", 1, "Mean inbound bits per second."),
        ("mean_tx_bps", "transmit_bits_per_second", 1, "Mean outbound bits per second."),
        ("coverage_pct", "coverage_ratio", 0.01, "Fraction of usable measurement time."),
    ]:
        name = "campus_interface_" + suffix
        lines.extend([f"# HELP {name} {help_text}", f"# TYPE {name} gauge"])
        for entry in results:
            value = entry["summary"][key]
            if value is not None:
                labels = f'node="{entry["node"]}",interface="{entry["interface"]}"'
                lines.append(f"{name}{{{labels}}} {value * factor:.10g}")
    return "\n".join(lines)


def compare(baseline, candidate):
    def index(results):
        return {(r["node"], r["interface"]): r["summary"] for r in results}

    old, new = index(baseline), index(candidate)
    changes = []
    for key in sorted(old.keys() | new.keys()):
        entry = {"node": key[0], "interface": key[1]}
        if key not in old or key not in new:
            entry["state"] = "added" if key in new else "removed"
        else:
            entry["state"] = "present"
            for field in ("mean_rx_bps", "mean_tx_bps", "coverage_pct"):
                a, b = old[key][field], new[key][field]
                entry[field + "_delta"] = None if None in (a, b) else b - a
        changes.append(entry)
    return changes


def linux(document, node, stamp, epoch, speeds):
    """Convert an offline ip -j -s link snapshot using caller-supplied Mbps."""
    if not all(isinstance(field, str) and field for field in (node, stamp, epoch)):
        raise ValueError("expected explicit node, timestamp and epoch strings")
    if not isinstance(document, list):
        raise ValueError("expected iproute2 list")
    result = []
    for entry in document:
        try:
            port = entry["ifname"]
            if port not in speeds:
                continue
            counters = entry["stats64"]
            rx, tx = counters["rx"], counters["tx"]
            for side in (rx, tx):
                for key in ("bytes", "packets", "errors", "dropped"):
                    if type(side[key]) is not int or not 0 <= side[key] < 2**64:
                        raise ValueError("invalid Linux counter")
            row = dict(timestamp=stamp, node=node, interface=port, epoch=epoch,
                       speed_mbps=speeds[port], bits=64, rx_bytes=rx["bytes"], tx_bytes=tx["bytes"],
                       rx_packets=rx["packets"], tx_packets=tx["packets"],
                       errors=rx["errors"] + tx["errors"], discards=rx["dropped"] + tx["dropped"])
        except (KeyError, TypeError) as error:
            raise ValueError("invalid iproute2 counters") from error
        result.append(parse({key: str(value) for key, value in row.items()}))
    if len(result) != len(speeds) or {row["interface"] for row in result} != set(speeds):
        raise ValueError("expected one record for every requested interface")
    return result


def convert(snapshots):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError("expected nonempty snapshot list")
    seen = set()
    for snap in snapshots:
        try:
            if not isinstance(snap["speeds"], dict) or not snap["speeds"]:
                raise ValueError("expected port speeds")
            rows = linux(snap["links"], snap["node"], snap["timestamp"], snap["epoch"], snap["speeds"])
        except (KeyError, TypeError) as exc:
            raise ValueError("invalid snapshot metadata") from exc
        for row in rows:
            key = row["node"], row["interface"], row["timestamp"]
            if key in seen:
                node, port, stamp = key
                raise ValueError(f"duplicate timestamp for {node}/{port} at {stamp}")
            seen.add(key)
            writer.writerow(row)
    return output.getvalue().rstrip()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, nargs="?", default=EXAMPLE)
    formats = {"text": text_report, "csv": export_csv, "prometheus": exposition,
               "json": lambda data: json.dumps(data, indent=2, allow_nan=False)}
    parser.add_argument("--format", choices=formats, default="text")
    parser.add_argument("--node")
    parser.add_argument("--port")
    parser.add_argument("--threshold", type=float, default=80)
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--coverage", type=float, default=95)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--baseline", type=Path, help="compare entire CSV files and emit JSON")
    parser.add_argument("--convert", action="store_true", help="convert saved Linux JSON to CSV")
    args = parser.parse_args(argv)
    try:
        if args.convert:
            if args.baseline or args.check or args.node or args.port or args.format not in ("text", "csv"):
                raise ValueError("conversion only supports unfiltered CSV output")
            if not args.capture.is_file() or args.capture.stat().st_size > 8 * 1024**2:
                raise ValueError("expected saved JSON up to 8 MiB")
            print(convert(json.loads(args.capture.read_text(encoding="utf-8"))))
            return 0
        if args.baseline:
            if args.node or args.port or args.check or args.format not in ("text", "json"):
                raise ValueError("comparison requires whole captures without checks")
            print(json.dumps(compare(report(load(args.baseline)), report(load(args.capture))), indent=2))
            return 0
        rows = load(args.capture)
        rows = [row for row in rows if (args.node is None or row["node"] == args.node)
                and (args.port is None or row["interface"] == args.port)]
        if not rows:
            raise ValueError("no matching port")
        results = report(rows, args.threshold)
        issues = alerts(results, args.duration, args.coverage)
        print(formats[args.format](results))
        if args.check and issues:
            print("\n".join(issues), file=sys.stderr)
            return 1
        return 0
    except (ValueError, OSError, csv.Error, RecursionError) as exc:
        print(f"Counter analysis failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
