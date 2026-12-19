# P3-04 — FEFO inventory selection

## Scope
Provide a deterministic, read-only FEFO selector over candidate batches. It filters wrong-warehouse, disabled, quarantined, recalled, zero/negative-availability candidates; expired batches are excluded. Eligible batches are sorted by expiry date, then batch number. Non-expiring batches sort last.

## Quality release gate
A batch must have an explicit Lumivara Batch Quality Control record with status Released. Missing records default to Pending Review and are excluded. Only Stock Manager or System Manager may release, quarantine or recall; hold/recall reasons and release review notes are required.

## Critical stock boundary
The selector does not calculate inventory, reserve stock, allocate batches or write Stock Ledger Entries. It consumes the available quantity returned by ERPNext's batch-availability API, which applies native reservation logic. Do not derive availability by summing ad-hoc records or treating Batch as a stock balance.

### Pinned ERPNext API verification
The adapter is pinned to ERPNext **v16.63.0** and calls `erpnext.stock.doctype.batch.batch.get_batch_qty` with `item_code`, `warehouse`, `posting_date`, `for_stock_levels=True` and `ignore_reserved_stock=False`. The exact v16.63.0 source confirms:
- `get_batch_qty` enforces Batch `select` permission and calls `erpnext.require_user_permission("Warehouse", warehouse)`.
- It returns rows with `batch_no`, `warehouse` and `qty`.
- `get_auto_batch_nos` includes Stock Reservation Entry deductions when `ignore_reserved_stock=False`; it also filters non-positive quantities.
- `for_stock_levels=True` intentionally includes disabled/expired batch rows in the source query; Lumivara then excludes disabled and expired batches explicitly before returning candidates.

The adapter now invokes the same ERPNext Warehouse user-permission guard before querying, in addition to the Item document read check. CI adapter tests assert the arguments and verify warehouse-scope denial. These tests mock the ERPNext API boundary; a live-site reservation/permission regression remains required before operational activation.

## Acceptance still required
Exact-head clean-site CI and real-site regression tests remain required for serial/batch behavior, warehouse permissions, reservation races, quality-control authority, immutable override audit and concurrent allocation. The current function is read-only and does not reserve stock; it is not a substitute for a transactional allocation/posting workflow.


## Native outbound transaction QC guard

The optional native transaction guard is wired to ERPNext Delivery Note, Sales Invoice and Stock Entry `before_submit` hooks. When enabled, every batch in an Outward Serial and Batch Bundle (or legacy direct batch field) must have a latest Lumivara Batch Quality Control record with status `Released`. Missing QC records fail closed. Inward bundles are not blocked, so receiving can proceed before inspection.

**Activation is intentionally opt-in** using `lumivara_enforce_batch_quality_on_outbound = true` in site configuration. Do not enable it until the inventory owner has inventoried existing batch stock, explicitly assigned Released / Quarantined / Recalled dispositions, and approved the backfill. This avoids unexpectedly blocking legacy inventory. Clean-site tests verify the hook logic; real-site transaction-path validation and the controlled legacy backfill remain required before enabling the flag.

## WS-04 concurrent batch allocation regression (2026-12-18)

`lumivara/tests/test_concurrent_batch_allocation.py` now runs on clean-site CI against the pinned ERPNext v16.63.0 stack with real documents and no mocks:

- One batch item and one QC-released batch with 10 units received via a real Material Receipt Stock Entry, plus real Sales Orders and Delivery Notes.
- A batch-scoped Stock Reservation Entry (`reservation_based_on = "Serial and Batch"` with `sb_entries` on the batch) reserves 6 units for the first order. The second order's attempt to reserve 6 units from the same batch is rejected by the native per-batch validation, and exactly the remaining 4 units can be reserved.
- The FEFO selector sees exactly the native reserved availability: the reserved batch reports 4 available units through `get_batch_qty(..., ignore_reserved_stock=False)`, and batches without an explicit Released QC record stay excluded (failed closed).
- Delivery against a second, unreserved order is allowed while it stays inside the unreserved remainder, and is rejected with the native `is reserved for` validation the moment it would take stock reserved for the first order.

This executes the reserved-quantity boundary that previously existed only as mocked adapter tests: concurrent orders are serialized by ERPNext's guarded submissions (FOR UPDATE row locks inside the reservation validation), so the test reproduces the over-allocation attempt the second concurrent order would hit and asserts it is impossible. The `for_stock_levels`/`ignore_reserved_stock=False` call shape remains the verified P1 API boundary.

Remaining acceptance gates are unchanged: a real-site concurrent regression on production-like data and permission review are still required before operational activation, and the selector itself remains read-only.
