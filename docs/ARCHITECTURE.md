# Architecture and implementation plan

KHETT extends pinned CISO Assistant Community v4.1.3 without modifying its checkout.
The backend image adds a Django app and settings overlay. The frontend build copies
upstream SvelteKit and applies tracked branding, navigation and workspace overlays.

## Implementation milestones
1. Inspect and pin upstream; preserve licenses and exclude enterprise code.
2. Add organization-scoped Django controls, encrypted evidence, findings, actions,
   analysis queue, audit events and twelve report types.
3. Add the KHETT SvelteKit interface with EN/AR/FR and light/dark modes.
4. Integrate isolated document processing, tenant-filtered Qdrant retrieval and Codex.
5. Deploy PostgreSQL, backend, frontend, two workers, analyzer, Codex, Qdrant and TLS proxy.
6. Test permissions, workflows, exports and browser behavior; record acceptance evidence.

## Request flow
Browser → Caddy → SvelteKit → Django (upstream Knox authentication).
The SvelteKit KHETT proxy forwards the signed-in user's token, checks write origins,
and never exposes the token to JavaScript. Django verifies organization membership
for every resource, download, review, export and Codex connection operation.

Each KHETT organization owns an upstream Folder. Membership changes create/update
an upstream RoleAssignment scoped to that folder. Roles: admin, analyst, auditor,
viewer. Platform superusers intentionally have cross-organization administrative
access. Core GRC remains available through the upstream routes and folder scopes.

Analysis: durable PostgreSQL job → worker → FastAPI analyzer → Qdrant retrieval →
Codex connector → ephemeral Codex execution → citation validation → draft findings.
Jobs never mark controls implemented or accept findings. Human reviewers record a
rationale. Reports include current review status and evidence references.

The retrieval index uses deterministic lexical hashing (384 dimensions), not semantic
embeddings. Qdrant queries always filter
organization and domain. Multilingual UI is supported; cross-language semantic search
is not claimed. Text PDFs, DOCX, XLSX, CSV, Markdown and UTF-8 text are supported.
Scanned PDFs require OCR before upload; extraction failures are visible.

## Codex integration
A dedicated container installs Codex CLI 0.163.0. Each organization has a private
credential directory and managed app-server process. The backend exposes only
status, device login and logout to organization admins. The bridge uses stdio JSON-RPC;
no raw app-server port, shell, Docker socket or host credentials are exposed.

Jobs use codex exec with read-only sandbox, disabled shell/unified-exec/multi-agent/
code-mode/web search, a fresh ephemeral session and a strict output schema. The
review instruction and skill are versioned under services/codex/agent/. Account
logout cancels active work and pending device login. Model selection can be set via
KHETT_CODEX_MODEL; otherwise the signed-in Codex default applies.

Codex runs in Docker but inference uses OpenAI. Connecting an account does not
make inference local/offline. A user must complete device login in OpenAI's browser
flow, with a supported account and device login enabled. Quotas and access restrictions
remain external dependencies. No alternative model silently replaces Codex.

## Persistence and confidentiality
PostgreSQL and Qdrant use named volumes. Uploaded files and extracted source text
are encrypted using Fernet with a deployment key. The Qdrant index and finding
quotes contain plaintext excerpts: encrypt production disks/volumes and restrict
host administrator access. Codex manages OAuth credentials in a private volume;
protect that volume with host disk encryption. Secrets are generated locally,
excluded from Git, mounted as files and never printed. Only the TLS proxy publishes
a host port (loopback by default).

## Report scope
The eight domain reports select the corresponding controls, evidence, findings and
linked actions. Vendor reports also include third-party entities and their latest
assessment; asset/continuity reports include asset inventory and recovery objectives.
These upstream records must be saved directly in the organization's folder to be
included. Consolidated reports combine the registers. Executive reports aggregate
eight-domain status, accepted high-priority findings and the first ten open actions.
Remediation reports contain action owners, dates, status and closure notes. Evidence
reports preserve document IDs and SHA-256 hashes. User-authored content retains its
original language; report titles and structural labels support EN/AR/FR.
