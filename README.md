# Lumivara — Modular Serverless Operations Platform

**Authoritative roadmap:** [ROADMAP.md](ROADMAP.md)  
**Current product status:** NOT PRODUCTION-READY  
**Runtime target:** Vercel serverless + existing Neon PostgreSQL 18 + GitHub main  
**Cost constraint:** free services only; no paid runtime dependency without explicit owner decision.

## Binding architecture

Lumivara is a standalone modular application for Supplier Alkes distribution operations and CADAS tutoring administration. It uses the existing Neon PostgreSQL 18 operational project and its single main branch. The current implementation baseline is a Python/FastAPI API and static HTML/JavaScript frontend published through Vercel.

- Hosting: Vercel serverless only; no VPS, persistent worker, or separately hosted application server.
- Database: existing Neon PostgreSQL 18 project, exactly one main branch.
- Source and migrations: GitHub main only.
- Finance and accounting: native Lumivara double-entry ledger, to be built and independently accepted.
- Tax: native deterministic, versioned tax rules and document preparation; Coretax submission is manual by default.
- Odoo, ERPNext/Frappe and MariaDB: legacy/reference only, not runtime dependencies.
- CADAS academic content and assessment remain in saintmi/cadas-cara-cerdas. Lumivara cadas is tutoring operations only.
- FRTS remains independent.

## Current database baseline

Project: lumivara-standalone (silent-tree-90780174)  
Database: lumivara  
PostgreSQL: 18  
Authoritative branch: main (br-sparkling-cell-bipuumhs)

Never create or use another GitHub or Neon branch. Do not create another Neon project to bypass quotas. No production migration, destructive DDL, opening-balance import, live accounting posting or restore without explicit owner authorization.

## Acceptance status

The repository contains migrations 0001–0013 and CI tests for PostgreSQL 18, division RLS, role boundaries, procurement/GRN evidence, inventory/QC/recall/FEFO, CADAS tutoring operations, workflow APIs and idempotency. The last recorded CI runs on the pre-roadmap-update main SHA are documented in ROADMAP.md.

CI success and Vercel READY do not prove live authentication, end-to-end production workflows, native accounting, tax correctness, private-file storage, independent backup/restore or free-tier capacity. Those remain explicit roadmap gates.

## Product modules

1. Shared identity, division isolation, authorization and audit.
2. Shared master data and secure document references.
3. Supplier Alkes procurement and receiving.
4. Inventory, QC, quarantine, FEFO, batch/serial traceability and recall.
5. Sales, dispatch, returns and equipment lifecycle.
6. Native finance: GL, AP, AR, cash/bank, reconciliation and financial statements.
7. Indonesian tax rules, registers, exports and manual Coretax handoff.
8. CADAS tutoring operations and optional minimal integration with CADAS-Cara-Cerdas.
9. Recovery, observability, capacity and production acceptance.

See ROADMAP.md for detailed phases, subphases, dependencies, status and exit criteria.