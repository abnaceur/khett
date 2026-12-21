#!/usr/bin/env python3
"""Generate deployment-local secrets without displaying or overwriting them."""
import base64
import os
import secrets
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
os.umask(0o077)
folder=ROOT/'.secrets'; folder.mkdir(mode=0o700,exist_ok=True)
for name,value in {'django_key':secrets.token_urlsafe(64),'postgres_password':secrets.token_urlsafe(40),'admin_password':secrets.token_urlsafe(32),'backup_key':secrets.token_urlsafe(64),'service_token':secrets.token_urlsafe(48),'evidence_key':base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()}.items():
    p=folder/name
    if not p.exists():
        with p.open('x') as f: f.write(value+'\n')
        p.chmod(0o600)
# Docker Compose bind secrets retain host ownership; service UID is the host owner.
env=ROOT/'.env'
if not env.exists():
    env.write_text(f'KHETT_UID={os.getuid()}\nKHETT_GID={os.getgid()}\nKHETT_URL=https://localhost:8443\nKHETT_SEED_DEMO=1\n')
for name in ['db','postgres','qdrant','codex','caddy','caddy-config','source']:
    p=ROOT/'.runtime'/name; p.mkdir(parents=True,exist_ok=True)
    if name in ['db','codex']: p.chmod(0o700)
print('Deployment secrets are ready in .secrets/ (private; never committed). Existing values were preserved.')
print('Administrator: abdeljalil@42abudhabi.ae. Retrieve its initial password locally from .secrets/admin_password.')
