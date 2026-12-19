#!/bin/sh
set -eu

if ! ip link show br0 >/dev/null 2>&1; then
    ip link add name br0 type bridge
fi

ip link set dev br0 up
exec sleep infinity
