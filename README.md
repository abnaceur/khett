# KHETT

KHETT helps a governance reviewer answer a practical question. Which passage in the evidence supports this assessment, and who approved it?

<p align="center">
  <img src="docs/portfolio/khett.webp" width="552" alt="A green checklist beside a shield with a raised white tick.">
</p>

[Run locally](#local-deployment) · [Architecture](docs/ARCHITECTURE.md) · [Acceptance checks](docs/ACCEPTANCE.md) · [License and upstream](#licensing)

## Follow one decision

1. Select a workspace and add a document. The demo workspace also provides sample evidence.
2. Open an assessment and compare the suggested answer with the cited source passages.
3. Record a human decision and its rationale. Assign any corrective work and follow it into the report.

The AI drafts an assessment. The reviewer owns the decision. Another reviewer can follow the same evidence trail when revisiting the result.

## How the workspace is built

KHETT extends [CISO Assistant Community](docs/UPSTREAM.md) with organization-scoped evidence search, a Codex connector and twelve governance reports. The Django backend and SvelteKit interface share the existing GRC workflows. Qdrant supports retrieval. The [deployment notes](docs/DEPLOYMENT.md) describe the service boundaries and configuration.

## Local deployment

Requirements: Docker Engine with Compose v2.24.4+ (or v5), Git, Python 3, and at
least 16 GB RAM and 30 GB free disk for the initial build. Initial image/dependency downloads need internet.

```sh
git submodule update --init --depth 1
./scripts/start.sh
```

Open **https://localhost:8443**. Caddy issues a local certificate; trust its local CA
for normal browser use. The port binds only to localhost. The local administrator is
**abdeljalil@42abudhabi.ae**. Its generated password is stored in the private file
`.secrets/admin_password`; retrieve it locally and change it through Profile & MFA.
The bootstrap never prints, embeds or overwrites an existing account password.

The initial organizations are **KHETT Workspace** and **Al Noor Group · Demo**.
The demo contains clearly identified sample evidence across eight domains. The
empty workspace is for your own records. Set `KHETT_SEED_DEMO=` to omit demo seeding
on a new deployment. Existing demo records are never deleted by changing that flag.

## Production and development with the current data

Production uses **https://khett.42abudhabi.ae**; the separate development copy uses
**https://localhost:9443**. Both are initialized from the same encrypted full-data
seed, preserving existing accounts, GRC records, documents and audit history.
Their databases and storage are isolated after initialization.

```sh
python3 scripts/environment.py export backups/khett-seed-YYYYMMDD.tar.gz.gpg
python3 scripts/environment.py init development
python3 scripts/environment.py init production
python3 scripts/environment.py seed development backups/khett-seed-YYYYMMDD.tar.gz.gpg --key-file .secrets/backup_key
python3 scripts/environment.py seed production backups/khett-seed-YYYYMMDD.tar.gz.gpg --key-file .secrets/backup_key
BUILDX_BUILDER=default python3 scripts/environment.py up development --build
# On the configured production host, after DNS/TLS setup:
BUILDX_BUILDER=default python3 scripts/environment.py up production --build
```

Requires Python 3.12+, GnuPG and Docker Compose. Import refuses existing data;
the seed is private and never committed or embedded in an image. Existing passwords
and MFA remain valid. Reconnect Codex separately. Follow the
[deployment instructions](docs/DEPLOYMENT.md#production) for moving to another host,
certificate setup, verification and backups.

## Connect Codex

1. Sign in to KHETT and choose the organization.
2. Open **Organization settings → Codex connection → Sign in to Codex**.
3. Open the displayed OpenAI link and enter the one-time code. Complete authentication
   in OpenAI's browser page. KHETT never asks for your ChatGPT password.
4. When the panel says Connected, open Evidence library, choose a domain, upload
   evidence and select **Run Codex analysis**. Results appear as draft audit findings.
5. Review source quotes and record your rationale. Create corrective actions and
   export the required reports as PDF, DOCX, XLSX or CSV.

**Sign out of Codex** cancels pending login/active assessment and removes the managed
connection. Each organization has its own account cache. A supported Codex account,
network access and device-code login enabled in ChatGPT settings are required.
Codex inference runs on OpenAI infrastructure; selected passages leave this deployment.
Account quotas apply. Without authentication, analysis visibly fails rather than
silently using another provider. All other GRC features remain available.

## Development and verification

All modifications are tracked outside `upstream/`; do not edit the submodule.

```sh
BUILDX_BUILDER=default docker compose build
# Django integration and export tests in an isolated test database
docker compose exec backend python manage.py test khett --noinput
# Analyzer and connector tests
docker run --rm -v "$PWD/tests:/tests:ro" -v "$PWD/services:/services:ro" \
  khett-analyzer python -m pytest -q /tests/test_analyzer.py /tests/test_codex.py -p no:cacheprovider
# Browser checks (uses generated admin secret locally; never logs it)
npm ci --prefix tests
(cd tests && npx playwright test)
# From the repository root: disposable-account MFA, role and browser origin checks
node tests/security-browser.mjs
# Responsive UI and accessibility checks using a disposable demo account
node tests/responsive-browser.mjs
```

Browser tests request and cancel a real Codex device code; they do not complete the
account holder's sign-in. Use a fresh test deployment before running the browser
suite: it uploads clearly labeled test evidence, reviews a sample finding and creates
an action in the demo organization. The live inference test is skipped by default.
After connecting Codex for Al Noor Group · Demo, run:

```sh
cd tests
KHETT_LIVE_CODEX=1 npx playwright test live_codex.spec.ts
```

This explicitly uses the connected account's inference quota and verifies source
quotes against downloaded evidence. Do not run the signed-out workspace test at the
same time as a live inference test.

See [deployment](docs/DEPLOYMENT.md), [architecture](docs/ARCHITECTURE.md),
[requirements](docs/REQUIREMENTS.md), [upstream provenance](docs/UPSTREAM.md) and
[acceptance results](docs/ACCEPTANCE.md).

See [responsive UI behavior and cross-browser checks](docs/UI-UX.md) for the
screen-size matrix, accessibility coverage and Firefox/WebKit commands. These
checks work after an administrator password change and do not alter Codex login.

## Licensing

Community code and KHETT changes are AGPLv3. Upstream's commercial `enterprise/`
directory is excluded from builds and source downloads. `scripts/package-source.sh`
creates the complete community source plus overlays, available through the interface's
**Source & licenses** link. Regenerate it whenever deployed code changes.
Framework identifiers are references; the KHETT starter prompts are original work.
Import only frameworks your organization has permission to use.
