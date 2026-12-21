"""Campus sensor inventory and message contracts."""
from datetime import datetime
from ipaddress import IPv4Address
import json
import math
from pathlib import Path
import re

from scripts import segmentation

DEFAULT = Path(__file__).resolve().parents[2] / "netauto/iot/devices.json"
CHANNELS = ("temperature", "humidity", "pm25", "co2", "light", "noise")


def inventory(path=DEFAULT):
    data = segmentation.load(path)
    if not isinstance(data, dict) or set(data) != {"broker", "devices"}:
        raise ValueError("expected broker and devices")
    devices = data["devices"]
    if not isinstance(devices, dict) or not 1 <= len(devices) <= 32:
        raise ValueError("expected 1 to 32 devices")
    return validate(data)


def validate(data):
    for device in data["devices"]:
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,30}", device):
            raise ValueError(f"invalid device name: {device}")
    addresses = [data["broker"], *data["devices"].values()]
    if not all(isinstance(a, str) for a in addresses):
        raise ValueError("addresses must be IPv4 strings")
    if len(set(map(IPv4Address, addresses))) != len(addresses):
        raise ValueError("duplicate device address")
    return data


def placement(data, plan):
    validate(data)
    for address, expected in [(data["broker"], "SERVERS")] + [
        (address, "IOT") for address in data["devices"].values()
    ]:
        if segmentation.locate(plan, address) != expected or address == plan["vlans"][expected]["gateway"]:
            raise ValueError(f"{address} must be a non-gateway host in {expected}")


def audit(data, plan):
    placement(data, plan)
    checks = []
    for device, address in data["devices"].items():
        for port, expected in ((8883, "permit mqtt-tls"), (1883, "deny")):
            flow = segmentation.trace(plan, address, data["broker"], "tcp", port)
            if flow["result"] != expected:
                raise ValueError(f"{device}: unexpected decision for TCP/{port}")
            checks.append({"device": device, **flow})
    return checks


def topic(device):
    if not isinstance(device, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,30}", device):
        raise ValueError("invalid device")
    return f"campus/{device}/readings"


def broker_acl(data):
    lines = []
    for device in sorted(validate(data)["devices"]):
        if device == "collector":
            raise ValueError("reserved collector identity")
        lines.extend([f"user {device}", f"topic write {topic(device)}", ""])
    lines.extend(["user collector", "topic read campus/+/readings"])
    return "\n".join(lines)


def reading(item):
    fields = {"version", "device", "sequence", "timestamp", *CHANNELS}
    if not isinstance(item, dict) or set(item) != fields:
        raise ValueError("unexpected reading schema")
    if type(item["version"]) is not int or item["version"] != 1:
        raise ValueError("unsupported reading version")
    topic(item["device"])
    if type(item["sequence"]) is not int or not 1 <= item["sequence"] <= 2**31 - 1:
        raise ValueError("invalid sequence")
    stamp = item["timestamp"]
    if not isinstance(stamp, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp):
        raise ValueError("expected UTC timestamp")
    datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    for name in CHANNELS:
        value = item[name]
        if type(value) not in (int, float) or not -1e9 <= value <= 1e9 or not math.isfinite(value):
            raise ValueError(f"invalid {name}")
    if not 0 <= item["humidity"] <= 100 or item["temperature"] < -273.15:
        raise ValueError("invalid climate measurement")
    if any(item[k] < 0 for k in ("pm25", "light", "co2")):
        raise ValueError("negative concentration or light")
    return item


def encode(item):
    return json.dumps(reading(item), allow_nan=False, sort_keys=True, separators=(",", ":"))


def decode(line):
    if len(line.encode("utf-8")) > 4096:
        raise ValueError("reading exceeds 4096 bytes")
    try:
        return reading(json.loads(line, object_pairs_hook=segmentation.unique_keys))
    except RecursionError as error:
        raise ValueError("nested record") from error
