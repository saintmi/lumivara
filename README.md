# Lumivara Frappe App

Custom Frappe app for Lumivara distribution, batch/serial traceability and medical-equipment service workflows.

## Compatibility baseline

- Frappe Framework: `v16.66.0`
- ERPNext: `v16.63.0`
- Python: `3.14.x`
- Node.js: `24.x`

These are the verified P1 CI baseline pins in the control-plane repository, not production deployment approval.

## Install in a disposable bench

```bash
bench get-app https://github.com/saintmi/lumivara.git --branch main
bench --site <site-name> install-app lumivara
bench --site <site-name> migrate
bench --site <site-name> run-tests --app lumivara
```

## Architecture invariants

- ERPNext remains the operational system of record for distribution, physical stock, batch/serial, delivery and service events.
- Odoo remains the sole GL/AR/AP/accounting system of record.
- Lumivara owns ERPNext↔Odoo mapping, idempotency, retries, reconciliation, exceptions and audit evidence.
- No accounting posting integration is enabled in this bootstrap.
- Coretax workflows are file-based and workflow-specific; portal upload/submission is an authorized human action.
- Unknown customer qualification, credit, FEFO override and tax rules must not be invented or enabled by default.

## Current scope

The application now contains merged Lumivara-owned distribution/inventory implementation slices and equipment-lifecycle foundations. Their merged status is not operational acceptance: integrated workflow proofs, role/permission trials and owner acceptance remain governed by the authoritative roadmap. P4 accounting integration and P5 Indonesian tax workflows remain gated and must not be treated as enabled production posting or submission.

The app license is provisionally set to GPL-3.0-or-later for compatibility review against the ERPNext GPL-3.0 dependency. Final legal review and distribution policy remain open.

See the control-plane repository for the authoritative roadmap, evidence matrix, P4 posting boundary and P5 tax fit-gap:
https://github.com/saintmi/lumivara-erp
