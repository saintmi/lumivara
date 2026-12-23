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
- GitHub Actions runs **#1** (`51371289914`) and **#2** (`51371298534`) were still running at checkpoint authoring; the build/runtime result is therefore **PENDING**, not PASS.
- The upstream repository is checked out read-only; no upstream file is modified.

## Current gates

- Balaka clean PostgreSQL startup and Flyway/JPA validation: pending exact-SHA workflow result.
- Odoo adapter implementation, sandbox posting, read-back and reconciliation: pending credentials and runtime integration.
- Independent multi-connection race tests: pending for stock, payment, scholarship quota and outbox.
- Wave 2 Marathons 8–10 remain the critical path for full supplier and CADAS finance lifecycle acceptance.
- No production deployment, production data use, Odoo production write, Coretax API, or ERP platform selection is implied.

## Architecture boundaries

- One PT, two divisions: Supplier Alkes and CADAS.
- Odoo remains the official accounting/tax ledger.
- CADAS scope remains finance administration only.
- CADAS-Cara-Cerdas stage 6 remains future scope and is not a Lumivara completion blocker.
