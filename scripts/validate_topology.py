#!/usr/bin/env python3
"""Validate the repository's Containerlab topology without deploying it."""
from __future__ import annotations

import argparse
import re
import sys
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
LAB_DIR = ROOT / "netauto" / "lab"
TOPOLOGY_PATH = LAB_DIR / "enterprise.clab.yml"
FRR_IMAGE = "quay.io/frrouting/frr:containerlab-10.7.1"
SWITCH_IMAGE = "local/enam-l2-switch:0.1.0"
ROUTERS = ("router-core-01", "router-core-02")
EXPECTED_NODES = {
    *ROUTERS,
    "switch-access-01",
    "br0|switch-access-01",
}


def _interface_address(config: str, interface_name: str) -> IPv4Interface:
    current_interface = None
    for line in config.splitlines():
        stripped = line.strip()
        if stripped.startswith("interface "):
            current_interface = stripped.split(maxsplit=1)[1]
        elif current_interface == interface_name and stripped.startswith("ip address "):
            return IPv4Interface(stripped.split()[2])
    raise ValueError(f"missing IPv4 address on interface {interface_name}")


def _ospf_router_id(config: str) -> IPv4Address:
    match = re.search(r"^\s*ospf router-id\s+(\S+)\s*$", config, re.MULTILINE)
    if not match:
        raise ValueError("missing OSPF router-id")
    return IPv4Address(match.group(1))


def _ospf_networks(config: str) -> set[IPv4Network]:
    values = re.findall(
        r"^\s*network\s+(\S+)\s+area\s+0\s*$",
        config,
        re.MULTILINE,
    )
    return {IPv4Network(value, strict=False) for value in values}


def validate_topology(document: dict, root: Path = ROOT) -> bool:
    """Raise ValueError when the lab definition violates project safety rules."""
    errors: list[str] = []
    lab_dir = Path(root) / "netauto" / "lab"

    if not isinstance(document, dict):
        raise ValueError("topology document must be a YAML mapping")

    if document.get("name") != "enterprise-network-automation":
        errors.append("lab name must remain enterprise-network-automation")

    management = document.get("mgmt")
    if not isinstance(management, dict):
        errors.append("management network definition is required")
        management = {}

    try:
        management_network = IPv4Network(str(management.get("ipv4-subnet", "")), strict=True)
    except ValueError:
        management_network = None
        errors.append("mgmt.ipv4-subnet must be a valid IPv4 network")

    if management.get("network") != "enam-mgmt":
        errors.append("management network must use the isolated enam-mgmt name")

    topology = document.get("topology")
    nodes = topology.get("nodes") if isinstance(topology, dict) else None
    if not isinstance(nodes, dict):
        errors.append("topology.nodes must be a YAML mapping")
        nodes = {}

    if set(nodes) != EXPECTED_NODES:
        errors.append(
            "topology must contain exactly two FRR routers, the isolated switch "
            "container, and its namespace bridge"
        )

    management_ips: set[IPv4Address] = set()
    router_ids: set[IPv4Address] = set()
    loopbacks: set[IPv4Address] = set()
    uplink_addresses: set[IPv4Address] = set()
    uplink_networks: list[IPv4Network] = []

    for router_name in ROUTERS:
        node = nodes.get(router_name)
        if not isinstance(node, dict):
            errors.append(f"{router_name} node is required")
            continue

        if node.get("kind") != "frr":
            errors.append(f"{router_name} must use the native frr kind")
        if node.get("image") != FRR_IMAGE:
            errors.append(f"{router_name} must use the pinned FRR containerlab image")
        if node.get("privileged") is not False:
            errors.append(f"{router_name} must not run privileged")
        if not {"NET_ADMIN", "NET_RAW"}.issubset(set(node.get("cap-add", []))):
            errors.append(f"{router_name} must request only the required routing capabilities")
        if "ospfd" not in node.get("daemons", []):
            errors.append(f"{router_name} must enable ospfd")
        if node.get("enforce-startup-config") is not True:
            errors.append(f"{router_name} must enforce the reviewed startup configuration")
        if node.get("ports") or node.get("binds"):
            errors.append(f"{router_name} must not publish host ports or mount host files")

        try:
            management_ip = IPv4Address(str(node.get("mgmt-ipv4", "")))
            if management_network is None or management_ip not in management_network:
                errors.append(f"{router_name} management address must belong to enam-mgmt")
            if management_ip in management_ips:
                errors.append(f"duplicate management address: {management_ip}")
            management_ips.add(management_ip)
        except ValueError:
            errors.append(f"{router_name} must have a valid IPv4 mgmt-ipv4")

        startup_config = node.get("startup-config")
        if not isinstance(startup_config, str) or not startup_config:
            errors.append(f"{router_name} must declare startup-config")
            continue

        config_path = (lab_dir / startup_config).resolve()
        try:
            config_path.relative_to(lab_dir.resolve())
        except ValueError:
            errors.append(f"{router_name} startup-config must stay inside netauto/lab")
            continue
        if not config_path.is_file():
            errors.append(f"{router_name} startup-config does not exist: {startup_config}")
            continue

        config = config_path.read_text(encoding="utf-8")
        try:
            router_id = _ospf_router_id(config)
            loopback = _interface_address(config, "lo")
            uplink = _interface_address(config, "eth1")
            ospf_networks = _ospf_networks(config)
        except ValueError as exc:
            errors.append(f"{router_name} config: {exc}")
            continue

        if router_id != loopback.ip:
            errors.append(f"{router_name} OSPF router-id must match its loopback address")
        if loopback.network.prefixlen != 32:
            errors.append(f"{router_name} loopback must use a /32")
        if router_id in router_ids:
            errors.append(f"duplicate OSPF router-id: {router_id}")
        if loopback.ip in loopbacks:
            errors.append(f"duplicate loopback address: {loopback.ip}")
        if uplink.ip in uplink_addresses:
            errors.append(f"duplicate data-plane address: {uplink.ip}")

        router_ids.add(router_id)
        loopbacks.add(loopback.ip)
        uplink_addresses.add(uplink.ip)
        uplink_networks.append(uplink.network)

        if uplink.network not in ospf_networks:
            errors.append(f"{router_name} OSPF must advertise its data-plane network")
        if loopback.network not in ospf_networks:
            errors.append(f"{router_name} OSPF must advertise its loopback")

        if management_network is not None and uplink.network.overlaps(management_network):
            errors.append(f"{router_name} data-plane network overlaps management network")

    if len(uplink_networks) == len(ROUTERS) and uplink_networks[0] != uplink_networks[1]:
        errors.append("both routers must share the same Layer 2 data-plane subnet")

    switch = nodes.get("switch-access-01")
    if not isinstance(switch, dict):
        errors.append("switch-access-01 node is required")
    else:
        if switch.get("kind") != "linux" or switch.get("image") != SWITCH_IMAGE:
            errors.append("switch-access-01 must use the pinned local Linux bridge image")
        if switch.get("network-mode") != "none":
            errors.append("switch-access-01 must not join a host or management network")
        if switch.get("privileged") is not False:
            errors.append("switch-access-01 must not run privileged")
        if "NET_ADMIN" not in switch.get("cap-add", []):
            errors.append("switch-access-01 needs NET_ADMIN to create its private bridge")
        if switch.get("ports") or switch.get("binds"):
            errors.append("switch-access-01 must not publish ports or mount host files")

    bridge = nodes.get("br0|switch-access-01")
    if not isinstance(bridge, dict):
        errors.append("namespace-bound br0 bridge node is required")
    else:
        if bridge.get("kind") != "bridge":
            errors.append("br0|switch-access-01 must use bridge kind")
        if bridge.get("network-mode") != "container:switch-access-01":
            errors.append("the L2 bridge must stay inside the switch container namespace")
        if not isinstance(bridge.get("startup-delay"), (int, float)) or bridge["startup-delay"] < 1:
            errors.append("namespace bridge needs at least one second startup delay")

    expected_links = {
        frozenset(("router-core-01:eth1", "br0|switch-access-01:r1eth1")),
        frozenset(("router-core-02:eth1", "br0|switch-access-01:r2eth1")),
    }
    actual_links = set()
    links = topology.get("links", []) if isinstance(topology, dict) else []
    for link in links if isinstance(links, list) else []:
        endpoints = link.get("endpoints", []) if isinstance(link, dict) else []
        if isinstance(endpoints, list):
            actual_links.add(frozenset(endpoints))
    if actual_links != expected_links:
        errors.append("links must connect each router eth1 to its dedicated port on the private L2 bridge")

    if errors:
        raise ValueError("\n".join(f"- {error}" for error in errors))
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--topology",
        type=Path,
        default=TOPOLOGY_PATH,
        help="path to the Containerlab YAML file",
    )
    args = parser.parse_args()

    try:
        document = yaml.safe_load(args.topology.read_text(encoding="utf-8"))
        validate_topology(document, ROOT)
    except (OSError, yaml.YAMLError, ValueError) as exc:
        print(f"Topology validation failed:\n{exc}", file=sys.stderr)
        return 1

    print(f"Topology validation passed: {args.topology}")
    print("Static validation only; no Docker container or network device was contacted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
