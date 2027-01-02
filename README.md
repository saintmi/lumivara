# Lumivara — Internal Operations Platform

**Authoritative roadmap:** [ROADMAP.md](ROADMAP.md) — the single source of truth  
**Current product status:** DEPLOYED — production readiness checks PASS; authenticated business acceptance and migration provenance reconciliation remain open  
**Runtime target:** Vercel serverless + existing Neon PostgreSQL 18 + GitHub `main`  
**Cost constraint:** zero recurring service/licence cost; no paid dependency without explicit owner decision.

## Binding product scope

Lumivara is one internal application for the owner's two distinct legal entities: **Supplier Alkes** and **CADAS**. It is not a public SaaS or a commercial ERP currently onboarding unrelated customers. Do not implement customer self-service onboarding, customer tenants, per-customer deployments, commercial licensing or productization unless the owner explicitly changes this decision.

One application and one shared operational database serve both entities. Their legal, accounting and tax records must remain strictly separate inside that application. Operational divisions are not legal entities. The legal-entity master and server-enforced division-to-entity mapping are implemented in the migration and API source; registered legal names, tax identifiers, COA mappings and opening balances remain Owner-configured and must never be inferred.

## Binding runtime and infrastructure

- Hosting: Vercel serverless; no VPS, persistent worker or separately hosted application server.
- Database: existing Neon PostgreSQL 18 project `silent-tree-90780174`, database `lumivara`, sole operational branch `main` (`br-sparkling-cell-bipuumhs`).
- Source, migrations and CI: GitHub `main` only. Never create branches or PRs.
- Current implementation baseline: Python/FastAPI API and static HTML/JavaScript frontend.
- Finance/accounting: Lumivara-native double-entry accounting and Finance AP/AR subledger are implemented in source, including migration 0026, authenticated API routes, payment/allocation and bank reconciliation flows. Automated PostgreSQL 18 CI acceptance is recorded separately from production activation; production migration and live financial posting remain controlled Owner-authorized operations.
- Tax: native deterministic, versioned Indonesian tax rules and document preparation; Coretax/DJP submission is manual by default.
- Odoo, ERPNext/Frappe and MariaDB: legacy/reference only, not runtime dependencies or active ledgers.
- CADAS academic content, assessment and learning engine remain in `saintmi/cadas-cara-cerdas`; Lumivara CADAS is tutoring operations/administration only.
- FRTS remains independent.

Never create another GitHub or Neon branch or a second Neon project. No production migration, destructive DDL, opening-balance import, live accounting posting, tax submission or restore without explicit owner authorization.

## Canonical delivery phases

| Wave | Phase | Scope |
|---|---|---|
| 0 | F0 | Baseline, source/CI/deployment/Neon reconciliation and documentation |
| 1 | F1–F3 | Identity, security, legal-entity master and authorization mapping |
| 2 | F4 | Procurement, receiving, inventory and warehouse |
| 3 | F5 | Sales, distribution and equipment |
| 4 | F6 | CADAS tutoring operations and operational billing |
| 5 | F7 | Native accounting and general ledger |
| 6 | F8 | Indonesian tax engine |
| 7 | F9–F10 | Knowledge/RAG, reporting and controlled AI |
| 8 | F12 | Production acceptance, backup and recovery |

F11 customer productization is **DEFERRED/INACTIVE** and is not part of the current internal scope. The roadmap records detailed dependencies, acceptance criteria and evidence.

## Current acceptance status

The repository contains 28 ordered SQL migrations and 27 SQL acceptance tests, including versioned tax-rule provenance and cross-entity tax-integrity checks. CI coverage for PostgreSQL 18, division RLS, role boundaries, procurement/GRN and distribution lifecycle, inventory/QC/recall/FEFO, CADAS tutoring operations, native accounting, Finance AP/AR, payments, allocations, bank reconciliation, two-entity journeys, workflow APIs and idempotency. The latest recorded Wave 4 App CI #1525 (run `53289154059`) and synthetic Backup/Restore #670 (run `53289153946`) passed on commit `e48b493ee5e5dd6561052d8aa31b8ed74a60cee9`. Wave 5/6 tax-rule entity-integrity additions are now on `main` and await exact-head CI verification. Authenticated production UAT, official Coretax workflow fixture validation, independent durable backup/restore and migration source-to-ledger provenance reconciliation remain incomplete, so full production acceptance is not closed.

CI success and Vercel READY do not prove live authentication, end-to-end production workflows, native accounting, tax correctness, independent backup/restore or free-tier capacity. Those remain explicit roadmap gates. See [ROADMAP.md](ROADMAP.md) for exact-SHA evidence and current blockers.

## Product modules

1. Shared identity, division isolation, authorization and audit.
2. Shared master data and secure document references.
3. Supplier Alkes procurement and receiving.
4. Inventory, QC, quarantine, FEFO, batch/serial traceability and recall.
5. Sales, dispatch, returns and equipment lifecycle.
6. Native finance: separate entity ledgers, GL, AP, AR, cash/bank, reconciliation and financial statements.
7. Indonesian tax rules, registers, exports and manual Coretax handoff.
8. CADAS tutoring operations and minimal integration with CADAS-Cara-Cerdas.
9. Recovery, observability, capacity and production acceptance.
