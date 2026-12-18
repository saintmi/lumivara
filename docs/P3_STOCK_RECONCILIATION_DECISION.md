# P3 Decision: Stock Reconciliation and the Outbound Quality Guard

Status: Accepted for P3 (Admin Trial)
Date: 2026-12-18

## Context

The native outbound quality guard (`lumivara.inventory_control.outbound_quality_guard`)
is wired, via `doc_events`, to `Delivery Note`, `Sales Invoice` (with `update_stock`)
and `Stock Entry` `before_submit`. It is opt-in per site
(`lumivara_enforce_batch_quality_on_outbound`) and blocks outbound rows whose batch
has no latest `Lumivara Batch Quality Control` status of `Released`.

ERPNext `Stock Reconciliation` is not covered by that guard. A reconciliation can
reduce counted quantity for a batch (an outward-style adjustment) without touching
any guarded document.

## Decision

P3 ships **without** machine enforcement of the quality guard on Stock Reconciliation.
No `doc_events` hook is added for Stock Reconciliation in this release, and no site
configuration key is introduced to enable one later without a new release.

## Rationale

1. Stock Reconciliation is a privileged, infrequent correction tool, normally run by
   Stock Managers during count events, not an everyday outbound channel. ERPNext
   already gates it behind document permissions.
2. Reconciliation rows legitimately include inward adjustments (counted gains, new
   batches entering stock). A naive outward guard would also have to be structured
   so it never blocks receiving-side corrections, which needs its own reviewed
   design and test cycle rather than a last-minute hook.
3. The authoritative recall and quarantine enforcement surface in P3 is the outbound
   document set plus the native `Batch.disabled` flag. Recalled batches are disabled
   natively, which blocks new transactions from selecting them in normal flows.

## Residual risk

An outward Stock Reconciliation entered manually for a disabled or quarantined batch
is not machine-blocked in P3. This is a deliberate, recorded residual risk, not an
oversight.

## Trial mitigations

- Restrict Stock Reconciliation submit rights to Stock Manager (or narrower) for the
  trial period; it is an ERPNext role assignment, not a Lumivara change.
- After any reconciliation that touches a batch with an active
  `Lumivara Recall Case` or non-Released QC status, review the
  `Lumivara Batch Traceability` and `Lumivara Recall Impact` reports to confirm no
  recalled quantity moved silently.

## Review trigger

Revisit this decision for P4: either add a reviewed, direction-aware reconciliation
guard with its own test coverage, or formally accept the risk in writing again when
the trial conclusions are drawn.
