#!/usr/bin/env bash
# Consistent database + evidence backup. Keep backup_key outside the archive.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
python3 scripts/bootstrap.py
mkdir -p backups
backup_dir=$(mktemp -d .runtime/backup.XXXXXX)
trap 'rm -rf "$backup_dir"; docker compose start backend worker huey >/dev/null' EXIT
docker compose stop backend worker huey >/dev/null
docker compose exec -T postgres pg_dump -U khett -d khett --format=custom > "$backup_dir/database.dump"
cp .secrets/django_key .secrets/evidence_key .secrets/service_token .secrets/postgres_password "$backup_dir/"
tar -czf "$backup_dir/evidence.tar.gz" -C .runtime db
backup_file="backups/khett-$(date -u +%Y%m%dT%H%M%SZ).tar.gz.gpg"
tar -czf - -C "$backup_dir" . | gpg --batch --yes --pinentry-mode loopback --passphrase-file .secrets/backup_key --symmetric --cipher-algo AES256 --output "$backup_file"
printf 'Encrypted backup written to %s\nKeep .secrets/backup_key in a separate secure location.\n' "$backup_file"
