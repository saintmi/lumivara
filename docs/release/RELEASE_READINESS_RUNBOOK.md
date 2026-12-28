> **SUPERSEDED — 2026-12-29:** This runbook contains historical Frappe/ERPNext, MariaDB, Redis, Odoo and persistent-worker assumptions. It is not an active deployment procedure. Follow the strict-free Vercel + Neon PostgreSQL 18 serverless architecture and the F0–F9 acceptance gates in [ROADMAP.md](../../ROADMAP.md). Do not run any command below against production without a new serverless-specific runbook and explicit owner authorization. Retained for historical audit only.

# Lumivara release readiness and recovery runbook

Status: **Preparation only — no production deployment authorized**  
Owner: Lumivara product owner and designated release operator  
Authority: `ROADMAP.md` in this repository.

## 1. Release entry gates

Do not schedule a production change until all of the following are true:

- P3 integrated receipt, QC, FEFO, dispatch, recall and disposal acceptance is signed.
- P4 Odoo single-ledger, idempotency, cancellation/correction and reconciliation scenarios pass in a disposable Odoo environment.
- P5 each enabled tax workflow has a versioned official fixture, checksum, golden-file round-trip and practitioner approval.
- P6 private-file direct-URL role matrix and five-scenario maintenance trial pass with owner sign-off.
- P2 role workspace task flows and permission-denial checks pass.
- Security review, dependency/SBOM review and performance smoke tests pass.
- Staging migration and restore rehearsals pass.
- Product owner authorizes the exact release SHA and change window.

## 2. Pre-change checklist

1. Freeze the release candidate SHA and verify the repository is clean.
2. Record exact Frappe/ERPNext/app dependencies, runtime versions, image digests and configuration revision.
3. Export the installed-app list and site configuration keys (redact all values).
4. Verify available disk, database, private-file storage, Redis and worker health.
5. Capture database backup and private/public file backup; record checksums and timestamps.
6. Verify the backup can be read and that the restore target is isolated from production.
7. Confirm integrations are in the approved state; no unapproved Odoo or Coretax action is enabled.
8. Record operator, approver, change ticket, rollback decision owner and communications channel.

## 3. Disposable backup/restore rehearsal

Use synthetic data only. The rehearsal must prove both database and file recovery.

- Take a Frappe site database backup and include files.
- Record backup artifact names, byte sizes, SHA-256 checksums, start/end timestamps and site/app SHA.
- Restore to a fresh disposable site with matching pinned Frappe/ERPNext/app versions.
- Run migration only on the disposable restore target.
- Verify installed apps, user/role fixtures, representative DocTypes, document counts, file counts, private attachment permissions, and representative file checksums.
- Run the full Lumivara app test suite and smoke-test login, workspace access, stock inquiry, service history and tax queue.
- Record measured RPO and RTO. Compare with owner-approved targets; do not invent targets.
- Delete disposable resources only after evidence is archived and reviewed.

Required evidence record: source SHA, backup ID, checksums, restore host/site, operator, timestamps, measured RPO/RTO, test report, deviations and reviewer sign-off.

## 4. Migration and smoke rehearsal

- Restore a copy of the latest approved staging backup into a disposable site.
- Apply the exact release candidate and run `bench --site <site> migrate`.
- Run `bench --site <site> run-tests --app lumivara`.
- Verify module/workspace visibility by role and verify that hidden navigation does not imply authorization.
- Exercise non-posting draft flows and inspect audit trails.
- Do not submit stock or finance transactions unless the test scenario explicitly requires it and all external effects are isolated.

## 5. Monitoring and alerts

Before production release, configure and test alerts for:

- HTTP 5xx rate, latency and worker/queue backlog.
- MariaDB connectivity, replication/storage health and backup failures.
- Redis availability and queue saturation.
- Scheduler/worker heartbeat and failed jobs.
- Disk/inode and private-file storage capacity.
- Permission-denied spikes and unexpected public/private file exposure.
- P3 stock reconciliation exceptions and failed receipt conversion.
- P4 handoff backlog, retry age, dead-letter count and reconciliation mismatch.
- P5 fixture checksum/version mismatch and rejected export validation.

Each alert needs severity, owner, acknowledgement target, escalation route and runbook link.

## 6. Rollback decision

Rollback is mandatory when data integrity, authorization, stock/accounting reconciliation, or critical user workflows are materially compromised.

1. Stop the affected integration/worker or feature flag first; do not delete transaction evidence.
2. Freeze new writes only under the incident commander’s direction.
3. Compare current state with the last verified backup and identify committed stock/ledger/tax effects.
4. Never use database restore as an automatic substitute for compensating business transactions.
5. Restore only with explicit owner authorization and a tested recovery procedure.
6. Reconcile ERPNext stock, Odoo ledger, tax artifacts and attachment access before reopening operations.
7. Record incident timeline, affected documents, corrective transactions, owner approvals and follow-up tests.

## 7. Release sign-off record

The release record must contain:

- Exact release SHA and CI run URL.
- P2–P7 gate evidence links and named approvers.
- Security/SBOM/performance results.
- Backup and restore evidence including measured RPO/RTO.
- Migration and smoke test report.
- Monitoring and rollback verification.
- Deployment operator and owner authorization.
- Post-deployment verification and rollback window closure.

Until the record is complete and approved, status remains **NOT AUTHORIZED FOR PRODUCTION**.
