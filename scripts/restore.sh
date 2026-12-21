#!/usr/bin/env bash
# Intentional replacement; invoke only after verifying the selected backup.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ${2:-} != --replace-data ]]; then
  printf 'Usage: scripts/restore.sh backup.tar.gz.gpg --replace-data\nReplaces KHETT data. Stop user access and take a backup first.\n' >&2
  exit 2
fi
umask 077
restore_dir=$(mktemp -d .runtime/restore.XXXXXX)
trap 'rm -rf "$restore_dir"' EXIT
gpg --batch --pinentry-mode loopback --passphrase-file .secrets/backup_key --decrypt "$1" | tar -xzf - -C "$restore_dir"
for name in database.dump evidence.tar.gz django_key evidence_key service_token postgres_password; do test -s "$restore_dir/$name"; done
docker compose stop backend worker huey frontend codex analyzer
# Keep destination database credentials; the dump is restored over the local socket.
docker compose exec -T postgres pg_restore -U khett -d khett --clean --if-exists --no-owner < "$restore_dir/database.dump"
for name in django_key evidence_key service_token; do install -m 600 "$restore_dir/$name" ".secrets/$name"; done
mv .runtime/db ".runtime/db-before-restore-$(date -u +%Y%m%dT%H%M%SZ)"
tar -xzf "$restore_dir/evidence.tar.gz" -C .runtime
# Codex OAuth accounts are deliberately not backed up. Reconnect them if needed.
docker compose up -d --force-recreate --wait --wait-timeout 1200
printf 'Restore completed. Verify organization access, evidence downloads and reports.\n'
