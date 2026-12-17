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
- Accounts role access remains subject to company/branch permission review.

## Acceptance
Clean-site install/migrate, payload-hash and period tests, role tests, immutable audit history and manual handoff UAT are required before rollout.
