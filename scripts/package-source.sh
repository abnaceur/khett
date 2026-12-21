#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source_dir="${KHETT_STATE_ROOT:-.}/.runtime/source"
mkdir -p "$source_dir" .runtime
source_archive=$(mktemp .runtime/khett-source.XXXXXX.tar.gz)
trap 'rm -f "$source_archive"' EXIT
tar --exclude='./.git' --exclude='./upstream/.git' --exclude='./upstream/enterprise' \
 --exclude='./.runtime' --exclude='./.build' --exclude='./.secrets' --exclude='.env' --exclude='.env.*' \
 --exclude='./backups' --exclude='node_modules' --exclude='__pycache__' \
 --exclude='test-results' --exclude='.pytest_cache' --exclude='.venv' \
 -czf "$source_archive" .
chmod 644 "$source_archive"
mv -f "$source_archive" "$source_dir/khett-source.tar.gz"
printf 'Source archive ready.\n'
