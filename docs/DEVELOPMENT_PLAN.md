# Development Plan — Frappe App

The authoritative business roadmap is in [saintmi/lumivara-erp](https://github.com/saintmi/lumivara-erp/blob/main/ROADMAP.md). This document sequences application code only.

## P3-00a — Bootstrap
- [x] Empty private repository confirmed and write access verified.
- [x] Create Frappe app package, metadata, modules and authenticated health endpoint.
- [ ] CI clean install/migrate/app tests PASS on pinned Frappe/ERPNext tags.
- [ ] Lint and packaging checks PASS.

## P3-01 — Shared master data
- [ ] External identifiers and deduplication model for customer/supplier/principal/item/UOM/warehouse.
- [ ] Server-side permission matrix by role/company/branch/warehouse.
- [ ] Change audit and merge-safe duplicate-resolution workflow.

## P3-02 — Procurement / GRN
- [ ] PO-linked receipt extension and inspection checklist.
- [ ] Batch/lot, expiry, serial, supplier document and discrepancy capture.
- [ ] Quarantine/hold/release state machine with separate authority for release.
- [ ] Receipt/stock ledger and non-posting GL boundary tests.

## P3-03 — Sales Order / SP
- [ ] Customer qualification evidence and expiry warning/block policy (owner-provided rules only).
- [ ] Source document ingestion and reviewed extraction; never auto-submit unreviewed OCR.
- [ ] Price/discount approval and credit checks only after owner policy is defined.

## P3-04 — FEFO and inventory controls
- [ ] Eligible batch query with expiry/hold/recall/reservation/warehouse filtering.
- [ ] Deterministic expiry sorting and explanation for excluded stock.
- [ ] Role-controlled override with reason and immutable audit.
- [ ] Negative stock and expiry/recall regression tests.

## P3-05 — Collections and tax operations
- [ ] Read-only mirror/reference of Odoo receivable/payment IDs; no ERPNext AR/AP ledger.
- [ ] Collector follow-up and TTF evidence as operational records.
- [ ] Tax artifact queue with schema version/hash and evidence; manual Coretax handoff.

## P3-06 — Equipment lifecycle
- [ ] Equipment registry linked to ERPNext Serial No.
- [ ] Customer/site installation, commissioning, warranty, PM and calibration timeline.
- [ ] Service visits, parts, certificates and role tests.

## P4 — Financial integration
- [ ] Implement durable outbox and idempotent event consumer only after P4 posting-boundary proof passes.
- [ ] Exactly-once business effect under retries/replay; immutable payload hash and correction lineage.
- [ ] End-to-end reconciliation and exception queue.

## Acceptance

Every feature requires install/migrate tests, permission boundaries, invalid-state rejection, audit trail and realistic synthetic data. Business acceptance remains deferred to application-ready administrator UAT; no preliminary admin walkthrough is a release gate.
