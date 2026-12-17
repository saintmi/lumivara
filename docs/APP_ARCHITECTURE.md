# Lumivara App — Technical Architecture Baseline

## Boundaries

The app extends ERPNext v16 without forking ERPNext. Business logic belongs server-side. Client controls are usability aids only; every state transition, validation, permission and financial boundary must be enforced server-side.

| Module | Planned ownership | First vertical slice |
|---|---|---|
| Distribution | Customer/supplier/principal qualification metadata and master-data controls | External ID and duplicate-resolution contract |
| Procurement | PO-linked receiving, batch/expiry/serial data, discrepancies and quality-hold references | GRN extension using native Purchase Receipt |
| Sales Operations | Sales-order intake, qualification evidence, pricing and approval routing | Order source references and validation service |
| Inventory Control | FEFO recommendations, eligibility explanations, recall/hold references | Read-only eligible-batch selector before allocation mutation |
| Collections | Collector follow-up and TTF evidence references | Odoo invoice/payment reference mirror only; no AR ledger |
| Tax Operations | Tax export queue, versioned artifacts and Coretax portal evidence | Metadata-only queue, no credentials or portal automation |
| Equipment Service | Equipment registry linked to Serial No, site, warranty and service history | Serial-linked equipment registry |

## Mandatory invariants

1. ERPNext owns operational documents and physical stock quantity/batch/serial.
2. Odoo remains sole live GL/AR/AP and payment system.
3. Do not submit ERPNext Sales Invoice/Purchase Invoice as a parallel ledger until the P4 boundary is proven.
4. No custom API may trust client-supplied amount, tax, permissions or approval state.
5. Every mutable workflow must record actor, timestamp, source document, prior/new state and reason.
6. Every external event requires stable idempotency key, payload hash, schema version and replay lineage.
7. Tax queue may say prepared/exported only with evidence; never claim Coretax submitted/accepted without portal evidence.
8. Unresolved safety/legal rules block the affected activation; no guessed customer permits, credit thresholds, quarantine release or tax rates.

## App structure

- `lumivara/distribution/doctype/lumivara_external_identifier`: source-scoped external IDs mapped to existing ERPNext master records; server validation plus a SHA-256 identity key and unique DB index; System Manager-only until role policy is approved.
- `lumivara/api`: authenticated whitelisted API; permission checks inside each endpoint.
- `lumivara/config`: module navigation and metadata.
- `lumivara/*/doctype`: domain DocTypes, added one vertical slice at a time.
- `lumivara/integrations`: versioned ERPNext↔Odoo event contracts and adapters, disabled until P4 passes.
- `lumivara/tests`: unit, permission, integration and regression tests.

## Next implementation gate

1. Bootstrap clean-site install/migrate/app test CI.
2. Add static/lint and dependency/license checks.
3. First vertical slice: procurement GRN with batch/expiry/serial capture and role permissions, reusing native Purchase Receipt where safe.
4. Do not add a parallel Purchase Invoice/GL posting path.
5. Add P4 integration only after the no-duplicate-GL pattern is proven.
