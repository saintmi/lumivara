# Option A — Wave 2 parallel POC checkpoint

**Date:** 2026-12-23  
**Branch:** `wave2/option-a-parallel-poc-2026-12-23`  
**Base:** `6e090e8d7b332f4e42820dc1b03d83b757e35dd0`  
**Scope:** initial shared-company/division data contract, Supplier Alkes inventory controls, CADAS finance records, and Neon PostgreSQL integrity probes.

## Current result

Wave 2 has started. This is an engineering checkpoint, not a production architecture approval.

### Track W2-A — shared company/division contract

- One legal company with two division records: Supplier Alkes and CADAS.
- Cost centers are division-owned.
- Actors can receive distinct per-division OPERATIONS, FINANCE or READ_ONLY access grants.
- Domain records carry division identity; child-to-parent references use composite foreign keys to ensure the child and parent belong to the same division.
- Accounting outbox rows bind a division to the same legal company.
- This is a data-integrity baseline only. Application authorization, owner cross-division visibility, finance/operations separation and connection-pool context propagation still require runtime tests. Do not treat a caller-controlled session variable as a security boundary.

### Track W2-B — Supplier Alkes

The initial schema covers supplier/product identity, lot and serial tracking, warehouse role, expiry dates, QC disposition, immutable stock events with unique idempotency keys, recall-to-lot mapping and FEFO candidate indexing.

The model intentionally does not yet implement native stock posting, PO/GRN conversion, reservations, QC transition services, delivery posting, service lifecycle, or a complete recall-to-customer workflow. Those must be proven through transaction-level service tests before the schema can be accepted.

### Track W2-C — CADAS Finance

The initial schema covers student/guardian references, finance service packages, enrollments, invoices and lines, receipts, allocations, scholarship awards, tutor contracts/worklogs/payables and operating expenses.

This is finance-only. It does not introduce an LMS, academic content or student learning records. Outstanding items include recurring billing rules, partial/unapplied cash, refund/reversal workflows, allocation ceilings, scholarship quotas, tutor withholding classification, bank reconciliation and ledger mapping.

### Track W2-D — Neon SQL integrity probes

Disposable Neon project: `lumivara-balaka-poc-20261223` (`flat-water-93355684`), database `lumivara_poc`, PostgreSQL 18.7. All DDL and test records ran on a temporary migration branch; the branch was discarded after the tests. No schema or data was applied to the project’s parent branch.

| Probe | Result |
|---|---|
| Create shared schema and 29 domain tables/indexes | PASS |
| One company, two divisions and division-owned cost centers | PASS |
| Valid CADAS invoice line referencing CADAS cost center | PASS |
| Cross-division invoice-line cost center reference | BLOCKED by composite FK (expected) |
| Supplier/product/lot relationships | PASS |
| FEFO candidate query excludes quarantined stock and enforces remaining shelf-life | PASS |
| Stock event unique idempotency key | PASS |
| Duplicate stock event idempotency key | BLOCKED by unique constraint (expected) |
| CADAS receipt and invoice allocation | PASS |
| Schema and test data remain isolated on temporary branch | PASS; temporary branch deleted |

An earlier draft schema allowed a CADAS invoice line to reference a Supplier Alkes cost center. That test exposed the gap. The draft branch was discarded, and the tested schema was rebuilt with division-bound composite foreign keys before the final probes. The initial failed design is not retained as an accepted artifact.

## Not yet proven

- Balaka Spring Boot/JPA startup against Neon.
- Flyway migration execution and clean-install repeatability against Neon.
- HikariCP and Neon pooled endpoint behavior, especially transaction pooling.
- Hibernate validation, scheduled jobs, retries, concurrent writes and recovery after compute suspend/resume.
- Application-layer authorization and owner/division data visibility.
- Complete supplier workflow transaction paths and CADAS financial invariants.
- Odoo adapter, balanced journal mapping, reconciliation and exactly-once accounting event handling.
- Indonesian tax compliance or current DJP/Coretax file acceptance.

The Balaka upstream repository is read-only to the connected GitHub identity. The audited upstream commit remains `2b7815864956331415f0891fc56f1006ca8e0b24`. The current upstream configuration uses `spring.jpa.hibernate.ddl-auto=validate` and JDBC SSL mode `require`, but these configuration facts are not a runtime compatibility result. A maintained fork or disposable runner with the exact upstream source is needed for the application-level proof.

## Safety and architecture boundaries

- No production data, stock movement, ledger posting, Odoo write, tax submission or production migration.
- Odoo remains the sole official GL/AR/AP and accounting/tax ledger unless the owner explicitly changes that decision.
- Balaka remains a conditional candidate, not an approved production replacement.
- No dual posting.
- The two divisions share one company and one official ledger; do not create a separate ledger per division.
- No CADAS academic/LMS integration is in scope for this ERP finance track.

## Next execution gate

1. Obtain an owner-controlled Balaka fork or disposable source runner and execute exact-commit Flyway/JPA startup tests against Neon.
2. Add negative/positive service tests for actor-to-division authorization and finance-vs-operations access.
3. Port Supplier Alkes acceptance fixtures and test PO → GRN staging → QC quarantine/release → FEFO → delivery/return/recall with idempotency and concurrency.
4. Port CADAS finance scenarios for billing, partial payments, allocations, scholarship caps, tutor payable and refunds.
5. Verify the accounting outbox contract against an Odoo test endpoint without posting to any live ledger.
6. Re-run CI on the exact branch SHA and update the canonical roadmap only after this checkpoint's evidence is complete.


## Exact committed schema artifact verification

- Re-fetched `poc/option-a-wave2/001_shared_domains.sql` from this branch (blob SHA `06f67c4d0747c30c2647ebba9e7a97f8b5c61e5b`) and applied that exact file to a second temporary Neon migration branch `br-sweet-feather-biaj4hen`.
- PostgreSQL accepted the full DDL: 29 tables and three indexes.
- Positive probes passed for one company/two divisions, cost centers, CADAS student/invoice/valid invoice line, Alkes supplier/product/lot, FEFO eligibility query, and stock-event idempotency key creation.
- Negative probes behaved as expected: a CADAS invoice line referencing the Alkes cost center failed with SQLSTATE 23503; a duplicate stock-event idempotency key failed with SQLSTATE 23505.
- The temporary migration branch was deleted with `apply_changes=false`. The parent branch was not modified; the project endpoint remained suspended/idle after cleanup.
- The initial weak-schema experiment and the corrected-schema test branch were both discarded. The committed SQL file is a prototype artifact, not a production migration.

## Repository CI and integration coordination

- The Wave 2 work branch contains documentation and the disposable SQL prototype. A push-event workflow lookup for the latest file commit returned no workflow run. Do not claim GitHub CI PASS for this branch.
- PR #65 remains the sole active integration lane in the canonical repository; this Wave 2 branch has not been opened as a competing integration PR. It remains separate until the owner/integrator chooses the appropriate integration window.


## Parallel vertical test specifications

- Added `poc/option-a-wave2/002_vertical_acceptance_scenarios.md` in commit `6db8495170d567b6009319178a6ef8da669b2da2`.
- The specification defines 14 Supplier Alkes scenarios, 14 CADAS finance scenarios and 8 shared-core/security/accounting-boundary scenarios, including negative division-isolation, idempotency, concurrency, recall, partial payment, scholarship quota and ledger-boundary cases.
- These are test specifications, not executed service tests. They must be converted into executable integration tests in the application POC.

**Latest Wave 2 branch commit:** `6db8495170d567b6009319178a6ef8da669b2da2`. The push workflow lookup returned no run for this commit; exact-head GitHub CI remains NOT RUN / NOT VERIFIED. The branch is not merged and no competing PR was opened while PR #65 remains the repository's stated sole integration lane.


## Neon application-runtime test design

- Added `poc/option-a-wave2/003_neon_runtime_configuration_and_tests.md` in commit `d77de122c30b421489868beca1256c4d27fc30de`.
- Balaka source inspection confirmed its transaction-sequence repository uses JPA `PESSIMISTIC_WRITE` row locking. No matches surfaced in the targeted upstream search for session-level advisory lock functions or persistent `SET search_path`; this is not a complete proof that no indirect session dependency exists.
- Based on current Neon and Spring Boot documentation, the POC will test a pooled runtime datasource plus a separate direct Flyway datasource. The document records the transaction-pooler restrictions and 10 application-runtime test cases.
- This remains a test design. Balaka has not yet been built or started against Neon. The connected account has read-only access to `artivisi/balaka`, so a maintained fork or an owner-controlled source runner is still required.

**Latest Wave 2 branch commit:** `d77de122c30b421489868beca1256c4d27fc30de`. Push workflow lookup returned no run for the latest branch commit; CI is NOT RUN / NOT VERIFIED.


## Runtime execution blocker observed in this session

- The execution container has OpenJDK 21, while the audited Balaka `pom.xml` requires Java 25; Maven and Docker are not installed.
- An attempt to clone the exact upstream source from GitHub failed because the execution container cannot resolve `github.com` (outbound DNS/network unavailable).
- The connected GitHub identity has read-only permission on `artivisi/balaka`; no upstream branch, fork or workflow could be created through the available repository actions.
- Therefore the exact-commit Spring Boot/Flyway/JPA/Hikari runtime test could not honestly be run in this environment. This is a tooling/access blocker, not a Balaka or Neon test failure. The SQL-level Neon evidence remains valid and separate.
- Continue the Supplier Alkes and CADAS scenario design in parallel; for the runtime lane, the next required input is an owner-controlled fork/source runner with Java 25, Maven wrapper/network dependency access and a disposable Neon branch connection supplied via secrets (never in chat or committed files).


## Additional exact-schema CADAS allocation probe

- Re-applied the committed SQL file to a third temporary Neon migration branch.
- A valid CADAS receipt allocation to a CADAS invoice succeeded.
- A duplicate allocation for the same receipt/invoice pair was rejected by the unique constraint (SQLSTATE 23505), as expected.
- The temporary branch was discarded with `apply_changes=false`; parent branch remained unchanged.
- Allocation ceilings (total allocated <= receipt amount and invoice outstanding) are not enforced by the current prototype schema. They remain required service-level transactional invariants and must be covered by concurrent integration tests.


## Parallel execution update — schema guard and executable probes

- Added executable disposable SQL acceptance probes at `poc/option-a-wave2/004_schema_acceptance_probes.sql`.
- Added `poc/option-a-wave2/005_payment_allocation_guard.sql`: a transactionally serialized guard that locks the confirmed receipt and invoice rows, rejects allocation beyond either balance, and makes allocation rows immutable (corrections use auditable reversal events). The tutor payable schema also now rejects negative net payables and withholding greater than gross.
- Re-applied the latest committed base schema and guard to a fresh temporary Neon branch. The function and trigger were created, and the full acceptance DO block completed without SQL errors. This proves the included positive and negative DB probes passed on PostgreSQL 18.7. The temporary branch was deleted with `apply_changes=false`; the parent branch remained unchanged.
- Probe coverage includes valid shared company/two divisions, Alkes supplier/product/lot/QC/stock event, duplicate stock-event idempotency rejection, FEFO exclusion, CADAS student/guardian/enrollment/invoice/line, cross-division cost-center and guardian rejection, partial receipt allocation, receipt and invoice over-allocation rejection, allocation immutability, duplicate allocation rejection, scholarship percentage cap, tutor payable floor and accounting outbox creation.
- This is schema-level proof only. It does not prove API authorization, RLS, concurrent load under multiple independent sessions, refund/reversal ledger, PO/GRN/warehouse movement, or service-level state transitions.

## Parallel vertical contracts added

- `006_supplier_alkes_implementation_contract.md`: PO/GRN/QC/warehouse/FEFO/reservation/delivery/recall/returns state machine and missing aggregate list.
- `007_cadas_finance_implementation_contract.md`: effective-dated billing, receipt/unapplied cash, scholarship quota, tutor payable and expense service contract.
- `008_shared_security_accounting_contract.md`: transaction-local actor context, role/division RLS matrix, background jobs and Odoo outbox/reconciliation boundary.
- These contracts deliberately identify gaps rather than label unfinished functionality as implemented.

## Latest branch and CI evidence

- Latest Wave 2 work branch commit at this checkpoint: `c24f46f7b0643b760454a7e640bc28f284d09776`.
- No push workflow run was returned for this Wave 2 commit. Wave 2 branch CI is NOT RUN / NOT VERIFIED.
- Mainline workflow #458 for roadmap SHA `2d6abac2cbe38dd8f27e52c33cddc7661437878b` has now completed: `package-and-static` PASS and `clean-site-install` PASS. This validates the roadmap checkpoint commit only; it does not validate the separate Wave 2 work branch.
- Current open PRs include #65 (P3/P6 integration), #66 (local bootstrap documentation) and #67 (P6 HTTP hardening draft). The Wave 2 branch remains separate and no competing PR has been opened.
- Neon project `lumivara-balaka-poc-20261223` has only its default main branch remaining; every temporary test branch from this session was discarded.


## Disposable PostgreSQL CI harness

- Added `.github/workflows/wave2-option-a-poc.yml` to run the exact committed schema, allocation guard and positive/negative SQL probes against a disposable PostgreSQL 18 service container.
- The workflow is configured for pushes to the Wave 2 work branch and pull requests touching the POC files.
- GitHub returned no push workflow run for workflow-creation commit `bb44137052ca0e418da152eb838c8148f176e586`. Therefore the workflow definition exists, but hosted GitHub Actions execution is NOT VERIFIED. The same latest schema and acceptance SQL were independently executed against the Neon PostgreSQL 18.7 disposable branch and passed.
- The last successful Neon test branch was deleted. Only the default Neon project branch remains.


## Wave 2 Marathons 1–3 — parallel implementation checkpoint (2026-12-23)

### Implemented on the isolated Wave 2 branch

- Added \`poc/option-a-wave2/009_wave2_vertical_marathon_1_3.sql\`.
- Supplier Alkes schema now includes PO/PO line, GRN/GRN line, warehouse balance, append-only stock ledger, reservation/lines, warehouse transfer/lines, customer, delivery/lines and customer/supplier return aggregates.
- GRN insert guard locks the PO line and rejects cumulative received quantity above ordered quantity. Stock reservation uses a conditional atomic balance update and requires a released warehouse plus a released, unexpired lot meeting product minimum shelf-life. \`eligible_fefo_lots\` exposes the FEFO candidate set.
- CADAS Finance schema now includes effective-dated/versioned fee schedules, billing runs and deterministic invoice-run keys, invoice credit/debit adjustments, unapplied-cash events, scholarship programs with quota accounting and expense evidence.
- Scholarship quota reservation serializes through a conditional row update. The earlier payment allocation guard remains in force: confirmed receipts only, receipt/invoice ceilings, row locking and immutable allocations.
- Shared layer now includes transaction-local actor context lookup, division/functional RLS policies, owner read-only default, immutable audit/stock/cash events, and accounting outbox payload version/hash, retry metadata and immutable payload protection.
- Restricted application test role is explicitly denied direct access to \`actor\` and \`actor_division_access\`; trusted server-side identity resolution remains required before setting transaction-local \`app.actor_id\`.

### Neon PostgreSQL 18.7 evidence

- Applied exact base schema \`001\`, payment guard \`005\`, and latest vertical/security extension \`009\` to disposable branch \`wave2-marathon-1-3-final-20261223\` (\`br-summer-base-biur75dl\`) in project \`flat-water-93355684\`.
- Catalog inspection returned 52 tables, 50 RLS-enabled tables, 50 RLS policies, 7 functions and 6 custom triggers in \`wave2_option_a\`.
- Seeded one company/two divisions and role-scoped fixtures, then ran the restricted-role acceptance DO block. It passed division isolation, owner read-only behavior, missing-context fail-closed behavior, cross-division supplier FK rejection, cumulative PO over-receipt rejection, atomic stock reservation ceiling, scholarship quota ceiling, duplicate billing key rejection, payment allocation ceiling, outbox payload hash and stock ledger append probes.
- A separate restricted-role probe after revoking identity-table grants confirmed \`wave2_app_test\` cannot read \`actor\` or \`actor_division_access\`.
- Neon project's default \`main\` branch was not changed. Temporary test branches remain separate from the default branch.

### Hosted CI

- Expanded \`.github/workflows/wave2-option-a-poc.yml\` to run base schema, baseline probes, bootstrap fixtures, the full 009 migration, post-RLS fixtures, and the restricted-role acceptance script.
- Exact push run for workflow commit \`6c11603bcecf75ce880b2afdf61b6df5481dfc1b\`: run **#15**, ID \`51365522857\`. At checkpoint writing, job \`postgres-18-schema-acceptance\` was still in progress; do not report hosted CI PASS until the run and its job conclude successfully on that exact SHA.

### Remaining boundaries — not yet complete

- This is database/schema and transaction-guard progress, not a completed application vertical. API/service orchestration for complete PO → QC → delivery → recall and CADAS billing/refund/tutor/expense workflows remains to be implemented and tested.
- Independent-session concurrency tests, serial custody/recall resolution, full return/release workflow, invoice issue immutability, scholarship eligibility/approval, and full reconciliation reporting remain open.
- Balaka Java 25 + Spring Boot/Flyway/JPA/Hikari runtime proof is still blocked by the upstream read-only access and unavailable Java 25/Maven/Docker source runner.
- Odoo adapter/read-back reconciliation remains untested. Odoo remains the sole official ledger; no production posting or production data was used.
- No production migration, deployment, stock posting, Odoo production write, tax submission or platform-selection approval is implied by this checkpoint.


### Security refinement and final Wave 2 CI confirmation

- Refined \`eligible_fefo_lots\` to use PostgreSQL \`security_invoker = true\`, so the view cannot bypass the caller's RLS policies.
- Moved the accounting outbox into a shared operations/finance/read-only policy: Alkes operations and CADAS finance can create their own source events; read-only actors can inspect only their authorized division.
- Re-applied the final migration on a fresh Neon PostgreSQL 18.7 branch \`wave2-marathon-1-3-security-recheck\` (\`br-red-sound-bidyxops\`). The latest \`010\` restricted-role acceptance script passed. A separate view test returned one Alkes FEFO row to the Alkes actor and zero rows to the CADAS actor; an Alkes operations outbox insert also passed.
- Hosted Wave 2 CI run **#16** (ID \`51366089248\`) completed SUCCESS on migration/security commit \`608daa42a6fc4eb8eb343e6ead61fe68340f407e\`.
- Hosted Wave 2 CI run **#17** (ID \`51366624018\`) completed SUCCESS on exact acceptance-test commit \`a2e8445e3b350f0c17ab7632738d095803b76664\`. The latest tests now include FEFO view isolation and shared outbox write access in addition to the prior RLS/transaction cases.


## Wave 2 Marathons 4–6 — workflow service layer (2026-12-23)

### Implemented

- Added \`013_wave2_marathon_4_6_workflow_services.sql\` and \`014_wave2_marathon_4_6_acceptance.sql\`.
- **CADAS Finance invoice issue:** \`issue_finance_invoice\` locks the draft invoice, checks that invoice-line totals equal subtotal, transitions DRAFT → ISSUED, records an append-only workflow transition, and emits an idempotent accounting outbox event. Issued commercial fields and invoice lines are immutable; changes must use credit/debit adjustment or reversal records.
- **Supplier Alkes QC disposition:** \`record_qc_disposition\` requires operations access, locks a quarantined lot, validates result/disposition combinations, records QC evidence, and releases the lot only for PASS + RELEASE. Other permitted outcomes keep the lot quarantined or block it for supplier return. A workflow event and accounting outbox event are recorded.
- **Shared accounting delivery:** \`claim_accounting_outbox\` uses row locks with \`SKIP LOCKED\`, bounded batch size and retry eligibility; claim increments attempt count and transitions to SENT. \`acknowledge_accounting_outbox\` accepts acknowledgement only for a SENT event and records receiver reference.
- Added append-only \`workflow_transition_event\` history with division-scoped RLS.
- Expanded the Wave 2 workflow CI to apply migration 013 and run acceptance script 014 under the restricted application role.

### Verification

- Neon PostgreSQL 18.7 fresh disposable branch: \`wave2-marathon-4-6-acceptance-20261223\` (\`br-lucky-cherry-bis45xe8\`), project \`flat-water-93355684\`.
- Applied base schema, payment guard, baseline probes, Marathons 1–3 schema/fixtures and Marathons 4–6 service migration. Restricted-role acceptance scripts 010 and 014 both passed.
- Acceptance verifies invoice issue and outbox event creation, immutable issued invoice fields and lines, outbox claim + acknowledgement, QC PASS/RELEASE disposition, lot status transition, QC evidence/outbox event, append-only workflow history, and invalid QC disposition rejection.
- Hosted GitHub Actions Wave 2 run **#22**, ID \`51368075309\`, completed SUCCESS on exact workflow commit \`28047494199edae681426d74c23d4732b4e03333\`. All steps passed, including the Marathons 4–6 acceptance script and artifact checksums.
- No production database, inventory, invoice, or Odoo ledger was modified.

### Remaining application-level work

- These are PostgreSQL service functions and integration contracts, not a complete HTTP/API application. Authentication middleware, request validation, DTOs, API endpoints, observability and end-to-end client tests remain open.
- QC is not yet a complete multi-stage inspection workflow (sampling, rework, evidence attachments, supplier return execution and recall resolution remain).
- Outbox claim/ack is not yet an Odoo adapter. Payload mapping, external idempotency, error classification/backoff policy, Odoo sandbox posting and read-back reconciliation remain open.
- Invoice issue is implemented; automated recurring billing, payment status reconciliation, refunds/reversals, tutor payable approval/payment and expense approval/posting remain open.
- Independent concurrent-session race tests are still required for reservations, PO receipts, scholarship quotas and outbox claiming. \`SKIP LOCKED\` is present in the claim implementation, but no multi-connection stress proof is claimed.
- Balaka Java 25/Spring Boot/Flyway/JPA runtime proof remains a separate runner/source-access gate.



## Wave 2 Marathon 7 — stock receipt posting and payment reversals (2026-12-23)

### Implementation

- Added `post_goods_receipt`: locks a staged receipt, requires accepted lines to identify a released warehouse and a matching QC-released lot, appends receipt events to the immutable stock ledger, updates warehouse and lot balances atomically, advances GRN/PO status, and emits workflow history plus an accounting outbox event.
- Added a required target warehouse on each goods-receipt line.
- Added append-only `payment_allocation_reversal` records and `reverse_payment_allocation`. The service locks receipt and invoice, enforces reversal ceilings, recalculates invoice status, and writes workflow history.
- Updated payment allocation capacity checks so reversed amounts can be allocated again without changing original allocation rows.
- Added `fail_accounting_outbox` with bounded exponential retry backoff and preserved immutable stock ledger history.

### Verification evidence

- Neon PostgreSQL 18.7 disposable branch `wave3-marathon-7-acceptance-recheck-20261223` (`br-bold-wave-bi95lwuz`), project `flat-water-93355684`; migration 015 applied and acceptance 016 passed under restricted role `wave2_app_test`.
- Acceptance passed GRN → stock ledger → warehouse balance posting, immutable ledger rejection, stock receipt outbox claim and retry scheduling, partial payment reversal, invoice status recalculation, rejection of over-reversal, and reallocation of the reversed receipt capacity.
- Wave 2 hosted CI run **#26**, ID `51371015370`, completed SUCCESS on exact workflow commit `c1c9b4bdc88ecbfe3722987346853620ff0d3622`. All 18 job steps completed successfully, including restricted-role acceptance for Marathons 1–3, 4–6 and 7.
- Migration: [015_wave2_marathon_7_integrity_services.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/015_wave2_marathon_7_integrity_services.sql).
- Acceptance: [016_wave2_marathon_7_acceptance.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/016_wave2_marathon_7_acceptance.sql).

### Remaining gates

- No independent multi-connection race test has yet been run for stock receipt, allocation/reversal, scholarship quotas or outbox claim/retry.
- No HTTP/API host or server-authenticated actor middleware has been implemented; caller-controlled session variables are not an application security boundary.
- Full QC sampling/rework, supplier/customer returns, recall-to-customer, reservation/picking/delivery, recurring billing orchestration, scholarship award approval/reconciliation, tutor payable and expense approval/posting remain open.
- No Odoo adapter or sandbox posting/read-back has been performed. No Balaka runtime outcome is inferred from this SQL acceptance.
- All work remains disposable POC only; no production database, stock, invoice, ledger or Odoo data was changed.


## Wave 2 Marathon 8 — reservation, dispatch and recurring billing (2026-12-23)

### Implementation

- Added `create_stock_reservation`: validates released warehouse/lot and shelf-life eligibility, locks the warehouse balance, enforces available quantity, updates reserved quantity, and records workflow/outbox events. Repeated idempotency keys return the original reservation and reject payload mismatch.
- Added `pick_delivery`: locks delivery and reservation aggregates, verifies unpicked reserved quantities, and advances the delivery/reservation state.
- Added `dispatch_delivery`: requires all reservation quantities to be picked, decrements on-hand and reserved balances atomically, decrements lot available quantity, appends immutable DELIVERY stock ledger events, and emits workflow/outbox records.
- Added `generate_recurring_invoice`: locks the billing run/enrollment/fee schedule, validates active enrollment and effective fee schedule, creates a deterministic billing item and invoice, issues it through the existing invoice service, and returns the same invoice on repeated invocation even after the run completes.

### Verification evidence

- Neon PostgreSQL 18.7 disposable branch `wave3-marathon-7-acceptance-recheck-20261223` (`br-bold-wave-bi95lwuz`) extended with Marathon 8 migration and acceptance. Restricted-role acceptance passed reservation idempotency, pick/dispatch, balance decrement and reservation release, delivery stock ledger event, recurring invoice issue, duplicate invocation idempotency, and single outbox event.
- Wave 2 CI run **#34**, ID `51372785058`, completed SUCCESS on exact code/migration commit `9cf2eee35034d6d75fc1afac247ad3f5d9de62c7`. All job steps passed, including the complete Wave 2 RLS, Marathons 4–6, 7 and 8 acceptance suites.
- Migration: [017_wave2_marathon_8_lifecycle_services.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/017_wave2_marathon_8_lifecycle_services.sql).
- Acceptance: [018_wave2_marathon_8_acceptance.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/018_wave2_marathon_8_acceptance.sql).

### Remaining gates

- Independent multi-connection concurrency/race tests remain open for stock reservations, PO receipt ceilings, payment allocation/reversal, scholarship quotas and outbox claiming.
- Full pick/delivery partial fulfilment, serial custody, customer/supplier return, QC rework, recall resolution and delivery confirmation remain open.
- Recurring billing is an idempotent database service; production scheduler/API orchestration, billing exceptions, proration, scholarship application and management reconciliation remain open.
- No production posting, ledger write, Odoo integration or application/API readiness is implied.


## Wave 2 Marathon 9 — independent multi-session concurrency acceptance (2026-12-23)

### Implemented test harness

Added `019_wave2_marathon_9_concurrency.sh`, which opens independent PostgreSQL sessions and deliberately races:
- two stock reservations of 6 units against 10 available units — exactly one succeeds and reserved quantity ends at 6;
- two payment allocations of 80 against one confirmed receipt of 100 — exactly one succeeds and allocated total ends at 80;
- two scholarship quota reservations of 60 against quota 100 — exactly one returns true and consumed quota ends at 60;
- two concurrent outbox claims — each returns a distinct event, validating `FOR UPDATE SKIP LOCKED` behavior.

### Verification evidence

- Wave 2 CI run **#37**, ID `51373572141`, completed SUCCESS on exact commit `eed6e680a872f7ac44668312866c6c5caa7d5ddf`.
- All CI steps passed, including baseline schema probes, RLS acceptance, Marathons 4–6, 7, 8 and the independent-session Marathon 9 concurrency script.
- This proves the four tested race scenarios on clean PostgreSQL 18 CI. It does not yet prove every possible production workload or multi-node API behavior.

### Remaining Wave 2 gates

- Marathon 10 final freeze, migration/rollback audit and consolidated end-to-end acceptance remain.
- Add concurrent reversal-vs-allocation and repeated outbox retry/acknowledgement stress coverage.
- Supplier Alkes return/recall and QC rework, full partial-delivery handling, serial custody and delivery confirmation remain.
- CADAS scholarship reconciliation, tutor payable and expense approval/posting remain.
- No application/API host, production data or Odoo posting was exercised.


## Wave 2 Marathons 10–11 — final lifecycle hardening and acceptance PASS (2026-12-24)

### Marathon 10 — payment reversal and accounting handoff

- Hardened `reverse_payment_allocation` with an advisory transaction lock on the idempotency key, exact payload replay checks, serialized reversal ceiling validation, invoice status recalculation after partial/full reversal, and a versioned accounting outbox event for each reversal.
- Verified reversal from PAID to PART_PAID and then ISSUED, duplicate request replay, exactly one outbox event per reversal, and retry/claim/acknowledgement of failed outbox events.

### Marathon 11 — Supplier Alkes and CADAS Finance lifecycle

- QC rework/retest now produces a distinct immutable QC case and outbox event for each inspection; this fixes the previous unique-event collision when a lot is inspected more than once.
- Customer returns preserve the source lot, create a separate quarantine lot, book physical on-hand at receipt while keeping availability at zero, and only release availability after PASS/RELEASE QC. Repeated return-line requests are idempotent.
- Supplier returns enforce source GRN and accepted-quantity ceilings, require unreserved released stock, decrement warehouse/lot quantities, append immutable negative SUPPLIER_RETURN ledger events and emit accounting outbox events.
- Recall cases mark affected lots RECALLED and the delivery transition guard blocks pick/dispatch if any lot has subsequently become non-released.
- CADAS Finance now has verified-worklog tutor payable generation, withholding calculation, approval and paid handoff; expense evidence-gated DRAFT → SUBMITTED → RECORDED flow; and approved scholarship award application to DRAFT invoices with an RLS-aware reconciliation view.
- PERCENT_REVENUE tutor compensation deliberately rejects automatic payable generation until a reconciled revenue basis is supplied; no revenue amount is guessed.

### Verification evidence

- Neon PostgreSQL 18.7 disposable acceptance recheck passed the Marathon 10–11 lifecycle cases, including customer quarantine receipt, QC FAIL/REWORK then PASS/RELEASE, restock idempotency and physical-vs-available quantity, supplier return ledger posting, recalled-lot delivery block, tutor payable, expense evidence workflow, scholarship application and reconciliation.
- Wave 2 CI run **#65**, ID `51381052089`, completed SUCCESS on exact commit `76c944295a6455238081c60fd50883eaa50c6306`.
- Every hosted CI step passed on a clean PostgreSQL 18 database: schema probes, RLS/vertical acceptance, Marathons 4–6, 7 invoice/QC/stock/payment acceptance, Marathon 8, Marathon 10–11, Marathon 9 independent-session concurrency and SHA-256 artifact checksums.
- Run: https://github.com/saintmi/lumivara/actions/runs/51381052089

### Wave 2 POC exit status

**PASS — database/service POC acceptance scope.** The complete current Wave 2 migration and acceptance chain passes on a clean hosted PostgreSQL 18 run and the targeted Neon disposable recheck. This is not an application production release: API host/auth middleware, full serial-level return/recall acknowledgement, delivery proof-of-delivery, full scheduler orchestration, real Odoo sandbox posting/read-back/reconciliation, production migration/rollback rehearsal and owner-controlled operational sign-off remain outside this database POC gate. No production data or ledger writes were made.


### Cross-wave regression confirmation (2026-12-24)

- The same Wave 2 Marathons 1–11 acceptance chain was then exercised from the separate Wave 3 integration branch.
- Wave 3 CI run **#23**, ID `51381415340`, completed SUCCESS on workflow commit `a0943b8b9df6aa3e689c1bce87813ae668df46d5`, including clean PostgreSQL 18 schema setup, all Wave 2/3 SQL acceptance and the independent-session concurrency suite.
- This is an additional cross-wave regression confirmation; it does not expand the Wave 2 exit claim into production application/API or Odoo readiness.
