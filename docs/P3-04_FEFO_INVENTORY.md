> **HISTORICAL DESIGN — superseded 2026-12-29:** This document describes the former Frappe/ERPNext/MariaDB and/or Odoo-era implementation. It is retained for audit history and behavior-reference only. Do not execute its runtime, schema, database, posting, integration or deployment instructions. Current authority is [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3: Vercel serverless + FastAPI + Neon PostgreSQL 18, with native Lumivara Finance/Tax still subject to implementation and acceptance.

# P3-04 — FEFO inventory selection

## Scope
Provide a deterministic, read-only FEFO selector over candidate batches. It filters wrong-warehouse, disabled, quarantined, recalled, zero/negative-availability candidates; expired batches are excluded. Eligible batches are sorted by expiry date, then batch number. Non-expiring batches sort last.

## Quality release gate
A batch must have an explicit Lumivara Batch Quality Control record with status Released. Missing records default to Pending Review and are excluded. Only Stock Manager or System Manager may release, quarantine or recall; hold/recall reasons and release review notes are required.

## Critical stock boundary
The selector does not calculate inventory, reserve stock, allocate batches or write Stock Ledger Entries. It consumes the available quantity returned by ERPNext's batch-availability API, which applies native reservation logic. Do not derive availability by summing ad-hoc records or treating Batch as a stock balance.

### Pinned ERPNext API verification
The adapter is pinned to ERPNext **v16.63.0** and calls `erpnext.stock.doctype.batch.batch.get_batch_qty` with `item_code`, `warehouse`, `posting_date`, `posting_time="23:59:59"`, `for_stock_levels=True` and `ignore_reserved_stock=False`. The exact v16.63.0 source confirms:
- `get_batch_qty` enforces Batch `select` permission and calls `erpnext.require_user_permission("Warehouse", warehouse)`.
- It returns rows with `batch_no`, `warehouse` and `qty`.
- `get_auto_batch_nos` includes Stock Reservation Entry deductions when `ignore_reserved_stock=False` (batch-scoped via `reservation_based_on = "Serial and Batch"` `sb_entries`); it also filters non-positive quantities.
- `for_stock_levels=True` intentionally includes disabled/expired batch rows in the source query; Lumivara then excludes disabled and expired batches explicitly before returning candidates.
- **`posting_time` is mandatory in practice.** The pinned `get_combine_datetime` feeds `posting_time` straight into `datetime.combine` without defaulting a missing value, so `get_batch_qty(..., posting_date=...)` without `posting_time` raises `TypeError`. `"23:59:59"` makes `as_of_date` an end-of-day availability snapshot that still includes every movement posted during that date. The un-mocked WS-04 regression below caught this real pinned-API defect that the earlier mocked-only adapter tests could not see.

The adapter now invokes the same ERPNext Warehouse user-permission guard before querying, in addition to the Item document read check. CI adapter tests assert the arguments (including `posting_time`) and verify warehouse-scope denial. These tests mock the ERPNext API boundary; the un-mocked WS-04 regression below covers the real call path on clean-site CI, and a live-site reservation/permission regression remains required before operational activation.

## Acceptance still required
Exact-head clean-site CI and real-site regression tests remain required for serial/batch behavior, warehouse permissions, reservation races, quality-control authority, immutable override audit and concurrent allocation. The current function is read-only and does not reserve stock; it is not a substitute for a transactional allocation/posting workflow.


## Native outbound transaction QC guard

The optional native transaction guard is wired to ERPNext Delivery Note, Sales Invoice and Stock Entry `before_submit` hooks. When enabled, every batch in an Outward Serial and Batch Bundle (or legacy direct batch field) must have a latest Lumivara Batch Quality Control record with status `Released`. Missing QC records fail closed. Inward bundles are not blocked, so receiving can proceed before inspection.

**Activation is intentionally opt-in** using `lumivara_enforce_batch_quality_on_outbound = true` in site configuration. Do not enable it until the inventory owner has inventoried existing batch stock, explicitly assigned Released / Quarantined / Recalled dispositions, and approved the backfill. This avoids unexpectedly blocking legacy inventory. Clean-site tests verify the hook logic; real-site transaction-path validation and the controlled legacy backfill remain required before enabling the flag.

## WS-04 concurrent batch allocation regression (2026-12-19)

`lumivara/tests/test_concurrent_batch_allocation.py` now runs on clean-site CI against the pinned ERPNext v16.63.0 stack with real documents and no mocks, in six independent stages:

- One batch item and one QC-released batch with 10 units received via a real Material Receipt Stock Entry, plus real Sales Orders and Delivery Notes.
- Stage 1a: the native `get_batch_qty` reports 10 physical units. Stage 1b: the FEFO selector returns exactly that Released batch with 10 available units.
- Stage 2: a batch-scoped Stock Reservation Entry (`reservation_based_on = "Serial and Batch"` with `sb_entries` on the batch) reserves 6 units for the first order and native availability drops to 4.
- Stage 3: the second order's attempt to reserve 6 units from the same batch is rejected by the native per-batch validation, and exactly the remaining 4 units can be reserved, after which the FEFO selector returns nothing.
- Stage 4: with the batch fully reserved for the first order, a Delivery Note of 2 units on that batch from a second, unreserved order is rejected with the native `is reserved for` validation — the same shape as the pinned ERPNext regression for this guard.

**Pinned-API defect found and fixed by this regression:** the adapter's earlier `get_batch_qty(..., posting_date=...)` call without `posting_time` raised `TypeError` on the real (un-mocked) path — the pinned `get_combine_datetime` passes `posting_time` straight into `datetime.combine`. Ten clean-site CI iterations bisected this from the fixture body (green) through the stage bodies (red) to the exact call; the adapter now passes `posting_time="23:59:59"` and the mocked adapter tests assert the new argument shape.

This executes the reserved-quantity boundary that previously existed only as mocked adapter tests: concurrent orders are serialized by ERPNext's guarded submissions (FOR UPDATE row locks inside the reservation validation), so the test reproduces the over-allocation attempt the second concurrent order would hit and asserts it is impossible.

Remaining acceptance gates are unchanged: a real-site concurrent regression on production-like data and permission review are still required before operational activation, and the selector itself remains read-only.
