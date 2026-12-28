> **HISTORICAL PLAN — 2026-12-29:** This document describes the former Frappe/ERPNext implementation sequence. It is not the active phase plan. Use [ROADMAP.md](../ROADMAP.md), section “Active delivery plan v2 — strict-free serverless architecture”, for all current priorities and acceptance gates. Preserve this document as historical evidence until its dependencies and records are reconciled.

# Development Plan — Frappe App

The authoritative business roadmap is [ROADMAP.md](../ROADMAP.md) in this repository (`saintmi/lumivara`). The historical `saintmi/lumivara-erp` repository is supporting documentation only and is not an authoritative roadmap. This document sequences application code only.

## P3-00a — Bootstrap
- [x] Empty private repository confirmed and write access verified.
- [x] Create Frappe app package, metadata, modules and authenticated health endpoint.
- [x] CI clean install/migrate/app tests PASS on pinned Frappe v16.66.0 / ERPNext v16.63.0 in CI #29 and main CI #50028114317.
- [x] Lint, packaging, clean-site install, migration, app tests and installed-app boundary PASS in CI #29 / #50028114317.

## P3-01 — Shared master data
- [x] First slice implemented on feature branch: external identifier mapping to existing Company, Customer, Item, Supplier, UOM, or Warehouse records; source-scoped duplicate validation and composite DB uniqueness.
- [x] Exact PR-head CI #50025988920 PASS; P3-01 merged to main as dfbf3a0d88714ad2fd153e79a4dd10971582212f.
- [ ] Extend mapping coverage to any approved principal/branch records after the owner confirms the relevant master-data model.
- [ ] Server-side permission matrix by role/company/branch/warehouse.
- [ ] Change audit and merge-safe duplicate-resolution workflow.

## P3-02 — Procurement / GRN
- [x] Initial PO-linked non-posting GRN staging header/child DocTypes, supplier delivery-note attachment and server validation implemented in [PR #3](https://github.com/saintmi/lumivara/pull/3).
- [x] Batch/lot, expiry, serial, inspection-status and discrepancy capture; tests include PO ownership, serial count/uniqueness across rows and non-posting submit hook.
- [x] Exact-head static and clean-site CI #50031016785 PASS; P3-02 initial staging slice merged to main as `23bae2be31bf662078a226ed30cb43198bed54fc`.
- [ ] Quarantine/hold/release workflow and independent release authority remain separate from GRN capture.
- [ ] Outstanding-PO quantity reconciliation, operational discrepancy disposition and explicit inventory reconciliation remain follow-up gates; no stock or GL posting in this slice.

## P3-03 — Sales Order / SP
- [x] Customer qualification evidence register with attachment, issue/expiry dates, review status, reviewer and rejection notes in [PR #4](https://github.com/saintmi/lumivara/pull/4).
- [x] Sales document intake for PO/SO/Surat Pesanan/quotation source files, JSON extraction payload and review-first status; submit hook does not create sales documents.
- [ ] Exact-head clean-site CI, permission and attachment privacy tests.
- [ ] Expiry warnings and qualification rules only after owner policy; no automatic order blocking yet.
- [ ] Source document ingestion and reviewed extraction; never auto-submit unreviewed OCR.
- [ ] Price/discount approval and credit checks only after owner policy is defined.

## P3-04 — FEFO and inventory controls
- [x] ERPNext v16 batch-availability integration in [PR #5](https://github.com/saintmi/lumivara/pull/5): uses native get_batch_qty reservation handling, Batch expiry/disabled metadata, and explicit Released status from Lumivara Batch Quality Control; missing quality review is excluded.
- [ ] Exact-head clean-site CI pass.
- [ ] Integrate with ERPNext v16 authoritative stock/reservation query; no hand-built stock balance.
- [ ] Role-controlled override with reason and immutable audit.
- [ ] Negative stock, reservation-race, expiry/recall and warehouse permission regression tests.

## P3-05 — Collections and tax operations
- [x] Odoo ledger reference DocType for account.move/account.payment source IDs, status and snapshot hash only in [PR #6](https://github.com/saintmi/lumivara/pull/6); no balances or duplicate AR/AP/GL.
- [x] Collection follow-up queue with external invoice reference, next action and TTF evidence attachment.
- [x] Tax artifact queue with valid JSON, schema version, computed SHA-256, controlled review/approval/export states and manual Coretax reference.
- [ ] Exact-head clean-site CI, role/transition tests, approved Coretax template mapping and manual handoff UAT.

## P3-06 — Equipment lifecycle
- [x] Equipment registry linked to existing ERPNext Serial No and service visit DocType merged to main as `5a216f538c482187c1226af8c9f12d3a2475f6e1` after exact-head CI #50030836044 passed.
- [x] Customer/site, commissioning, warranty, PM/calibration dates, service outcomes, serial uniqueness and role permissions implemented and tested.
- [ ] Certificate privacy/access verification and administrator UAT remain rollout gates.
- [ ] Parts consumption and service billing remain out of scope pending separate stock/finance controls.

## P4 — Financial integration
- [ ] Implement durable outbox and idempotent event consumer only after P4 posting-boundary proof passes.
- [ ] Exactly-once business effect under retries/replay; immutable payload hash and correction lineage.
- [ ] End-to-end reconciliation and exception queue.

## Acceptance

Every feature requires install/migrate tests, permission boundaries, invalid-state rejection, audit trail and realistic synthetic data. Business acceptance remains deferred to application-ready administrator UAT; no preliminary admin walkthrough is a release gate.
