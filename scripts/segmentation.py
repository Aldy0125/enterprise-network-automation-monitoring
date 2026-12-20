"""Offline campus segmentation planner. No deployment or network access."""
import argparse
import json
import re
import sys
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "netauto/policy/campus.json"


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def load(path=DEFAULT):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def validate(data):
    if not isinstance(data, dict) or set(data) != {"vlans", "services", "grants"}:
        raise ValueError("expected vlans, services and grants")
    vlans, services, grants = data["vlans"], data["services"], data["grants"]
    if not all(isinstance(section, dict) for section in (vlans, services, grants)):
        raise ValueError("sections must be objects")
    if set(vlans) != {"MGMT", "SERVERS", "USERS", "IOT", "GUEST", "UNUSED"}:
        raise ValueError("incomplete campus VLAN set")
    ids = set()
    networks = []
    for name, entry in vlans.items():
        if not isinstance(entry, dict):
            raise ValueError(f"{name}: invalid VLAN record")
        fields = {"id"} if name == "UNUSED" else {"id", "subnet", "gateway"}
        if set(entry) != fields:
            raise ValueError(f"{name}: unexpected VLAN fields")
        tag = entry["id"]
        if type(tag) is not int or not 2 <= tag <= 4094 or 1002 <= tag <= 1005:
            raise ValueError(f"{name}: invalid VLAN id")
        if tag in ids:
            raise ValueError(f"{name}: duplicate VLAN id")
        ids.add(tag)
        if name == "UNUSED":
            continue
        if not isinstance(entry["subnet"], str) or "/" not in entry["subnet"]:
            raise ValueError(f"{name}: expected CIDR")
        network = IPv4Network(entry["subnet"])
        if not network.subnet_of(IPv4Network("10.10.0.0/16")) or network.prefixlen > 30:
            raise ValueError(f"{name}: outside campus or insufficient addresses")
        if any(network.overlaps(other) for other in networks):
            raise ValueError(f"{name}: overlapping subnet")
        networks.append(network)
        gateway = entry["gateway"]
        if not isinstance(gateway, str) or not network.network_address < IPv4Address(gateway) < network.broadcast_address:
            raise ValueError(f"{name}: unusable gateway")
    for alias, spec in services.items():
        if alias == "any" or not re.fullmatch(r"[a-z][a-z0-9-]{0,30}", alias):
            raise ValueError("invalid service name")
        if not isinstance(spec, list) or len(spec) != 2 or spec[0] not in ("tcp", "udp"):
            raise ValueError(f"{alias}: expected transport and port")
        if type(spec[1]) is not int or not 1 <= spec[1] <= 65535:
            raise ValueError(f"{alias}: invalid port")
    if len(set(map(tuple, services.values()))) != len(services):
        raise ValueError("duplicate service tuple")
    expected = {"dns-udp": ["udp", 53], "dns-tcp": ["tcp", 53], "ntp": ["udp", 123],
                "mqtt-tls": ["tcp", 8883], "https": ["tcp", 443]}
    if any(services[name] != spec for name, spec in expected.items() if name in services):
        raise ValueError("named service outside baseline")
    routed = set(vlans) - {"UNUSED"}
    for source, destinations in grants.items():
        if source not in routed or not isinstance(destinations, dict):
            raise ValueError("invalid grant source")
        for target, aliases in destinations.items():
            if target not in routed or target == source:
                raise ValueError("invalid routed destination")
            if not isinstance(aliases, list) or not aliases or not all(isinstance(a, str) for a in aliases):
                raise ValueError("invalid service list")
            if aliases != ["any"] and (set(aliases) - set(services) or len(set(aliases)) != len(aliases)):
                raise ValueError("unknown or redundant grant")
            if source == "GUEST" or target == "MGMT":
                raise ValueError("protected boundary")
            if source != "MGMT":
                allowed = {("udp", 53), ("tcp", 53)}
                if source == "IOT":
                    allowed.update({("udp", 123), ("tcp", 8883)})
                elif source == "USERS":
                    allowed.add(("tcp", 443))
                if source not in {"IOT", "USERS"} or target != "SERVERS" or any(
                    a == "any" or tuple(services[a]) not in allowed for a in aliases
                ):
                    raise ValueError(f"{source}: service outside baseline")
    return data


def capacity(data):
    rows = []
    for name, entry in sorted(validate(data)["vlans"].items(), key=lambda item: item[1]["id"]):
        if name == "UNUSED":
            continue
        net = IPv4Network(entry["subnet"])
        rows.append({"zone": name, **entry, "clients": net.num_addresses - 3,
                     "broadcast": str(net.broadcast_address)})
    return rows


def locate(data, address):
    ip = IPv4Address(address)
    for row in capacity(data):
        network = IPv4Network(row["subnet"])
        if network.network_address < ip < network.broadcast_address:
            return row["zone"]
    raise ValueError("address is not a campus host")


def decide(data, source, target, proto, port):
    zones = set(validate(data)["vlans"]) - {"UNUSED"}
    if source not in zones or target not in zones or source == target:
        raise ValueError("specify two different routed zones")
    if proto not in ("udp", "tcp") or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid transport or port")
    for alias in data["grants"].get(source, {}).get(target, []):
        if alias == "any" or data["services"][alias] == [proto, port]:
            return f"permit {alias}"
    return "deny"


def matrix(data):
    zones = [row["zone"] for row in capacity(data)]
    return {source: {target: sorted(data["grants"].get(source, {}).get(target, []))
                     for target in zones if target != source} for source in zones}


def vlan_config(data):
    lines = []
    for name, entry in sorted(validate(data)["vlans"].items(), key=lambda item: item[1]["id"]):
        lines.extend([f"vlan {entry['id']}", f" name {name}", "!"])
    return "\n".join(lines)


def svi_config(data):
    lines = []
    for row in capacity(data):
        mask = IPv4Network(row["subnet"]).netmask
        lines.extend([f"interface Vlan{row['id']}", f" description {row['zone']}",
                      f" ip address {row['gateway']} {mask}", " shutdown", "!"])
    return "\n".join(lines)


def wildcard(cidr):
    net = IPv4Network(cidr)
    return f"{net.network_address} {net.hostmask}"


def acl_config(data):
    lines = ["! Initial flows only. No return traffic or interface bindings."]
    for source, destinations in matrix(data).items():
        origin = wildcard(data["vlans"][source]["subnet"])
        lines.append(f"ip access-list extended FROM_{source}")
        for target, aliases in destinations.items():
            dest = wildcard(data["vlans"][target]["subnet"])
            for alias in aliases:
                if alias == "any":
                    lines.append(f" permit ip {origin} {dest}")
                else:
                    proto, port = data["services"][alias]
                    lines.append(f" permit {proto} {origin} {dest} eq {port}")
        lines.extend([" deny ip any any", "!"])
    return "\n".join(lines)


def trace(data, source, target, protocol, port):
    left, right = locate(data, source), locate(data, target)
    outcome = decide(data, left, right, protocol, int(port))
    return {"from": left, "to": right, "protocol": protocol,
            "port": int(port), "result": outcome}


def changes(before, after):
    def permissions(plan):
        return {f"{s} -> {d} " + ("any" if a == "any" else "/".join(map(str, plan["services"][a])))
                for s, row in matrix(plan).items() for d, aliases in row.items() for a in aliases}

    old, new = permissions(before), permissions(after)
    zones = [name for name, spec in before["vlans"].items() if spec != after["vlans"][name]]
    return {"added": sorted(new - old), "removed": sorted(old - new),
            "changed_zones": sorted(zones)}


def review(data):
    rows = matrix(data)
    lines = ["| Source | " + " | ".join(rows) + " |", "|" + "---|" * (len(rows) + 1)]
    for source, row in rows.items():
        cells = ["local" if source == dst else ", ".join(row[dst]) or "deny" for dst in rows]
        lines.append(f"| {source} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def ports(data, assigned):
    validate(data)
    keys = {str(i) for i in range(1, 25)}
    if not isinstance(assigned, dict) or set(assigned) - keys:
        raise ValueError("expected access switch ports 1 through 24")
    for role in assigned.values():
        if not isinstance(role, str) or (role != "TRUNK" and role not in data["vlans"]):
            raise ValueError("unknown port role")
    return {str(i): assigned.get(str(i), "UNUSED") for i in range(1, 25)}


def access_config(data, assigned):
    lines = []
    for slot, role in ports(data, assigned).items():
        if role == "TRUNK":
            continue
        tag = data["vlans"][role]["id"]
        lines.extend([f"interface GigabitEthernet0/{slot}", " switchport mode access",
                      f" switchport access vlan {tag}"])
        if role == "UNUSED":
            lines.append(" shutdown")
        lines.append("!")
    return "\n".join(lines)


def trunk_config(data, assigned):
    allowed = ",".join(str(row["id"]) for row in capacity(data))
    lines = []
    for slot, role in ports(data, assigned).items():
        if role == "TRUNK":
            lines.extend([f"interface GigabitEthernet0/{slot}", " switchport mode trunk",
                          f" switchport trunk allowed vlan {allowed}", " switchport nonegotiate", "!"])
    return "\n".join(lines)


def audit_ports(data, assigned):
    roles = list(ports(data, assigned).values())
    required = [row["zone"] for row in capacity(data)] + ["TRUNK"]
    missing = [name for name in required if name not in roles]
    if missing:
        raise ValueError("missing port roles: " + ", ".join(missing))
    return {name: roles.count(name) for name in required + ["UNUSED"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=DEFAULT)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--show", choices=["capacity", "matrix", "markdown", "vlans", "svis", "acls"])
    modes.add_argument("--trace", nargs=4, metavar=("SRC", "DST", "PROTO", "PORT"))
    modes.add_argument("--baseline", type=Path)
    parser.add_argument("--ports", type=Path, help="port map for --switch")
    modes.add_argument("--switch", choices=["audit", "access", "trunk"])
    args = parser.parse_args(argv)
    if args.ports and not args.switch:
        parser.error("--ports requires --switch")
    try:
        data = validate(load(args.plan))
        render = {"capacity": capacity, "matrix": matrix, "markdown": review,
                  "vlans": vlan_config, "svis": svi_config, "acls": acl_config}
        result = render[args.show](data) if args.show else "Campus plan OK"
        if args.switch:
            assigned = load(args.ports or DEFAULT.with_name("ports.json"))
            result = audit_ports(data, assigned)
            if args.switch == "access":
                result = access_config(data, assigned)
            elif args.switch == "trunk":
                result = trunk_config(data, assigned)
        if args.baseline:
            result = changes(load(args.baseline), data)
        if args.trace:
            result = trace(data, *args.trace)
            print(json.dumps(result))
            return int(result["result"] == "deny")
        print(result if isinstance(result, str) else json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError) as error:
        print(f"Invalid plan: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
