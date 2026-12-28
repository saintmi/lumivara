> **HISTORICAL DESIGN — superseded 2026-12-29:** This document describes the former Frappe/ERPNext/MariaDB and/or Odoo-era implementation. It is retained for audit history and behavior-reference only. Do not execute its runtime, schema, database, posting, integration or deployment instructions. Current authority is [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3: Vercel serverless + FastAPI + Neon PostgreSQL 18, with native Lumivara Finance/Tax still subject to implementation and acceptance.

# P3 GRN receipt-conversion contract

Status: **Design contract for implementation and disposable-site proof; not an enabled posting workflow.**  
Authority: `ROADMAP.md` in this repository.  
Scope: physical receipt staging through native ERPNext stock receipt, QC disposition, FEFO eligibility and outbound traceability.

## 1. Non-negotiable invariants

1. A submitted GRN Staging record represents a physical receipt and a PO-quantity reservation only. It is not stock, accounting, or an Odoo event.
2. A converted staging record creates exactly one native ERPNext Purchase Receipt. A retry returns the same linked receipt; it must never create a second receipt.
3. A staging quantity is counted exactly once against its PO line:
   - before conversion: submitted, unconverted staging quantity reserves the PO balance;
   - after conversion: native PO `received_qty` is authoritative and the staging reservation is excluded;
   - cancelled/rejected staging releases its reservation only under an auditable, permitted transition.
4. The native Purchase Receipt posts into a configured quarantine warehouse, never directly into a saleable/FEFO warehouse.
5. A batch is not outbound-eligible until an authorized QC release has been recorded and stock has been transferred through a native ERPNext stock transaction to a configured released warehouse.
6. Quarantine, pending inspection, rejected, recalled, expired, blocked, or unresolved stock is never eligible for FEFO or outbound delivery.
7. All quantities, warehouse moves, Batch/Serial No links, stock ledger effects and audit references must be native ERPNext records. No direct Stock Ledger Entry writes.
8. Conversion must be transactional and concurrency-safe. Do not call `frappe.db.commit()` from document hooks or leave a partially created receipt after failure.
9. Warehouse names are configuration, scoped by company/site. No hardcoded production warehouse names or silent fallback.
10. This contract does not authorize production posting, global QC enforcement, or migration.

## 2. Required staging lifecycle

Use an explicit conversion state and link fields on GRN Staging (field names are proposed and must be reconciled with current schema before implementation):

| State | Meaning | PO balance treatment |
|---|---|---|
| Draft | Not submitted | No reservation |
| Submitted / Awaiting Conversion | Physical receipt recorded | Reserve staged quantity |
| Conversion In Progress | Locked conversion attempt | Reservation remains |
| Converted | One submitted Purchase Receipt linked | Exclude staging reservation; native received quantity counts |
| Conversion Failed | Attempt rolled back; reason recorded | Reservation remains; safe retry allowed |
| Cancelled | Staging cancelled under permission and policy | No reservation, subject to native receipt cancellation rules |

Required linkage/audit fields:
- conversion status;
- native Purchase Receipt link (unique);
- conversion timestamp and actor;
- deterministic conversion key/hash;
- failure code/message without secrets;
- configuration snapshot/revision used for company and quarantine warehouse.

A successful conversion must be atomic: either the native Purchase Receipt is submitted and the staging link/state is committed together, or neither is committed.

## 3. Conversion algorithm

1. Authorize the actor and validate submitted staging, submitted PO, company match, PO item membership, UOM, positive quantity, discrepancy approval and remaining quantity.
2. Acquire a database-level lock for the PO (and staging record) so concurrent receipts cannot over-consume the same PO line.
3. Re-read PO received quantities and all active staging reservations inside the locked transaction. Exclude this staging record from reservations only after its native receipt has been successfully committed.
4. Resolve company-scoped quarantine warehouse configuration. Fail closed if missing, disabled, wrong-company, or not a valid warehouse.
5. Resolve item tracking rules. Validate batch, expiry, serial count and uniqueness; use the exact pinned ERPNext v16 Batch/Serial and Serial and Batch Bundle APIs after source inspection and clean-site tests.
6. Build a native Purchase Receipt from the submitted PO using supported ERPNext v16 document APIs. Preserve PO item references, quantities, UOM, supplier, company, rates/taxes as appropriate, batch/serial metadata, and source GRN reference.
7. Set the quarantine warehouse on every received row. Validate no row can route to a released warehouse during receipt conversion.
8. Insert and submit the Purchase Receipt through native document lifecycle methods. Do not write SLE/GL tables directly.
9. Persist the unique Purchase Receipt link, conversion key, actor and timestamp in the same transaction. A retry after success must return the linked Purchase Receipt without posting again.
10. On any exception, roll back the entire conversion transaction and preserve a retryable failure record only through a safe transaction boundary; never leave a half-posted receipt.

## 4. QC and release path

- QC review must reference the native Batch and the originating Purchase Receipt/GRN trace.
- QC release requires an authorized role, review note, reviewer and timestamp; QC rejection/quarantine/recalled status requires a reason.
- Release is a native stock transfer from quarantine to the configured released warehouse. It must validate company, item, batch, available quantity, expiry and QC status immediately before submission.
- The transfer itself must be idempotently linked to the QC decision. A repeated release action must not transfer stock twice.
- QC status alone must not imply physical stock availability in the released warehouse.
- FEFO selection and outbound guard must both reject stock unless it is in the configured released warehouse and its current QC state is Released.
- Recall must block further outbound selection and trace affected submitted Delivery Notes. Disposal/return must use native stock transactions and retain source batch and reason.

## 5. Cancellation, amendments and discrepancies

- A converted staging document cannot be cancelled independently while its Purchase Receipt remains submitted.
- Cancellation must follow ERPNext native cancellation constraints and prove downstream stock is not consumed; otherwise require a compensating business transaction and explicit authorized workflow.
- Excess, shortage, damaged goods and document mismatch remain explicit discrepancy cases. Excess quantity cannot silently increase PO ordered quantity or bypass approval.
- A failed conversion may be retried only after revalidation against the current PO, warehouse configuration, batch/serial state and staging revision.
- Never delete source staging, receipt, QC, transfer, recall or disposal evidence.

## 6. Required automated proof on pinned clean MariaDB site

The P3 implementation is not complete until the following tests run against the CI-pinned Frappe/ERPNext versions on MariaDB, not only mocks:

1. PO → GRN staging → native Purchase Receipt submitted into quarantine.
2. Native Batch and Serial/Serial and Batch Bundle records are correctly linked and traceable.
3. Purchase Receipt creates expected native stock ledger effects; no duplicate receipt or direct SLE writes.
4. QC Pending/Quarantined/Rejected/Expired stock cannot be selected by FEFO or submitted on Delivery Note.
5. QC Released creates one native transfer to the configured released warehouse; only then is quantity FEFO-eligible.
6. Delivery Note consumes the expected batch/serial quantity and links back to PO, GRN, Purchase Receipt and QC decision.
7. Recall after a submitted Delivery Note blocks future outbound and identifies affected deliveries.
8. Return/disposal is recorded through native stock documents with complete batch traceability.
9. Retry after simulated failure creates exactly one receipt; retry after success is a no-op returning the same receipt.
10. Two concurrent GRN conversions against one PO cannot exceed ordered quantity.
11. Converted staging quantity is not double-counted alongside native PO received quantity.
12. Company and warehouse isolation, role permissions, cancellation rules and audit fields are verified.

Each test must assert document identities, docstatus, PO received quantity, Bin quantity, Batch/Serial links, Stock Ledger Entries, warehouse balances and audit links before and after the transaction.

## 7. Implementation gates

Before coding:
- inspect the exact ERPNext v16.63.0 and Frappe v16.66.0 source/API for Purchase Receipt, Batch, Serial No, Serial and Batch Bundle, Stock Entry and cancellation;
- confirm required DocType fields and company-scoped warehouse configuration;
- agree the QC inspection record shape and the transition owner;
- define lock ordering and retry behavior to avoid deadlocks.

Before merge:
- targeted unit tests and MariaDB integration tests pass;
- clean-site install and full Lumivara app tests pass;
- no production side effects or external Odoo/GL/tax posting;
- roadmap records exact PR head and CI evidence.

Until these gates pass, GRN remains non-posting staging and P3 remains OPEN.
