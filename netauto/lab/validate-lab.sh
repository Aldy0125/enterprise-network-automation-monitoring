#!/usr/bin/env sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
cd "$ROOT"

python scripts/validate_topology.py
ansible-playbook \
    -i inventory/lab_hosts.yml \
    playbooks/render_frr_configs.yml \
    --syntax-check

printf 'Static lab preflight passed. No Docker containers or network devices were changed.\n'
