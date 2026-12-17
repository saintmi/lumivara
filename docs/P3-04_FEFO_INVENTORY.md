# P3-04 — FEFO inventory selection

## Scope
Provide a deterministic, read-only FEFO selector over candidate batches. It filters wrong-warehouse, disabled, quarantined, recalled, zero/negative-availability candidates; expired batches are excluded. Eligible batches are sorted by expiry date, then batch number. Non-expiring batches sort last.

## Critical stock boundary
The selector does not calculate inventory, reserve stock, allocate batches or write Stock Ledger Entries. Its caller must supply available_qty from an authoritative ERPNext stock query, already net of reservations; do not use a boolean reservation flag to exclude partially available batches. Do not derive availability by summing ad-hoc records or treating Batch as a stock balance.

## Acceptance still required
Integrate only after verifying ERPNext v16 stock/warehouse/reservation semantics with real fixtures. Add tests for negative stock, serial/batch item behavior, warehouse permissions, recall/quality hold source, reservation races, and immutable override audit before exposing this as an operational allocation feature.
