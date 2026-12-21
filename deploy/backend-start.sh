#!/usr/bin/env bash
set -euo pipefail
if [[ ${KHETT_SKIP_BOOTSTRAP:-} == true ]]; then
  # Avoid upstream post_migrate seed/backfill hooks when restoring the same schema.
  # A real schema upgrade still applies migrations and their required hooks.
  python manage.py migrate --check --noinput || python manage.py migrate --noinput
else
  python manage.py migrate --noinput
fi
if [[ ${KHETT_SKIP_BOOTSTRAP:-} != true ]]; then
  python manage.py storelibraries
  python manage.py khett_bootstrap ${KHETT_SEED_DEMO:+--demo}
fi
exec gunicorn --bind 0.0.0.0:8000 --workers 2 --timeout 120 ciso_assistant.wsgi:application
