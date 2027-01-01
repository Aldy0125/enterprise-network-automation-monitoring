#!/usr/bin/env python3
"""Verify integrity and safe file layout of a local FRR backup snapshot."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

try:
    from .backup_frr_configs import SUPPORTED_NODES
except ImportError:  # Direct execution as python scripts/verify_backup_manifest.py
    from backup_frr_configs import SUPPORTED_NODES

TIMESTAMP_PATTERN = re.compile(r"^\d{8}T\d{6}Z$")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unique_object(pairs):
    """Reject ambiguous JSON objects instead of silently keeping the last field."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field in manifest")
        result[key] = value
    return result


def verify_backup(backup_dir: Path, check_permissions: bool = True) -> list[str]:
    """Return integrity errors without printing or modifying backup contents."""
    directory = Path(backup_dir)
    errors: list[str] = []

    if not directory.is_dir() or directory.is_symlink():
        return [f"backup path is not a regular directory: {directory}"]

    manifest_path = directory / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        return ["manifest.json is missing or is not a regular file"]

    try:
        manifest = json.loads(
            manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object
        )
    except (OSError, ValueError, RecursionError) as exc:
        return [f"manifest.json cannot be read: {exc}"]

    if not isinstance(manifest, dict):
        return ["manifest.json must contain a JSON object"]

    timestamp = manifest.get("created_at")
    if not isinstance(timestamp, str) or not TIMESTAMP_PATTERN.fullmatch(timestamp):
        errors.append("created_at must use UTC format YYYYMMDDTHHMMSSZ")
    if manifest.get("read_only") is not True:
        errors.append("manifest must identify the capture as read-only")

    routers = manifest.get("routers")
    if not isinstance(routers, list) or not routers:
        errors.append("manifest routers must be a non-empty list")
        routers = []

    seen_nodes: set[str] = set()
    expected_files: set[str] = set()

    for entry in routers:
        if not isinstance(entry, dict):
            errors.append("each router entry must be a JSON object")
            continue

        node = entry.get("node")
        filename = entry.get("file")
        checksum = entry.get("sha256")

        if node not in SUPPORTED_NODES:
            errors.append(f"unsupported router in manifest: {node}")
            continue
        if node in seen_nodes:
            errors.append(f"duplicate router entry: {node}")
            continue
        seen_nodes.add(node)

        expected_filename = f"{node}.conf"
        if filename != expected_filename:
            errors.append(f"{node}: file must be named {expected_filename}")
            continue
        expected_files.add(expected_filename)

        if not isinstance(checksum, str) or not re.fullmatch(r"[0-9a-f]{64}", checksum):
            errors.append(f"{node}: invalid SHA-256 value")
            continue

        config_path = directory / expected_filename
        if config_path.is_symlink() or not config_path.is_file():
            errors.append(f"{node}: backup configuration file is missing or not a regular file")
            continue

        try:
            actual_checksum = _sha256(config_path)
        except OSError as exc:
            errors.append(f"{node}: unable to read backup file: {exc}")
            continue

        if actual_checksum != checksum:
            errors.append(f"{node}: SHA-256 mismatch")

        if check_permissions and os.name == "posix":
            mode = config_path.stat().st_mode & 0o777
            if mode != 0o600:
                errors.append(f"{node}: file permissions must be 0600 (found {mode:04o})")

    actual_config_files = {
        path.name for path in directory.glob("*.conf") if path.is_file() or path.is_symlink()
    }
    for filename in sorted(actual_config_files - expected_files):
        errors.append(f"unexpected configuration file: {filename}")

    if check_permissions and os.name == "posix":
        directory_mode = directory.stat().st_mode & 0o777
        if directory_mode != 0o700:
            errors.append(f"backup directory permissions must be 0700 (found {directory_mode:04o})")
        manifest_mode = manifest_path.stat().st_mode & 0o777
        if manifest_mode != 0o600:
            errors.append(f"manifest permissions must be 0600 (found {manifest_mode:04o})")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-dir", required=True, type=Path)
    parser.add_argument("--skip-permission-check", action="store_true")
    args = parser.parse_args()

    errors = verify_backup(args.backup_dir, check_permissions=not args.skip_permission_check)
    if errors:
        print("Backup verification failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(f"Backup integrity verified: {args.backup_dir}")
    print("No files were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
