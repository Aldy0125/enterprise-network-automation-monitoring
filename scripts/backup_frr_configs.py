#!/usr/bin/env python3
"""Create private, timestamped backups of running FRR configurations.

The script is read-only with respect to routers: it uses docker exec + vtysh
show running-config and writes the returned text to a local backup directory.
It never applies configuration to a device.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BACKUP_ROOT = ROOT / "netauto" / "automation" / "backups"
CONTAINER_PREFIX = "clab-enterprise-network-automation-"
SUPPORTED_NODES = ("router-core-01", "router-core-02")
TIMESTAMP_PATTERN = re.compile(r"^\d{8}T\d{6}Z$")


def _container_name(node: str) -> str:
    if node not in SUPPORTED_NODES:
        raise ValueError(f"Unsupported lab node: {node}")
    return f"{CONTAINER_PREFIX}{node}"


def _capture_running_config(
    node: str,
    runner: Callable = subprocess.run,
    timeout: int = 20,
) -> str:
    command = [
        "docker",
        "exec",
        _container_name(node),
        "vtysh",
        "-c",
        "show running-config",
    ]
    try:
        result = runner(command, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"{node}: unable to read running configuration: {exc}") from exc

    if result.returncode != 0:
        detail = (result.stderr or "").strip() or f"docker exec exited with {result.returncode}"
        raise RuntimeError(f"{node}: {detail}")

    config = (result.stdout or "").strip()
    if not config:
        raise RuntimeError(f"{node}: running configuration is empty")
    return config + "\n"


def backup_configs(
    nodes: Sequence[str] = SUPPORTED_NODES,
    output_root: Path = DEFAULT_BACKUP_ROOT,
    timestamp: str | None = None,
    runner: Callable = subprocess.run,
    timeout: int = 20,
) -> Path:
    """Back up selected lab routers and atomically publish a complete snapshot."""
    selected = tuple(nodes)
    if not selected:
        raise ValueError("Select at least one router to back up")
    if len(set(selected)) != len(selected):
        raise ValueError("Duplicate router names are not allowed")
    for node in selected:
        _container_name(node)

    stamp = timestamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if not TIMESTAMP_PATTERN.fullmatch(stamp):
        raise ValueError("Timestamp must use UTC format YYYYMMDDTHHMMSSZ")

    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    destination = root / stamp
    if destination.exists():
        raise FileExistsError(f"Backup already exists: {destination}")

    temporary = Path(tempfile.mkdtemp(prefix=f".{stamp}.", dir=root))
    os.chmod(temporary, 0o700)
    manifest = {
        "created_at": stamp,
        "source": "docker exec <container> vtysh -c 'show running-config'",
        "read_only": True,
        "routers": [],
    }

    try:
        for node in selected:
            config = _capture_running_config(node, runner=runner, timeout=timeout)
            filename = f"{node}.conf"
            target = temporary / filename
            target.write_text(config, encoding="utf-8")
            os.chmod(target, 0o600)
            manifest["routers"].append(
                {
                    "node": node,
                    "file": filename,
                    "sha256": hashlib.sha256(config.encode("utf-8")).hexdigest(),
                }
            )

        manifest_path = temporary / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        os.chmod(manifest_path, 0o600)
        temporary.rename(destination)
        return destination
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", action="append", choices=SUPPORTED_NODES, dest="nodes")
    parser.add_argument("--output-root", type=Path, default=DEFAULT_BACKUP_ROOT)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()

    try:
        destination = backup_configs(
            nodes=args.nodes or SUPPORTED_NODES,
            output_root=args.output_root,
            timeout=args.timeout,
        )
    except (FileExistsError, OSError, RuntimeError, ValueError) as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1

    print(f"Backup completed: {destination}")
    print("Files are private local artifacts; do not commit configuration backups.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
