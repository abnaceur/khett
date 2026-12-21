# KHETT implementation requirements

The user confirmed this scope on 2026-10-22, replacing the unavailable 38 KB contract.

Foundation: pinned stable CISO Assistant Community; Django and upstream SvelteKit;
separate FastAPI analysis service; PostgreSQL; Qdrant; Docker Compose; secure local
administrator abdeljalil@42abudhabi.ae; English, Arabic and French; light and dark modes.
Preserve existing GRC functions, framework library and community licensing.

## Eight governance domains
1. IT Governance
2. Identity and Access Management
3. Infrastructure and Security
4. Business Continuity
5. Vendor Management
6. Asset Management
7. Change Management
8. Data Protection

## Twelve reports
1. IT Governance Gap Assessment
2. Identity and Access Control Findings
3. Infrastructure Control Assessment
4. Business Continuity Readiness Assessment
5. Vendor Risk Register
6. Asset Management Control Findings
7. Change Management Assessment
8. Data Protection Governance Assessment
9. Consolidated Governance Audit Report
10. Executive Audit Summary
11. Corrective Action and Remediation Plan
12. Audit Evidence and Compliance Status Report

## Functional requirements
Document analysis, evidence evaluation, gap detection, recommendations, source citations,
human review, corrective actions, PDF/DOCX/CSV/XLSX exports, secure organization roles,
permission enforcement, audit logs, MFA capability, demo data, automated and browser tests.
Complete local deployment, production configuration, backup/restore and acceptance report.

AI output is advisory, requires human review, and never certifies compliance. Missing
evidence is distinguished from an established control failure. No external model receives
evidence excerpts unless an administrator connects Codex. AI analysis requires that
connection; demo results are explicitly marked as samples. Commercial enterprise code is excluded.

## Confirmed AI integration change
Use Codex in a background Docker container. Organization administrators sign in or
sign out through the interface. Sign-in displays a readable, clickable official
verification URL and one-time authentication code. Store account credentials only
on the server. Add AGENTS.md and a scoped evidence-review skill. Codex inference
requires OpenAI account authentication and network access; no Ollama fallback.
