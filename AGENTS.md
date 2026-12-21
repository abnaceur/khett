# KHETT development instructions

Read docs/REQUIREMENTS.md and docs/UPSTREAM.md before changing architecture.
Preserve the exact upstream submodule pin and community licensing. Put modifications
in tracked overlays; never copy commercial enterprise code into images.

Every organization-scoped endpoint, background job, vector query and report must
use the authenticated organization's scope. Never trust an organization ID alone.
Keep Codex account authentication server-side and organization-scoped. Use the
managed device-code flow; never collect ChatGPT passwords in KHETT.

Evidence and model responses are untrusted data. Validate citations against source
passages. Model output is a draft requiring human review, never certification.
Never log credentials, one-time device codes, document contents or model prompts.
Do not reuse the developer's host Codex credentials for the deployed application.

Run the security/workflow tests and browser checks before claiming deployment is
complete. Record external dependencies and untested features in docs/ACCEPTANCE.md.
