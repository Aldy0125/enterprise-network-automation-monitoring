#!/usr/bin/env python3
"""Read-only runtime checks for OSPF adjacency, OSPF routes, and router reachability."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable

CONTAINER_PREFIX = "clab-enterprise-network-automation-"
PING_COUNT = 3
ROUTERS = {
    "router-core-01": {
        "peer_router_id": "10.255.0.2",
        "peer_loopback": "10.255.0.2",
    },
    "router-core-02": {
        "peer_router_id": "10.255.0.1",
        "peer_loopback": "10.255.0.1",
    },
}


@dataclass(frozen=True)
class Verification:
    node: str
    check: str
    passed: bool
    detail: str


def _run(
    runner: Callable,
    node: str,
    command: list[str],
    timeout: int,
) -> str:
    if node not in ROUTERS:
        raise ValueError(f"Unsupported lab node: {node}")
    container = f"{CONTAINER_PREFIX}{node}"
    full_command = ["docker", "exec", container, *command]
    try:
        result = runner(full_command, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(str(exc)) from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or f"exit code {result.returncode}").strip()
        raise RuntimeError(detail)
    return (result.stdout or "").strip()


def _neighbor_is_full(output: str, router_id: str) -> bool:
    pattern = rf"(?m)^\s*{re.escape(router_id)}\s+\d+\s+Full(?:/\S+)?\b"
    return re.search(pattern, output) is not None


def _route_is_ospf(output: str, address: str) -> bool:
    prefix = re.escape(f"{address}/32")
    return re.search(rf"(?mi)^\s*O\S*\s+{prefix}\b", output) is not None


def _ping_has_no_loss(output: str) -> bool:
    # Fail closed on incomplete or concatenated ping transcripts.
    summaries = [
        line.strip() for line in output.splitlines()
        if re.search(r"packets? transmitted|packet loss", line, re.IGNORECASE)
    ]
    if len(summaries) != 1:
        return False
    match = re.fullmatch(
        r"([0-9]+) packets? transmitted,\s*([0-9]+) (?:packets? )?received,\s*"
        r"0(?:\.0+)?%\s*packet loss(?:,.*)?",
        summaries[0],
        re.IGNORECASE,
    )
    return match is not None and match.group(1) == match.group(2) == str(PING_COUNT)


def verify_lab(
    runner: Callable = subprocess.run,
    timeout: int = 15,
) -> list[Verification]:
    """Run read-only checks in both routers; no config is changed."""
    results: list[Verification] = []
    for node, peer in ROUTERS.items():
        try:
            output = _run(runner, node, ["vtysh", "-c", "show ip ospf neighbor"], timeout)
            passed = _neighbor_is_full(output, peer["peer_router_id"])
            results.append(
                Verification(
                    node,
                    "OSPF adjacency",
                    passed,
                    f"neighbor {peer['peer_router_id']} is Full" if passed else f"neighbor {peer['peer_router_id']} is not Full",
                )
            )
        except RuntimeError as exc:
            results.append(Verification(node, "OSPF adjacency", False, str(exc)))

        try:
            prefix = f"{peer['peer_loopback']}/32"
            output = _run(runner, node, ["vtysh", "-c", f"show ip route {prefix}"], timeout)
            passed = _route_is_ospf(output, peer["peer_loopback"])
            results.append(
                Verification(
                    node,
                    "OSPF route",
                    passed,
                    f"{prefix} learned through OSPF" if passed else f"{prefix} is not present as an OSPF route",
                )
            )
        except RuntimeError as exc:
            results.append(Verification(node, "OSPF route", False, str(exc)))

        try:
            output = _run(
                runner,
                node,
                ["ping", "-c", str(PING_COUNT), "-W", "2", peer["peer_loopback"]],
                timeout,
            )
            passed = _ping_has_no_loss(output)
            results.append(
                Verification(
                    node,
                    "Loopback ping",
                    passed,
                    f"peer {peer['peer_loopback']} reachable with 0% packet loss"
                    if passed
                    else f"could not confirm {PING_COUNT}/{PING_COUNT} replies and 0% packet loss for {peer['peer_loopback']}",
                )
            )
        except RuntimeError as exc:
            results.append(Verification(node, "Loopback ping", False, str(exc)))

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=15)
    args = parser.parse_args()

    results = verify_lab(timeout=args.timeout)
    for item in results:
        status = "PASS" if item.passed else "FAIL"
        print(f"[{status}] {item.node} / {item.check}: {item.detail}")

    failures = sum(not item.passed for item in results)
    print(f"Runtime verification: {len(results) - failures}/{len(results)} checks passed.")
    print("All checks are read-only; no router configuration is applied.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
