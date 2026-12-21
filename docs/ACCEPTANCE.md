# KHETT deployment acceptance — 2026-10-22

## Production and development seed setup — 2026-10-26

Production is configured for `https://khett.42abudhabi.ae`; a separate development
deployment is available at `https://localhost:9443`. Both were restored from the
same encrypted snapshot, `backups/khett-seed-20261026.tar.gz.gpg`, captured from the
existing local setup. The snapshot contains **442 tables / 7,899 rows**, all sequence
states, uploaded documents and the offline Qdrant index. Its SHA-256 is
`71c7ecb96ac7c4431fb348469ab540b5b41b4f3ca1d91cd0896243e56a73e80d`.
The original installation remains at `https://localhost:8443`.

- Both imports matched every table's content fingerprint and sequence state, and
  all 260 archived files matched their SHA-256 checksums. All **72 evidence files**
  decrypted successfully and matched the database hashes; stored extracted text
  also decrypted successfully.
- The environments use separate Compose projects, volumes, private files, networks,
  service tokens and database passwords. Users, password hashes, MFA, organization
  permissions, evidence keys, GRC records and audit history are retained. Codex
  account credentials are excluded; each environment requires a separate sign-in.
- Seed import refuses occupied storage/databases or a previous successful import.
  Startup requires a verified seed. Same-schema startup skips upstream bootstrap
  and post-migration seed/backfill hooks; production's database was verified again
  after startup and remained identical to the snapshot. Real schema upgrades still
  apply migrations. The community pin and licensing remain unchanged.
- **12 seed/startup tests**, **24 Django security/workflow tests** and **18 analyzer/
  Codex tests** passed, including live Qdrant organization isolation. Browser security
  checks passed organization restrictions, viewer permissions, cross-origin rejection,
  TOTP enrollment and MFA sign-in using a disposable account.
- Chromium passed **133 layout checks, 10 accessibility scans and 8 workflow groups**
  on the seeded development instance. One initial GRC response wait timed out while
  the integration database was being built; a direct check and the subsequent full
  run passed. The response wait now runs together with navigation and permits 60
  seconds. Firefox/WebKit were not rerun for this deployment change.
- Local, development and production Compose files validate; the production Caddy
  configuration validates. Django's production check retains the previously documented
  **999 warnings**, including API-schema warnings, proxy-managed HTTPS redirect and
  HSTS preload. This is not a clean independent security audit.
- Development was reinitialized from the original snapshot after validation to remove
  test-generated records. The production copy is staged locally and stopped after
  its startup/data verification; no public production endpoint was launched.

**External dependencies / remaining acceptance:** the production hostname resolves
here to `10.64.1.113`, a different host from this development machine. Destination
server access and the TLS arrangement are still required. Private-only deployment
needs an organization-trusted certificate or DNS-based certificate validation;
public HTTP certificate validation cannot reach an RFC1918 address. Remote server
installation, public/internal endpoint acceptance, SMTP, monitoring, external backups
and live Codex inference remain untested. These results do not claim production is
live. The separate account holder sign-in and existing operating limits below remain.

Reproduction and transfer commands are in [DEPLOYMENT.md](DEPLOYMENT.md#production).
Private seed verification manifests are under `.runtime/environments/*/seed.json`;
test logs are under `.runtime/seed-validation/`, with browser results in `.runtime/ui/`
and `.runtime/security-browser-result.json`. Secrets, data and these artifacts are
excluded from Git, images and public source downloads. Protect and transfer
`.secrets/backup_key` separately from the encrypted seed. A seed is a point-in-time
copy; the environments operate independently after initialization.

## Status
Local Docker deployment is running at https://localhost:8443. The implemented local workflows have passed the tests below. Live Codex inference
is still pending account authentication; this is not a claim of full production acceptance. The account holder must finish OpenAI device authentication.

## Delivered implementation
- Stable CISO Assistant Community v4.1.3, commit
  `af1eee4f2a7fb2e3cc8b44532eda6cd1194ed550`; AGPL attribution/source offer retained.
- Custom KHETT SvelteKit workspace, original copper logo, eight governance domains,
  24 original starter assessment prompts, English/Arabic/French, RTL and two themes.
- Organizations linked to upstream folder permissions; four workspace roles; secure
  local administrator bootstrap; upstream profile, MFA and framework interfaces.
- Encrypted evidence uploads/downloads, document parsing, durable job queue, scoped
  Qdrant retrieval, draft findings with verifiable citations, human review, actions
  and append-only application audit events.
- Twelve report selections in PDF, DOCX, XLSX and CSV. Vendor/asset records connect
  to the organization's upstream registers; executive, evidence and remediation
  views select records appropriate to their purpose.
- Codex CLI 0.163.0 in its own container. Organization administrators receive a
  clickable official device-login URL and readable code, with polling, cancellation
  and logout. Private per-organization credential storage; no host credentials used.
- Scoped runtime AGENTS.md and evidence-review skill, tool-disabled ephemeral jobs,
  strict response schema and independent source-quote validation.
- Nine Compose services, persistence, local TLS, production override, secure secret
  bootstrap, encrypted backups and restoration documentation.

## Verification evidence
- Django integration suite: **20 passed** using PostgreSQL, including all
  12 × 4 report exports, Arabic/French exports, access controls, cross-organization
  reads/writes, encrypted evidence, reviewer attribution, formula injection defense,
  upstream asset isolation, upstream vendor/asset export scope and executive summaries.
- Analyzer/Codex suite: **18 passed**, including real Qdrant tenant filtering,
  extraction, invalid citations, service authentication, safe account fields,
  device login/cancel behavior and signed-out rejection.
- Real Codex app-server handshake: device login returned an official verification
  URL and code; cancellation/logout succeeded. No account sign-in was completed.
- Retained framework, risk, compliance, control and MFA screens passed a browser smoke test.
- Additional live browser security verification passed: a disposable viewer had access
  to only its organization, could not administer Codex or queue analysis, and could not
  submit cross-origin writes. The disposable account enrolled TOTP through the UI.
  A fresh password-only login had no authenticated token; the correct TOTP completed
  sign-in. The test identity and authenticator were removed afterward. The initial
  administrator's MFA settings were not changed.
- Final production frontend compilation passed. The workspace browser workflow passed:
  administrator login, organization selection, evidence upload returning 201, source
  display, finding review, action creation, PDF download, twelve report cards, EN/AR/FR,
  dark/light modes, Arabic RTL, mobile navigation without horizontal overflow, real
  device-login URL/code display and cancellation, and a signed-out job failing with
  an explicit authentication requirement. No browser JavaScript errors were observed.
  The discovered trailing-slash write bug was fixed and regression-tested.
- Light, dark, Arabic and mobile screenshots and an Arabic executive PDF were visually reviewed. Local HTTPS
  returned 200 using Caddy's exported root CA; backend health returned status ok.
- All nine services are running. PostgreSQL, backend, frontend, analyzer and Codex
  report healthy. Only the TLS proxy has a host port published, on localhost:8443.
- Source archive checks confirmed the runtime skill and upstream license are present,
  and generated secrets, runtime data and the commercial enterprise directory are absent.
  A scan found no generated secret values in tracked candidate files or verification logs.
- Encrypted backup restored into an isolated temporary database: 2 organizations,
  48 controls, 8 evidence records and 8 findings recovered. All 8 archived evidence
  files decrypted and matched SHA-256 hashes. Live data was not replaced.
- Local and production Compose configurations validate. Caddy configuration validates.
- Upstream stored library contains 359 entries, including ISO 27001 and NIST CSF.
- Django production check completed with 999 warnings: 794 drf-spectacular W001,
  203 W002 API-schema generation warnings, W008 (TLS redirect handled by Caddy)
  and W021 (HSTS preload deliberately not enabled without an owned production domain).
  These are not a clean security-audit result. Upstream API documentation needs a
  separate compatibility review; runtime authorization/export tests are independent.

## External dependencies and limits
1. **Live AI acceptance is pending the account holder's Codex login.** OpenAI account
   eligibility, device-login policy, connectivity and quotas apply. Inference runs
   on OpenAI infrastructure; selected excerpts leave the deployment. No offline
   model or fabricated completion replaces unavailable Codex inference.
2. **Production is not deployed.** Supply domain/DNS, trusted certificates, SMTP if
   invitations/recovery are required, monitoring, an external backup destination,
   encrypted host volumes and an organization-approved retention policy. Enroll
   administrators in MFA; bootstrap does not enroll a factor on their behalf.
3. The starter prompts are not complete licensed ISO controls or a certification
   checklist. Import authorized framework libraries and configure organization-specific
   controls, scopes and audit criteria. Enterprise-only upstream code is excluded.
4. Retrieval uses hashed lexical vectors, not multilingual semantic embeddings. A
   small representative excerpt fallback helps when lexical search has no matches.
   Only selected passages are assessed. Scanned PDFs require external OCR first.
5. Evidence files and extracted text are encrypted; database finding quotations,
   Qdrant excerpts and Codex-managed OAuth files need protected/encrypted host storage.
   Audit events are append-only through the application, not a tamper-proof external
   ledger against a database administrator.
6. Report headers support EN/AR/FR; user-authored records keep their original language.
   Upstream vendor/asset records must be in the organization's direct folder to enter
   KHETT exports. This initial overlay does not claim every upstream enterprise feature.
7. Reports reflect current records, not signed or immutable audit attestations. Review
   decisions and control implementation remain human responsibilities.

## Reproduce
See README.md and DEPLOYMENT.md. Local verification logs and screenshots are in
`.runtime/` and deliberately excluded from Git and the downloadable source archive.
Administrator: `abdeljalil@42abudhabi.ae`; initial password is only in the private
`.secrets/admin_password` file. No credential values are included in this report.

## Audit documentation import — 2026-10-22

- Imported **61 source files** into **KHETT Workspace** through authenticated,
  organization-scoped evidence uploads: all 59 files in
  `Reconciled_Drafts_2026-10-21`, the final ADEK 42 IT Third-Party Management audit
  report, and the completed management action plan workbook.
- Retained both editable and PDF versions, source filenames, draft labels and
  package-relative paths in evidence titles. `Package_Contents.json` is stored as
  `Package_Contents.json.txt` because JSON is not an accepted upload extension;
  its bytes are unchanged. Original local files were not modified.
- Primary domain assignments: IT Governance 20, Identity and Access Management 8,
  Infrastructure and Security 16, Business Continuity 2, Vendor Management 5,
  Asset Management 4, Change Management 6. No source was assigned primarily to
  Data Protection; cross-domain documents remain in their selected primary domain.
- All 61 files passed the deployed parser preflight. All 61 authenticated downloads
  matched source SHA-256 hashes. Upload audit events and evidence report inclusion
  were verified. Browser checks passed for the complete library and all eight
  domain filters, without JavaScript errors. The import account's request for the
  demo organization's evidence was rejected.
- A temporary analyst account was restricted to KHETT Workspace. Its access,
  memberships, tokens and credentials were removed after verification; its disabled
  identity remains for upload and audit attribution. The existing administrator's
  password and authentication settings were not changed.
- This was an evidence import, with no AI inference or vector indexing. Documents
  retain upload status. Findings and corrective actions were not generated from the
  workbooks, and control implementation/review states were not changed. Existing
  AI acceptance limitations above still apply; this does not extend deployment
  acceptance. Import receipts and verification summaries are private local metadata
  under `.runtime/audit-import/`, excluded from Git and source downloads.


## Responsive UI verification — 2026-10-22

Deployed the refreshed KHETT sign-in, workspace and GRC navigation at
`https://localhost:8443`. The frontend and backend images were rebuilt and the
Compose services verified healthy/running.

- Improved type scale, spacing, icon consistency, light/dark contrast and focus
  visibility. Theme preferences now carry between the workspace and GRC pages.
- Added phone/tablet navigation drawers with inert backgrounds, keyboard traps,
  Escape/outside-click dismissal, focus restoration and independent scrolling.
- Workspace tables become labeled phone records; upstream tables retain readable
  columns in keyboard-accessible horizontal scroll regions. Search/filter controls
  wrap independently. Dialogs fit short screens and show submission errors inside
  the dialog. Arabic layouts mirror navigation and logical spacing.
- Fixed a model-aware upstream IAM permission lookup that collided with KHETT's
  Evidence model. The 21-test Django suite passed, including a new regression
  proving that native control lists load and foreign-organization records and
  related evidence remain inaccessible. No permission records or grants were removed.
- Corrected the proxy's protocol advertisement: HTTP/1.1 and HTTP/2 match the
  published TCP ports. This resolved default Firefox local HTTPS timeouts caused
  by HTTP/3 being advertised without UDP forwarding.

All final browser runs passed:

| Browser engine | Layout checks | Axe scans | Workflow groups |
| --- | ---: | ---: | ---: |
| Chromium | 133 | 10 | 8 |
| Firefox | 76 | 10 | 7 |
| Webkit | 77 | 10 | 8 |

The Chromium matrix covers all eight workspace views at 320, 360, 390, 480, 768,
844, 1024, 1280, 1440 and 1920 pixels, including short landscape orientation.
Firefox and WebKit cover phone, tablet and desktop sizes. Additional checks cover
Arabic/French, long values, the framework/risk/compliance/control/profile routes,
actual GRC data responses, search, uploads and retries, source/PDF downloads,
corrective-action creation/editing, theme persistence, drawer/dialog focus and
mobile touch navigation. The final runs reported no JavaScript errors or targeted
WCAG 2 A/AA / 2.1 AA Axe violations. Browser navigation checks wait for hydration
and table data before interacting or navigating onward.

The separate security browser suite passed organization isolation, viewer role
restrictions, cross-origin write rejection, real TOTP enrollment and MFA sign-in.
Tests used disposable demo accounts; their credentials, authenticator, uploads and
actions were cleaned up. Existing administrator credentials, real organization
evidence and Codex connections were not changed. Audit events retain their history.

Evidence: `.runtime/ui/*-results.json`, `.runtime/ui/*.png`,
`.runtime/ui-browser-*-final.log`, `.runtime/ui-backend-tests.log` and
`.runtime/ui-security-final.log`. See `UI-UX.md` for reproduction commands.
Physical iOS/Android devices and a manual screen-reader audit were not tested;
these results are browser-engine/emulated-viewport checks, not a claim of perfect
behavior on every device or complete WCAG certification. Existing live-AI and
production infrastructure limitations elsewhere in this report remain applicable.

## 42 Abu Dhabi native GRC preparation — 2026-10-22

The user authorized organizing the supplied audit and reconciled drafts for tracking
and clarified that the organization is 42 Abu Dhabi. The existing real organization
and its folder were renamed without changing their identifiers, memberships or
source evidence. The earlier evidence-only import above is now supplemented by the
native GRC records below. Original source files remain unchanged.

| Native record | Prepared count and meaning |
| --- | --- |
| Audit findings binder | 1, linked to the final report and source workbooks |
| Findings | 8 confirmed final-report findings; remediation/closure unverified |
| Action controls and tasks | 34 controls plus 34 pending tasks, linked to findings |
| Evidence requests | 34 missing-evidence records; no execution evidence fabricated |
| Decisions | 13 pending tasks; undated where the source supplies only a gate |
| Controlled documents | 26 draft containers, one logical record per PDF/DOCX pair |
| Supporting documents | 4 containers: guide/reconciliation, registers, combined pack, proposal |
| Policies | 8 policy controls linked to the relevant draft documents |
| Risk register | 1 planned assessment, 6 unassessed source risks, proposed draft criteria |
| Supplier/dependency entries | 5, with source classifications and validation caveats |
| Asset/workload/service entries | 18, preserving historical groups and service ownership |
| Source/reference evidence | 4: final report, response workbook, draft registers, tracking snapshot |
| Tracking collection | 1 hub containing navigation, follow-up steps and the workbook download |

The hub is `/generic-collections/d6af1a97-f6fc-4f6a-bb63-3b70023fd5d9`.
The audit binder is `/findings-assessments/3afcccb0-324e-4c26-bc0a-50be5b636827`.
Use label `42AD-AUDIT-2026` for the imported records. The encrypted KHETT library
holds 61 originals plus the generated tracking workbook. A local XLSX/CSV placement
register is also available in `/home/abn/audit-documents/42AD-GRC-Tracking-2026-10-22/`.
It records all 61 original paths, hashes, logical groupings and GRC destinations.
The workbook is a static preparation snapshot, not automatic synchronization.

Original report deadlines and severities take precedence over the differently
ordered management workbook. Document IDs, versions, draft flags, source role
names and reconciliation notes are retained. No original was deleted or declared
unnecessary. Duplicate formats and the combined pack are excluded from the count
of distinct controlled documents. Blank templates and proposals are not completed
operating records. Five roadmap initiatives remain proposals in their source.

All drafts await approval. No finding was closed, risk rated, funding approved,
current asset support state asserted, or individual assignee inferred. Named role
holders remain pending user confirmation. Historical inventory, supplier contracts,
external dependencies, current progress and operating evidence require validation.
Original targets that have passed are not independently verified proof of current
non-completion. Native GRC is the working remediation register; KHETT's separate
AI/custom dashboards and reports do not automatically mirror these native records.
No AI inference or vector indexing was run for this preparation.

Compatibility fixes are tracked overlays: content-type-aware native evidence
permissions; organization-scoped label creation and folder selection; metadata-only
serializer creation logging; and preserving renamed real organizations on bootstrap.
The upstream pin and community licensing are unchanged. The draft risk matrix was
created by a guarded organization-scoped maintenance transaction because the native
write serializer does not expose the necessary fields; criteria were transcribed
from the supplied draft procedure, with no assessment or approval inferred.

Validation: 24 Django security/workflow tests passed. All 18 analyzer/Codex service
tests passed, including the live Qdrant tenant-isolation test. The separate browser
security suite passed organization/viewer restrictions, CSRF rejection, TOTP enrollment
and MFA sign-in. Authenticated API checks verified counts, source relationships,
original dates/severities, draft/pending states, absent assignees and unassessed risks.
All 61 original downloads matched their SHA-256 source hashes; the generated tracker
download was verified separately. Native browser results and label-form verification
are stored privately under `.runtime/grc-prepare/`, alongside import receipts.
Temporary preparation accounts are disabled and their memberships, role grants,
tokens and credential fixtures removed after each session; inactive identities remain
for audit attribution. The administrator's credentials and MFA were not changed.

The preparation workflow is informed by IIA Standard 15.2 on tracking actions and
confirming implementation, and ISO 10013 guidance on documented information tailored
to organizational needs. These are organizational references, not certification claims:
https://www.theiia.org/en/standards/2024-standards/global-internal-audit-standards/
and https://www.iso.org/standard/75736.html.
Existing production infrastructure, live AI and external dependency limitations
elsewhere in this report remain applicable. Approval, evidence validation, closure
and automatic synchronization were not exercised or claimed.
