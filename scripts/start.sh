#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
git submodule update --init --depth 1
python3 scripts/bootstrap.py
scripts/package-source.sh
BUILDX_BUILDER="${BUILDX_BUILDER:-default}" docker compose up -d --build --wait --wait-timeout 1200
printf 'KHETT is available at https://localhost:8443\n'
