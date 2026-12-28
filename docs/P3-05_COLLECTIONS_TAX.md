> **HISTORICAL DESIGN — superseded 2026-12-29:** This document describes the former Frappe/ERPNext/MariaDB and/or Odoo-era implementation. It is retained for audit history and behavior-reference only. Do not execute its runtime, schema, database, posting, integration or deployment instructions. Current authority is [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3: Vercel serverless + FastAPI + Neon PostgreSQL 18, with native Lumivara Finance/Tax still subject to implementation and acceptance.

# P3-05 — Collections and tax operations

## Collections
Record customer follow-up against an external Odoo invoice reference, due date, next follow-up, contact outcome and supporting TTF/evidence. This is an operational work queue only; it does not create, age, reconcile or modify ERPNext AR/AP/GL entries. Invoice/payment balances remain owned by Odoo.

## Tax artifact queue
Store a versioned valid-JSON source payload, compute SHA-256 from the exact trimmed payload text, and track review/approval/manual export/rejection evidence. Approval is only allowed after Ready for Review; Exported is only allowed after approval and requires a manual Coretax upload reference and date. Odoo ledger references store source document IDs/status/hash only, never balances or journal amounts.

## Hard boundaries
- No Coretax API or portal automation is assumed.
- No tax return is submitted automatically.
- No tax calculation or accounting journal is created here.
- The approved Indonesian tax template/schema must be supplied and versioned before generating real export files.
- Company is a required Link to the ERPNext Company master on the Odoo ledger reference, collection follow-up and tax artifact records. Standard Frappe Company User Permissions must filter list/read access and reject cross-company writes; see `test_company_scope.py`.
- ERPNext v16 Branch is a separate master with a branch name only and no Company link. Do not treat it as company isolation or add an unverified branch mapping. Branch-level access remains deferred until Lumivara defines an authoritative company-to-branch relationship and its permission policy.

## Acceptance
Clean-site install/migrate, payload-hash and period tests, role tests, immutable audit history and manual handoff UAT are required before rollout.


### Company assignment and migration safety

The Company field is required on Odoo Ledger Reference, Collection Followup and Tax Artifact Queue. Existing records must be explicitly mapped to their correct ERPNext Company before the upgrade can proceed. The post-migrate guard checks for unassigned records and fails closed with the affected DocType and sample record names; it never guesses a default company. Company assignment must be reviewed by the data owner before retrying migration. ERPNext Branch remains outside this scope until a canonical company-to-branch mapping is approved.
