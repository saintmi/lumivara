# Wave 3 — Option A integration POC

**Branch:** `wave3/option-a-integration-poc-2026-12-23`  
**Base:** Wave 2 checkpoint branch at the Marathons 4–6 boundary  
**Purpose:** parallel integration proof without modifying Wave 2 or production.

## Isolation rules

- Wave 3 uses its own Git branch and Neon disposable branch.
- No Wave 3 migration is applied to Wave 2 or production.
- Wave 2 schema changes remain in `poc/option-a-wave2`; Wave 3 consumes those contracts.
- Odoo remains the official accounting/general-ledger and tax-reporting system.
- No Odoo production posting, Coretax API, production ledger write, or production data use.
- Balaka remains a runtime candidate only; this POC does not select or replace the ERP core.

## Wave 3A — Balaka runtime proof

The audited upstream snapshot is `artivisi/balaka@2b7815864956331415f0891fc56f1006ca8e0b24`.
The source declares Java 25, Spring Boot 4.1.2, PostgreSQL JDBC, Flyway, and Hibernate validation. Its Dockerfile uses Maven 3.9 with Eclipse Temurin 25.

The workflow `.github/workflows/balaka-runtime-poc.yml` checks out that exact upstream commit read-only, builds with the repository Maven wrapper, starts it against a fresh PostgreSQL 18 service, and probes `/actuator/health/liveness`. A successful run proves build/startup/migration compatibility only; it does not prove division isolation, business fit, or production readiness.

## Wave 3B — Odoo adapter contract

Every accounting event must carry:
- stable `event_id`, `idempotency_key`, `payload_version`, and `payload_hash`;
- `company_id`, `division_id`, `source_type`, `source_id`, and `event_type`;
- business date, currency, amount and source-document reference where applicable;
- immutable source payload and a correlation/reference identifier.

Adapter rules:
1. Validate payload version and hash before mapping.
2. Resolve Odoo company and journal from controlled configuration, never from untrusted payload account codes.
3. Map approved finance events to balanced Odoo journal entries; debit/credit account mapping remains configuration-controlled and is not guessed in this POC.
4. Use the outbox idempotency key as the external idempotency/reference key.
5. Read back the Odoo document and persist its immutable receiver reference before acknowledging the outbox event.
6. Classify transient transport failures for bounded retry/backoff; classify validation/mapping failures as terminal until corrected.
7. Reconciliation compares source totals, Odoo document totals, currency, company, division dimensions, and external references.
8. Inventory/QC events are operational evidence by default; do not create GL entries unless an approved accounting mapping exists.

## Event mapping baseline

| Source event | Odoo treatment | Posting rule |
|---|---|---|
| `INVOICE_ISSUED` | Customer invoice draft/document | No automatic posting until mapping and business controls are approved |
| `STOCK_RECEIPT_POSTED` | Receipt/cost evidence | No guessed inventory/COGS accounts |
| `QC_DISPOSITION` | Operational audit/evidence | No GL posting by default |
| `PAYMENT_RECEIVED` / allocation | Receipt and AR settlement | Requires bank/cash account and invoice reconciliation mapping |
| `EXPENSE_APPROVED` | Vendor bill/expense draft | Requires cost-center, tax and account mapping |

## Wave 3C/3D operational simulation

Next slices should exercise Alkes receipt → QC → released stock → reservation → pick → delivery → return/recall and CADAS invoice → payment → reversal/refund → scholarship → tutor payable → expense. Keep them disposable and division-scoped. Independent multi-session tests remain mandatory for inventory, quota and outbox claims.

## Explicit non-claims

- No HTTP/API adapter has been completed by this document.
- No Odoo sandbox credentials or sandbox posting have been exercised.
- No production accounting mapping or Indonesian tax compliance is asserted.
- No Balaka runtime result is claimed until the dedicated workflow succeeds on its exact SHA.
