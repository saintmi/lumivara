# P3-04 — FEFO inventory selection

## Scope
Provide a deterministic, read-only FEFO selector over candidate batches. It filters wrong-warehouse, disabled, quarantined, recalled, zero/negative-availability candidates; expired batches are excluded. Eligible batches are sorted by expiry date, then batch number. Non-expiring batches sort last.

## Quality release gate
A batch must have an explicit Lumivara Batch Quality Control record with status Released. Missing records default to Pending Review and are excluded. Only Stock Manager or System Manager may release, quarantine or recall; hold/recall reasons and release review notes are required.

## Critical stock boundary
The selector does not calculate inventory, reserve stock, allocate batches or write Stock Ledger Entries. It consumes the available quantity returned by ERPNext's batch-availability API, which applies native reservation logic. Do not derive availability by summing ad-hoc records or treating Batch as a stock balance.

## Acceptance still required
Exact-head clean-site CI and real-site regression tests remain required for serial/batch behavior, warehouse permissions, reservation races, quality-control authority, immutable override audit and concurrent allocation. The current function is read-only and does not reserve stock; it is not a substitute for a transactional allocation/posting workflow.
