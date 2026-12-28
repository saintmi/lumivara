> **HISTORICAL DESIGN — superseded 2026-12-29:** This document describes the former Frappe/ERPNext/MariaDB and/or Odoo-era implementation. It is retained for audit history and behavior-reference only. Do not execute its runtime, schema, database, posting, integration or deployment instructions. Current authority is [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3: Vercel serverless + FastAPI + Neon PostgreSQL 18, with native Lumivara Finance/Tax still subject to implementation and acceptance.

# P3-02 — Non-posting GRN staging

## Purpose

Capture the physical receiving facts against a submitted Purchase Order before any stock or accounting transaction is created.

## First vertical slice

- PO-linked staging header with supplier derived server-side from the submitted Purchase Order.
- Receiving lines must reference an item row belonging to that PO; item code and UOM are derived from the PO row.
- Capture supplier delivery-note attachment, physically received quantity, supplier batch/lot, expiry date, serial numbers, inspection status and discrepancy evidence.
- Require batch/expiry/serial capture when the linked Item master declares those controls.
- Reject expired lots from ordinary receipt staging and require a reason for recorded discrepancies.
- Inspection status begins at Pending Inspection; this slice has no release action or quality override.

## Hard non-posting boundary

Submitting Lumivara GRN Staging records only the receiving evidence. It does not create or submit ERPNext Purchase Receipt, Batch, Serial No, Stock Entry, Stock Ledger Entry, Purchase Invoice, GL Entry, or any Odoo document. It does not change on-hand, reserved, projected, or valued stock.

The implementation intentionally does not create native stock documents until the P4 ERPNext/Odoo posting boundary and the dedicated quarantine/stock-release controls are accepted.

## Known limits and next gates

- No automatic outstanding-PO quantity calculation yet; excess/shortage must be captured as a discrepancy and reviewed.
- No batch/serial master creation or stock allocation.
- No quality release, warehouse placement, landed-cost allocation, supplier invoice, or accounting integration.
- Role permissions are a conservative baseline and require full company/branch/warehouse permission tests before operational rollout.
- Acceptance requires clean-site install/migrate, controller tests, permission tests, and explicit assertions that no stock or GL effects are produced.

