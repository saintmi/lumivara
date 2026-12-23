# Option A — Wave 3 parallel integration checkpoint

**Date:** 2026-12-23  
**Branch:** `wave3/option-a-integration-poc-2026-12-23`  
**Base:** Wave 2 Marathons 4–6 checkpoint  
**Scope:** isolated integration harness, Balaka runtime proof, Odoo event contract.

## Completed in this execution

### Wave 3 branch and Neon isolation

- Created the dedicated Git branch `wave3/option-a-integration-poc-2026-12-23`.
- Created disposable Neon branch `wave3-marathon-7-integration-poc-20261223` (`br-proud-water-biskwt4i`) and a clean recheck branch `wave3-marathon-7-acceptance-recheck-20261223` (`br-bold-wave-bi95lwuz`) in project `flat-water-93355684`.
- No default Neon branch or production database was changed.
- Neon rejected custom suspend-timeout configuration on this account; branch creation succeeded with account defaults.

### Wave 2 Marathon 7 tested in isolated integration branch

- Stock receipt posting, immutable stock ledger, payment allocation reversal, reversal-aware reallocation, and outbox retry/backoff are implemented as SQL POC services.
- Restricted-role acceptance passed on the fresh Neon recheck branch.
- Wave 3 integration CI run **#8**, ID `51371298516`, completed SUCCESS on the Wave 3 branch commit that included the SQL acceptance harness. This run is an integration regression proof, not a Balaka runtime proof.

### Wave 3B Odoo contract

- Added `poc/option-a-wave3/README.md` describing envelope fields, idempotency, read-back-before-acknowledgement, retry classification, reconciliation, and safe event-to-Odoo mapping boundaries.
- Added `odoo_event_v1.schema.json` as a versioned event-envelope contract.
- Account/journal mappings are intentionally not guessed; they require controlled Odoo configuration.
- No Odoo credentials, sandbox posting, or read-back reconciliation were available/executed in this slice.

### Wave 3A Balaka runtime

- Added `.github/workflows/balaka-runtime-poc.yml` to build audited upstream `artivisi/balaka@2b7815864956331415f0891fc56f1006ca8e0b24` with Java 25 and the repository Maven wrapper, then start it against clean PostgreSQL 18 and probe liveness.
- Balaka runtime workflow run **#6**, ID `51373109192`, completed SUCCESS on workflow commit `e2fc8b526e3fabbe9466e9bbff9eb20447b3b7d4`. It built the audited upstream snapshot with Java 25/Maven, ran one-shot bootstrap against clean PostgreSQL 18 (Flyway migrations and JPA validation), replaced the seeded admin with a unique ephemeral operator, then started the production profile and passed `/actuator/health/liveness`. The earlier failures exposed and fixed the default-admin and bootstrap-environment lifecycle; they are not hidden.
- The upstream repository is checked out read-only; no upstream file is modified.

## Current gates

- Balaka clean PostgreSQL startup, Flyway/JPA validation and production-profile liveness: PASS on run #6 exact workflow commit.
- Odoo adapter implementation, sandbox posting, read-back and reconciliation: pending credentials and runtime integration.
- Independent multi-connection race tests: pending for stock, payment, scholarship quota and outbox.
- Wave 2 Marathons 8–10 remain the critical path for full supplier and CADAS finance lifecycle acceptance.
- No production deployment, production data use, Odoo production write, Coretax API, or ERP platform selection is implied.

## Architecture boundaries

- One PT, two divisions: Supplier Alkes and CADAS.
- Odoo remains the official accounting/tax ledger.
- CADAS scope remains finance administration only.
- CADAS-Cara-Cerdas stage 6 remains future scope and is not a Lumivara completion blocker.


## Wave 3 — integrated Wave 2 Marathons 10–11 regression PASS (2026-12-24)

- Synced the current Wave 2 migration and acceptance chain through Marathon 11 into the isolated Wave 3 integration branch.
- The integrated Wave 3 CI run **#23**, ID `51381415340`, completed SUCCESS on exact workflow commit `a0943b8b9df6aa3e689c1bce87813ae668df46d5`.
- All steps passed on clean PostgreSQL 18: shared schema and baseline probes, workflow/integration services, Marathon 10–11 migrations, restricted-role RLS, Wave 2 Marathons 1–11 SQL acceptance, and independent-session stock/payment/scholarship/outbox/reversal concurrency.
- This proves the combined database POC regression suite on a clean PostgreSQL environment. It is not proof of a production API host, multi-node application actor middleware, or actual Odoo sandbox posting/read-back.

### Current Wave 3 gates

- Balaka Java 25/Maven runtime and clean PostgreSQL 18 liveness proof remains PASS on audited upstream snapshot, run #6.
- Odoo event-envelope contract is versioned, but the live Odoo adapter, account/journal mapping, credentials, posting/read-back and reconciliation remain pending.
- API host, trusted server-side actor context, end-to-end division isolation and production-like rollback/recovery rehearsal remain open.
- Wave 2 POC exit is PASS; remaining serial custody, proof-of-delivery, recall acknowledgement/closure and revenue-based tutor payable are product-finalization tasks, not reasons to reopen the passed database acceptance gate.
