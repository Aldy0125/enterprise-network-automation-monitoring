#!/usr/bin/env python3
"""Read-only preflight checks before deploying the Containerlab FRR lab."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable

REQUIRED_BINARIES = ("docker", "containerlab")
REQUIRED_IMAGES = (
    "quay.io/frrouting/frr:containerlab-10.7.1",
    "local/enam-l2-switch:0.1.0",
)


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


def _run(runner: Callable, command: list[str], timeout: int = 10):
    try:
        return runner(command, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)


def run_preflight(
    which: Callable = shutil.which,
    runner: Callable = subprocess.run,
) -> list[Check]:
    """Check local prerequisites without pulling images or changing the host."""
    checks: list[Check] = []
    available: dict[str, bool] = {}

    for binary in REQUIRED_BINARIES:
        executable = which(binary)
        available[binary] = executable is not None
        if executable is None:
            checks.append(Check(binary, "FAIL", "executable not found in PATH"))
            continue

        version_command = [binary, "--version"] if binary == "docker" else [binary, "version"]
        result = _run(runner, version_command)
        if isinstance(result, tuple):
            checks.append(Check(binary, "FAIL", result[1]))
        elif result.returncode != 0:
            detail = (result.stderr or result.stdout or "version command failed").strip()
            checks.append(Check(binary, "FAIL", detail))
        else:
            detail = (result.stdout or result.stderr or "available").strip().splitlines()[0]
            checks.append(Check(binary, "PASS", detail))

    docker_ready = False
    if available["docker"]:
        result = _run(runner, ["docker", "info", "--format", "{{.ServerVersion}}"])
        if isinstance(result, tuple):
            checks.append(Check("docker daemon", "FAIL", result[1]))
        elif result.returncode != 0:
            detail = (result.stderr or result.stdout or "Docker daemon is unavailable").strip()
            checks.append(Check("docker daemon", "FAIL", detail))
        else:
            version = (result.stdout or "").strip() or "responding"
            checks.append(Check("docker daemon", "PASS", f"server {version}"))
            docker_ready = True

    if docker_ready:
        for image in REQUIRED_IMAGES:
            result = _run(runner, ["docker", "image", "inspect", image, "--format", "{{.Id}}"])
            if isinstance(result, tuple):
                checks.append(Check(f"image {image}", "WARN", result[1]))
            elif result.returncode == 0:
                image_id = (result.stdout or "").strip() or "present"
                checks.append(Check(f"image {image}", "PASS", image_id))
            else:
                if image.startswith("quay.io/"):
                    instruction = "pull it manually after reviewing the tag"
                else:
                    instruction = "build it with ./netauto/lab/build-switch.sh"
                checks.append(Check(f"image {image}", "WARN", f"not present; {instruction}"))
    else:
        checks.append(Check("container images", "WARN", "skipped because the Docker daemon is not ready"))

    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()

    checks = run_preflight()
    for check in checks:
        print(f"[{check.status}] {check.name}: {check.detail}")

    failures = sum(check.status == "FAIL" for check in checks)
    warnings = sum(check.status == "WARN" for check in checks)
    print(f"Preflight summary: {len(checks) - failures - warnings} passed, {warnings} warnings, {failures} failures.")
    print("This command is read-only: it does not pull images, create containers, or deploy the lab.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
