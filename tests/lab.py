"""Offline checks for the two device groups in the lab inventory."""
import re
from ipaddress import IPv4Address, IPv4Interface
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def read_yaml(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def devices():
    groups = read_yaml("inventory/hosts.yml")["all"]["children"]
    for group in ("routers", "switches"):
        hosts = groups[group]["hosts"]
        if not hosts:
            raise ValueError(f"Empty group: {group}")
        for host, connection in hosts.items():
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", host):
                raise ValueError(f"Invalid inventory name: {host}")
            data = read_yaml(f"inventory/host_vars/{host}.yml")
            yield group, host, connection["ansible_host"], data


def validate(records):
    names = set()
    addresses = {}
    for group, host, target, data in records:
        if host in names:
            raise ValueError(f"Duplicate device: {host}")
        names.add(host)
        router = group == "routers"
        hostname = data["router_hostname" if router else "switch_hostname"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", hostname):
            raise ValueError(f"{host}: invalid hostname")
        if not router:
            vlan = data["mgmt_vlan"]
            if type(vlan) is not int or not 1 <= vlan <= 4094:
                raise ValueError(f"{host}: invalid management VLAN")

        # Both interface templates use a /24. Loopbacks use a /32.
        interface = IPv4Interface(data["int_g0_1_ip" if router else "mgmt_ip"] + "/24")
        if interface.ip in (interface.network.network_address, interface.network.broadcast_address):
            raise ValueError(f"{host}: unusable interface address")
        # A device can use its own interface as its inventory address.
        ips = {IPv4Address(target), interface.ip}
        if router:
            loopback = IPv4Address(data["loopback_ip"])
            if loopback == interface.ip:
                raise ValueError(f"{host}: duplicate interface address")
            ips.add(loopback)
        for ip in ips:
            if ip in addresses:
                raise ValueError(f"{ip} shared by {addresses[ip]} and {host}")
            addresses[ip] = host
