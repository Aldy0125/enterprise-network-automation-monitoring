#!/usr/bin/env sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
IMAGE="local/enam-l2-switch:0.1.0"

docker build \
    --tag "$IMAGE" \
    --file "$ROOT/netauto/lab/switch/Dockerfile" \
    "$ROOT/netauto/lab/switch"

printf 'Built local lab image: %s\n' "$IMAGE"
printf 'No Containerlab nodes were deployed.\n'
