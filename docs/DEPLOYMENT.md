# Deployment and operations

## Configuration

`python3 scripts/bootstrap.py` creates owner-readable local secrets and `.env`.
It preserves existing secrets. Never put passwords in Compose YAML, image layers,
Git, shell arguments or screenshots. `.secrets/admin_password` is only the initial
password; changing the account password does not update that bootstrap file.

| Variable | Purpose |
| --- | --- |
| KHETT_URL | Canonical HTTPS URL; defaults to https://localhost:8443 |
| KHETT_ALLOWED_HOSTS | Comma-separated backend hostnames; include backend and your public host |
| KHETT_UID / KHETT_GID | Host owner IDs for private bind mounts and Compose secrets |
| KHETT_SEED_DEMO | Nonempty seeds the demo on first start; empty omits it |
| KHETT_CODEX_MODEL | Optional model available to the connected account; empty uses Codex default |

Secrets: Django signing key, database password, initial administrator password,
evidence encryption key, internal service token and a separate backup encryption key.
Protect the evidence key: losing it makes uploaded evidence unreadable. Account
credentials persist under `.runtime/codex/<organization UUID>/` with directory mode
0700. Use host storage encryption and access controls for production volumes.

## Production

Production is configured for **https://khett.42abudhabi.ae**. The isolated development
copy uses **https://localhost:9443**. Both start from the **same encrypted snapshot of
the current installation**, including every PostgreSQL table and sequence, users,
password hashes, MFA settings, permissions, audit history, native GRC records,
encrypted evidence, uploaded media and Qdrant storage. This is a one-time clone;
subsequent changes are independent, with no automatic synchronization.

The original local installation remains at `https://localhost:8443`. Separate
Compose project names, private state directories, subnets and named volumes prevent
development and production from sharing database, document, vector or Codex storage.
The database password and internal service token are new for each environment;
the evidence and Django keys travel with the encrypted seed to preserve stored data.
Managed Codex OAuth credentials and host Codex credentials are excluded. Sign in
separately through each environment's organization settings after migration.

Prerequisites: Python **3.12+**, GnuPG, Docker Compose **2.24.4+**, and the pinned
community source and overlays. Allow disk space for the encrypted archive, temporary
decrypted snapshot and restored database. Work from the repository root.

On the existing installation, create the initial seed (briefly stops application
services and resumes only those that were running):

```sh
python3 scripts/environment.py export backups/khett-seed-YYYYMMDD.tar.gz.gpg
```

The archive contains a complete custom-format `pg_dump`, document files, offline
Qdrant storage and the required encryption/signing keys. It is encrypted with
`.secrets/backup_key`. Transfer that key separately from the archive. The export
records every table's row count and content fingerprint, sequence state, file
SHA-256 checksums and the community source tree digest. Import verifies them before
writing a completion marker. Archives, keys, environment configuration and restored
data are excluded from Git, Docker build contexts and the public source download.

Initialize both environments and import **the identical archive**:

```sh
python3 scripts/environment.py init development
python3 scripts/environment.py init production --url https://khett.42abudhabi.ae
python3 scripts/environment.py seed development backups/khett-seed-YYYYMMDD.tar.gz.gpg --key-file .secrets/backup_key
python3 scripts/environment.py seed production backups/khett-seed-YYYYMMDD.tar.gz.gpg --key-file .secrets/backup_key
BUILDX_BUILDER=default python3 scripts/environment.py up development --build
```

On a separate production host, transfer the code/source, seed and separate key,
then run only `init production`, `seed production` and `up production --build` there.
Use the transferred key's private path for `--key-file`; do not copy the developer's
`.env`, entire `.secrets` directory or Codex cache. `init` generates owner IDs and
new infrastructure secrets on the destination. It preserves an existing configuration.

Private configuration is `.env.development` / `.env.production`; persistent files
and secrets are under `.runtime/environments/development` / `production`. Review the
generated hostnames and subnets before launch. Containers use the source code from
the current checkout; rebuild after code changes. Existing account passwords/MFA
remain those from the source database, **not** the newly generated bootstrap password.
Seeded environments skip library/demo/account bootstrap so startup cannot invent new
records. Django migrations still run when starting an updated application.

Import refuses an existing seed marker, nonempty database, document directory,
Codex directory or Qdrant volume. It never merges into or overwrites an existing
deployment. If an import fails, services remain stopped and no success marker is
written; inspect that isolated destination before deliberately recreating it and
retrying. `up` refuses an environment without a verified seed. Do not bypass these
guards with a raw Compose `up` on an unseeded deployment.

Once the destination host, DNS and certificate path are ready:

```sh
BUILDX_BUILDER=default python3 scripts/environment.py up production --build
python3 scripts/environment.py compose production ps
```

The production override publishes ports 80/443 for Caddy's certificate management. Internal
PostgreSQL, Qdrant, analyzer and Codex endpoints do not publish host ports. HSTS and
secure cookies are enabled. DNS must reach the production host and the certificate
authority must be able to validate the hostname. If deployment is private-only,
provide an organization-trusted certificate or configure an appropriate DNS challenge;
public HTTP validation cannot reach an RFC1918 address. Restrict host firewall access, protect backups, configure
monitoring, verify restoration, enroll administrators in MFA and review upstream
security updates before exposing the service. SMTP is not configured by default;
configure upstream mail settings for invitations and password recovery if required.

Use the wrapper for all environment-specific operations, for example:

```sh
python3 scripts/environment.py compose development exec backend python manage.py test khett --noinput
KHETT_TEST_ENVIRONMENT=development node tests/security-browser.mjs
KHETT_TEST_ENVIRONMENT=development node tests/responsive-browser.mjs
python3 scripts/environment.py export backups/production-YYYYMMDD.tar.gz.gpg --source production --key-file .runtime/environments/production/.secrets/backup_key
```

The security and responsive browser checks create disposable accounts/records and
retain audit history; run them on development before public production acceptance.
The existing `scripts/backup.sh` / `restore.sh` below target the original local
installation. Use `environment.py export --source production` for a complete seeded
production backup, then restore to a fresh isolated destination with `seed production`.

Codex device login requires the account holder to complete OpenAI authentication.
Enable device-code login in ChatGPT personal security or workspace permissions.
The connection panel updates while the code is pending, supports cancellation and
shows expired/failed attempts. No host developer credentials are imported. See the official [Codex authentication
guide](https://learn.chatgpt.com/docs/auth) and [app-server account API](https://learn.chatgpt.com/docs/app-server).

No enterprise-only upstream capabilities are enabled. Availability of upstream SSO,
advanced features and framework content depends on the community release and the
applicable licenses; the separately licensed enterprise code is not a workaround.

## Users and organizations

Platform administrators create organizations in KHETT Settings. Organization admins
assign existing users to admin, analyst, auditor or viewer roles. To provision a new
local identity without SMTP:

```sh
docker compose exec backend python manage.py khett_user person@example.com \
  --organization ORGANIZATION_UUID --role analyst \
  --password-output /code/db/new-user-password
```

Retrieve the generated password from `.runtime/db/new-user-password` locally, transfer
it securely and remove that temporary file after delivery. The command refuses to
overwrite an identity or output file. Users manage MFA/passwords in Profile & MFA.
A platform superuser intentionally has access to all organizations.

## Backups and restoration

```sh
scripts/backup.sh
scripts/restore.sh backups/SELECTED-BACKUP.tar.gz.gpg --replace-data
```

Backup briefly stops backend/worker writes, dumps PostgreSQL and includes encrypted
evidence plus its key in a GPG-encrypted archive. Preserve `.secrets/backup_key` in a
separate secure location. OAuth accounts are deliberately excluded; reconnect after
moving to a new host. Qdrant is a rebuildable index, excluded from backup; re-running
analysis recreates each domain's index. The database includes all findings and citations.

Restore replaces application data and retains the previous evidence directory under
`.runtime/db-before-restore-*`. It uses the destination database credentials. Take a
new backup first. Verify source downloads, roles, evidence decryption and report
exports after restore. Automate `scripts/backup.sh` using your existing host scheduler;
no scheduler is installed automatically.

Verify a backup without replacing the live database:

```sh
python3 tests/verify_backup.py backups/SELECTED-BACKUP.tar.gz.gpg
```

This restores a temporary database, checks record counts, decrypts archived evidence
and verifies hashes, then removes the temporary database and files.

## Health and diagnostics

```sh
docker compose ps
docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt .runtime/khett-local-ca.crt
curl --cacert .runtime/khett-local-ca.crt https://localhost:8443/api/health/
docker compose logs --tail 100 backend worker analyzer codex frontend
```

For local diagnostics only, curl `-k` can inspect the self-signed local deployment.
Obtain Caddy's root CA from its data volume if adding trust to a workstation.
Never paste secrets, document bodies, device codes or Codex auth files into logs.

Queued jobs survive restarts. Running jobs older than 20 minutes are marked failed
and can be retried. Duplicate active jobs per organization/domain are rejected.
Limits: 20 MB per upload, 50 documents / 60 MB per domain analysis, 250 PDF pages,
one million extracted characters per document. Scanned PDFs require prior OCR.
Reports export current records; they are advisory and not an attestation of compliance.

## Updating and source offer

Inspect release notes, update the submodule and backend image pin together, rebuild
and run the tests on a restored staging copy. Keep a rollback image and database
backup. Regenerate `scripts/package-source.sh` for the exact deployed overlay.
The source archive excludes credentials, runtime data, caches and enterprise code.

The local Docker host had an unrelated active builder with broken DNS. Setting
`BUILDX_BUILDER=default` selects the standard builder for this command only. If a
registry transfer stalls on IPv6, correct host connectivity or preload a digest-verified
image; do not disable application authentication or expose internal services.

KHETT uses the configurable `KHETT_SUBNET` (default `10.248.42.0/24`) because this
host's automatic Docker address pool was exhausted. Choose a different nonoverlapping
subnet if that range is already used by your network or VPN.
