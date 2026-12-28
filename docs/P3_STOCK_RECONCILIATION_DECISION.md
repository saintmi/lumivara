> **HISTORICAL DESIGN — superseded 2026-12-29:** This document describes the former Frappe/ERPNext/MariaDB and/or Odoo-era implementation. It is retained for audit history and behavior-reference only. Do not execute its runtime, schema, database, posting, integration or deployment instructions. Current authority is [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3: Vercel serverless + FastAPI + Neon PostgreSQL 18, with native Lumivara Finance/Tax still subject to implementation and acceptance.

# P3 Decision: Stock Reconciliation and the Outbound Quality Guard

Status: Revised for P3 (Admin Trial) — WS-06 ships an opt-in reconciliation guard
Date: 2026-12-19 (revises the 2026-12-18 decision)

## Context

The native outbound quality guard (`lumivara.inventory_control.outbound_quality_guard`)
is wired, via `doc_events`, to `Delivery Note`, `Sales Invoice` (with `update_stock`)
and `Stock Entry` `before_submit`. It is opt-in per site
(`lumivara_enforce_batch_quality_on_outbound`) and blocks outbound rows whose batch
has no latest `Lumivara Batch Quality Control` status of `Released`.

ERPNext `Stock Reconciliation` is not covered by that guard. A reconciliation can
reduce counted quantity for a batch (an outward-style adjustment) without touching
any guarded document, and it can also increase quantity for a held batch.

## Decision (revised)

The 2026-12-18 decision shipped without machine enforcement on Stock Reconciliation
and recorded the residual risk with a P4 review trigger. The WS-06 execution directive
invoked that trigger: P3 now ships an **opt-in**, direction-aware, fail-closed
reconciliation guard and wires it via `doc_events`:

- `lumivara.inventory_control.reconciliation_quality_guard.validate_reconciliation_batch_quality`
  is attached to `Stock Reconciliation` `before_submit`.
- It is disabled by default and enabled per site only after the inventory owner has
  audited and dispositioned legacy stock:
  `site_config.json -> lumivara_enforce_batch_quality_on_reconciliation = true`.
- When enabled, every batch the row touches must have a latest QC record of
  `Released`, checked across **all three batch-identity sources** of a reconciliation
  row: the counted bundle (`serial_and_batch_bundle`), the pre-count bundle
  (`current_serial_and_batch_bundle`) and the legacy direct field (`batch_no`).
  Missing QC records fail closed.

## Why both states are checked (direction-aware semantics)

A reconciliation can move quality-gated stock in both directions: it can **add**
quantity to a held or recalled batch, and it can **write held stock off** outside the
approved `Lumivara Batch Disposal` flow (which requires a submitted Material Issue as
evidence). Blocking only one direction would leave the other open. The guard is
therefore row-level strict: when the flag is on, a row touching any non-Released
batch is blocked, including no-op confirmation rows on held batches; such rows must
be left out of the reconciliation sheet, and held-stock cleanup goes through the
approved disposal flow.

## Residual risk

- While the flag is **off** (default), the original residual risk stands: an outward
  Stock Reconciliation entered manually for a disabled or quarantined batch is not
  machine-blocked. Activation requires the legacy-batch disposition and owner
  approval, exactly like the outbound guard.
- While the flag is **on**, serial-only rows (serials without batches) are not
  quality-gated: P3 quality control is batch-scoped and no serial-level QC record
  exists. The outbound guard already blocks outward serial bundles of held batches,
  but a reconciliation that changes only serial state is not covered.
- Recalled batches are additionally disabled natively (`Batch.disabled`), which keeps
  normal flows from selecting them regardless of this guard.

## Trial mitigations

- Restrict Stock Reconciliation submit rights to Stock Manager (or narrower) for the
  trial period; it is an ERPNext role assignment, not a Lumivara change.
- After any reconciliation that touches a batch with an active
  `Lumivara Recall Case` or non-Released QC status, review the
  `Lumivara Batch Traceability` and `Lumivara Recall Impact` reports to confirm no
  recalled quantity moved silently.

## Review trigger

Revisit at P4: confirm the flag was enabled only after the recorded legacy-batch
disposition, review whether serial-level QC coverage is needed, and re-accept the
remaining residual risk in writing when the trial conclusions are drawn.
