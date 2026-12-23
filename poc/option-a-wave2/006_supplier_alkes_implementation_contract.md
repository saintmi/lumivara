# Supplier Alkes vertical — implementation contract

**Scope:** disposable Option A POC. This document turns SA-01–SA-14 into an implementation-ready contract. It is not a production approval.

## Required end-to-end state machine

`Purchase Order → Partial/Full GRN → Receiving/Quarantine → QC → Released Stock → Reservation/Pick → Delivery → Return/Recall`

| Aggregate | Required records and invariants |
|---|---|
| Purchase Order | PO header and lines, supplier/division scope, ordered quantity, unit price, currency, approved status, revision/version. A submitted PO is immutable except through an auditable amendment. |
| Goods Receipt | GRN header and lines reference PO lines. Received quantity is cumulative and cannot exceed ordered quantity unless an explicit over-receipt tolerance is configured. Each receipt source has a unique idempotency key. |
| Lot/serial identity | Lot-controlled items require supplier lot, expiry and traceable provenance. Serial-controlled equipment requires a unique serial per product/division. Product tracking mode must enforce which identifier is mandatory. |
| Warehouse movement | Receiving, quarantine, released, returns and service warehouses are first-class locations. Physical receipt initially lands in receiving/quarantine, never directly in saleable stock. |
| QC | QC case must reference a lot or serial, inspector, time, evidence, result and disposition. A PASS result alone does not release stock: release requires an atomic transfer to the released warehouse. |
| Reservation | Reservations lock the available balance atomically. Concurrent picks cannot reserve more than the eligible available quantity. Reservation expiry and release are explicit events. |
| FEFO | Choose earliest expiry first among released, unblocked, unexpired lots meeting customer minimum remaining shelf-life. Serial equipment follows serial lifecycle rules, not lot FEFO. |
| Delivery | Delivery references reservation, lot/serial and customer/site. Quantity and serial custody remain traceable after dispatch. |
| Recall | Recall blocks affected lots/serials immediately, identifies on-hand, reserved, in-transit and delivered references, and records customer notifications and disposition. |
| Returns | Customer returns enter returns/quarantine. They are not saleable until a new QC decision and explicit release. Supplier returns reference original GRN and lot. |

## Database and service requirements still missing from the current 001 schema

The current 29-table prototype is only a shared-domain skeleton. It does not yet include:
- purchase_order, purchase_order_line, goods_receipt, goods_receipt_line;
- warehouse_balance or append-only stock_ledger with source-event references;
- stock_reservation and reservation_line with row-level locking;
- warehouse_transfer and transfer_line to distinguish status from actual physical stock movement;
- delivery, delivery_line, customer/site and serial custody history;
- supplier_return/customer_return and disposition records;
- QC history per serial as well as per lot;
- immutable event payload hash/version and actor/evidence fields on every stock event.

Do not represent a stock transfer by changing a lot status. A released-warehouse identity and a committed stock movement are both required. Current `inventory_lot.available_qty` is a prototype projection, not a source-of-truth ledger.

## Executable test acceptance

The vertical remains OPEN until service/integration tests prove:
1. Partial GRNs across multiple receipts, cumulative over-receipt rejection and replay idempotency.
2. Quarantine prevents picking even if a caller sends a forged "released" flag.
3. QC release atomically creates the warehouse transfer and stock-ledger event; failed QC cannot release.
4. FEFO ordering and customer shelf-life exclusion, including expired/recalled/blocked/zero-stock cases.
5. Two concurrent reservations against the same stock cannot oversell.
6. Serial uniqueness and serial custody through delivery, installation, service, return and recall.
7. Recall blocks allocations and reconciles all customer/warehouse locations.
8. Division and role authorization is enforced server-side for every read/write/report/export path.

## Reuse and accounting boundary

Port existing Frappe/Lumivara rules and regression fixtures rather than copying framework-specific implementation code. Receiving, QC and stock events must not directly create a second GL/AP ledger. Financial handoff is via idempotent outbox events to Odoo, which remains the official accounting ledger.
