# Wave 2 vertical acceptance scenarios — Option A

These are automated POC acceptance cases for isolated test databases. They are not production authorization, tax opinions, or user-acceptance gates. Each case must be implemented as executable service/integration tests before its vertical is marked PASS.

## Supplier Alkes vertical

| ID | Scenario | Expected invariant |
|---|---|---|
| SA-01 | Create supplier, product, warehouse roles and purchase order | All records are scoped to Supplier Alkes division; duplicate supplier code/SKU is rejected within that division. |
| SA-02 | Receive a PO partially across multiple receipts | Cumulative accepted + staged quantity cannot exceed ordered quantity; each receipt is linked to its PO line and has a stable idempotency key. |
| SA-03 | Receive lot-managed consumables | Lot code, supplier provenance, manufacture/expiry dates and received quantity are required according to product tracking policy. |
| SA-04 | Receive serialised equipment | Serial number is unique per product/division and remains traceable from receipt to customer/site and equipment lifecycle. |
| SA-05 | Stage physical receipt into quarantine | Physical receipt does not make stock commercially available and does not create a GL/AP posting by itself. |
| SA-06 | QC pending / failed / rejected | Pending or failed lot cannot be picked; rejection routes to return/rework/disposal disposition with actor, timestamp and evidence. |
| SA-07 | QC pass and release | Release requires a recorded QC disposition and a native/authoritative stock transfer to a released warehouse; status alone is insufficient. |
| SA-08 | FEFO selection | Select earliest eligible expiry first; exclude expired, quarantined, blocked, recalled, zero-available and below customer minimum remaining shelf-life lots. |
| SA-09 | Concurrent allocation attempts | Lock/atomic reservation prevents total allocation exceeding available quantity; loser receives a clear retry/conflict result. |
| SA-10 | Duplicate receipt/stock-event retry | Replaying the same source idempotency key does not create a second receipt, stock movement, valuation event or accounting handoff. |
| SA-11 | Recall by lot | Recall resolves all on-hand, in-transit and delivered customer references; recalled stock is blocked from normal allocation and a recall audit trail is retained. |
| SA-12 | Return from customer | Returned goods enter returns/quarantine disposition; they are not automatically saleable until QC and explicit release. |
| SA-13 | Supplier return | Return references original receipt/lot and quantities; no silent negative stock or duplicate supplier payable event. |
| SA-14 | Cross-division link attempt | Alkes transaction cannot reference CADAS cost center, customer-finance record or division-owned master without an explicit shared-master contract. |

## CADAS finance vertical

| ID | Scenario | Expected invariant |
|---|---|---|
| CF-01 | Create student/guardian finance references and service package | Finance records are CADAS-scoped; no LMS, lesson-content or academic-progress entity is required. |
| CF-02 | Effective-dated fee schedule | Invoice uses the schedule effective on the billing date; later fee changes do not rewrite issued invoices. |
| CF-03 | Generate recurring monthly invoice | Deterministic billing key prevents duplicate invoices on rerun; invoice lines preserve package/period/source references. |
| CF-04 | Partial payment | Receipt remains distinct from invoice; allocations reduce open receivable without changing original invoice value. |
| CF-05 | Payment received before invoice / unapplied cash | Unallocated balance is visible and can later be allocated; it is not silently discarded or treated as revenue twice. |
| CF-06 | Over-allocation attempt | Sum of allocations cannot exceed confirmed receipt amount or invoice outstanding balance; concurrent allocations are serialized/atomic. |
| CF-07 | Refund/reversal | Reversal is a new auditable event linked to the original receipt/allocation; history is not deleted or rewritten. |
| CF-08 | Scholarship percentage/fixed award | Percentage cannot exceed 100%; effective dates, eligibility period, quota and evidence are enforced before invoice discounting. |
| CF-09 | Scholarship quota exhaustion | Award cannot be applied beyond remaining quota; concurrent award allocation cannot overspend the quota. |
| CF-10 | Tutor per-session/per-task payable | Worklog is unique/idempotent by source reference; payable derives from an effective contract and verified work quantity. |
| CF-11 | Tutor withholding classification | No tax amount is guessed; classification/rate is delegated to the approved Odoo/tax mapping after current rule verification. |
| CF-12 | Operating expense | Expense requires division and cost center; supporting evidence and status transitions are auditable. |
| CF-13 | Receivable aging and management reports | Reports reconcile to invoice, receipt, allocation and expense source records; mark internal managerial reports separately from statutory Odoo statements. |
| CF-14 | Cross-division link attempt | CADAS invoice/payment/tutor/expense cannot reference Supplier Alkes cost center or operational record. |

## Shared core / security / accounting boundary

| ID | Scenario | Expected invariant |
|---|---|---|
| SH-01 | One company with two divisions | Both divisions share one legal company identity and one official ledger boundary. |
| SH-02 | Owner visibility | Owner can inspect both divisions and consolidated management reports; privileged actions remain separately authorized. |
| SH-03 | Division admin isolation | CADAS admin cannot list/read/export CADAS-inaccessible Alkes records and vice versa, including API, reports, attachments and linked records. |
| SH-04 | Finance vs operations role | Finance users cannot perform warehouse/stock operations by default; operations users cannot access restricted finance records by default. |
| SH-05 | Background job isolation | Jobs carry trusted actor/division context; missing or ambiguous context fails closed. |
| SH-06 | Accounting outbox | Each source event has a stable idempotency key, immutable payload hash/version, retry state and reconciliation reference. |
| SH-07 | Exactly one official ledger | No POC event creates a second official GL/AR/AP. Odoo remains sole official ledger until explicit owner decision. |
| SH-08 | Replay/reconciliation | Duplicate delivery is rejected or acknowledged idempotently; source totals reconcile to Odoo read-back before an event is considered reconciled. |

## Test execution order

1. Schema/constraint tests and negative cross-division foreign-key tests.
2. Service-level state-machine tests with transaction rollback and idempotent retries.
3. MariaDB/Neon integration tests for concurrency, locks, pool behavior and suspend/reconnect.
4. Role-based API/report/export/attachment negative tests.
5. Accounting adapter tests against a disposable Odoo company with no production credentials.
6. Full vertical replay and source-to-ledger reconciliation.

A vertical is not PASS because its schema exists or a single happy path works. All applicable negative cases, retries, concurrency and audit invariants must pass on the exact tested commit.
