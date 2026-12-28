> **LEGACY NOTICE — 2026-12-29:** This guide documents the former Odoo bridge and S3 backup implementation. Under the active strict-free serverless architecture in [ROADMAP.md](../ROADMAP.md), Odoo delivery is not an active integration and must not be enabled. The S3 workflow is scaffolding only and is not an approved zero-cost backup solution. Do not configure paid services or secrets from this guide. Retain the remainder as historical implementation/evidence until the dependency audit authorizes removal.

# W4 and W5 execution guide

Updated: 2026-12-28  
Authority: `ROADMAP.md`  
Repository branch: existing `main` only.

## W4 — Odoo bridge and worker

### Implemented in GitHub
- The receiver addon is versioned for **Odoo 18** (`odoo_addons/lumivara_bridge`).
- The receiver verifies HMAC-SHA256, payload SHA-256, division and event type; it enforces idempotency-key replay and changed-payload conflict behavior.
- The outbox worker processes only `supplier_alkes` partner upsert events. CADAS is intentionally excluded until its Odoo event contract is designed and approved.
- `.github/workflows/odoo-bridge-ci.yml` installs the addon into an isolated Odoo 18 + PostgreSQL 18 CI database and runs HTTP acceptance tests for signed upsert, exact replay, changed-payload conflict and invalid signature.
- `.github/workflows/odoo-outbox-worker.yml` is a five-minute scheduled worker. It is disabled until the repository Actions variable `LUMIVARA_ODOO_WORKER_ENABLED=true` is set.

### Required secure configuration
Add these GitHub repository Actions secrets (Settings → Secrets and variables → Actions → New repository secret):

| Secret | Required value |
|---|---|
| `LUMIVARA_DATABASE_URL_ALKES` | Neon connection string for the least-privileged Supplier Alkes runtime role, with required outbox permissions |
| `LUMIVARA_ODOO_WEBHOOK_URL` | Exact target URL ending in `/api/lumivara/events` |
| `LUMIVARA_ODOO_WEBHOOK_SECRET` | Random signing secret; must match the Odoo server environment variable `ODOO_LUMIVARA_WEBHOOK_SECRET` |

Do not commit or paste these values into chat. Configure `ODOO_LUMIVARA_WEBHOOK_SECRET` in the target Odoo host's secret manager/environment, not in Odoo source code.

### Live installation gate
The connected Railway workspace currently exposes no Odoo service for Lumivara, and the repository does not contain a target instance URL or credentials. Therefore no live Odoo installation, module upgrade, endpoint probe, or partner reconciliation has been performed.

Before enabling the worker:
1. Confirm the actual Odoo server is version 18.0 and record its exact build/edition.
2. Install `lumivara_bridge` on a non-production Odoo 18 instance first; update the Apps list and install the addon.
3. Configure `ODOO_LUMIVARA_WEBHOOK_SECRET` securely on that Odoo runtime and verify HTTPS access to `/api/lumivara/events`.
4. Configure the three GitHub secrets above.
5. Run the Odoo bridge CI workflow and one controlled supplier/customer master-data reconciliation in the approved Odoo test company.
6. Only after matching Odoo model, record ID and payload SHA-256 are returned and reconciled, set `LUMIVARA_ODOO_WORKER_ENABLED=true`.

W4 remains **LIVE-INTEGRATION BLOCKED** until the real Odoo instance is identified, configured and reconciled. CI acceptance is not live integration acceptance.

## W5 — independent encrypted backup and recovery

### Current verified state
- Neon project: `silent-tree-90780174`; PostgreSQL 18; one and only one branch, `main` (`br-sparkling-cell-bipuumhs`).
- Neon history retention is currently **6 hours**.
- No automatic snapshot schedule is configured.
- The project is on the Free plan. Neon documentation says scheduled snapshots are available on paid plans; snapshot storage is priced at **$0.09/GB-month**. Manual snapshot allowance on Free is one, and one manual snapshot already exists.
- Existing manual snapshot: `lumivara-main-pre-marathon-2026-12-27`, created 2026-12-26 and expiring 2027-01-26. It predates the latest W3/W4 code work and is not an independent logical backup.

### Implemented pipeline
- `.github/workflows/backup.yml` provides a daily encrypted `pg_dump` pipeline at **17:30 UTC (01:30 Balikpapan time)**.
- Uses PostgreSQL 18 custom-format dump, `age` public-key encryption, S3-compatible external object storage, SHA-256 checksum, upload read-back verification, object-size verification and a manifest with source commit.
- Scheduled execution is gated by the Actions variable `LUMIVARA_BACKUP_ENABLED=true`; no scheduled job is activated until the external destination and secrets are configured.
- The optional restore job is restricted to a self-hosted runner labelled `lumivara-secure-restore`, requires manual workflow dispatch, decrypts the backup only on that runner and refuses a Neon target or the exact production database URL. It verifies the restored migration and table inventory.
- The workflow does not create a Neon branch or restore into production.

### Required secure configuration
Add these GitHub Actions repository secrets:

| Secret | Required value |
|---|---|
| `LUMIVARA_BACKUP_DATABASE_URL` | Unpooled PostgreSQL 18 connection string for a role able to dump all required schemas and rows |
| `LUMIVARA_BACKUP_S3_ENDPOINT` | S3-compatible endpoint URL |
| `LUMIVARA_BACKUP_S3_BUCKET` | Private bucket name in an independent provider/account |
| `LUMIVARA_BACKUP_S3_REGION` | Provider region |
| `LUMIVARA_BACKUP_S3_ACCESS_KEY_ID` | Scoped write/read key for the backup bucket |
| `LUMIVARA_BACKUP_S3_SECRET_ACCESS_KEY` | Matching secret key |
| `LUMIVARA_BACKUP_AGE_RECIPIENT` | Public age encryption recipient key |

Set the Actions variable `LUMIVARA_BACKUP_ENABLED=true` only after all backup secrets are valid and the private bucket has a tested lifecycle policy.

For a real restore drill, additionally configure:
- `LUMIVARA_BACKUP_AGE_IDENTITY`: private age identity key.
- `LUMIVARA_RESTORE_DATABASE_URL`: dedicated isolated PostgreSQL 18 restore target, not Neon and not production.
- A secured, ephemeral self-hosted GitHub runner with labels `self-hosted` and `lumivara-secure-restore`. Restrict it to trusted repository workflows and keep backup decryption material off general-purpose runners.

### Retention and cost decision still required
The workflow needs an independent storage provider and a bucket lifecycle policy. A 30-day encrypted backup retention is the proposed baseline, but it must be checked against the selected provider's storage/egress pricing and owner-approved budget. No provider, bucket, lifecycle policy, Neon paid-plan upgrade or history-retention change has been selected or purchased in this execution.

Do not increase Neon history retention or enable paid scheduled snapshots without owner cost approval. The current 6-hour history setting is unchanged.

### Recovery evidence required to close W5
- At least one successful scheduled encrypted backup uploaded to the independent bucket.
- Download/read-back checksum verification and archive table-of-contents verification.
- Successful full restore of that exact backup to the isolated PostgreSQL 18 target.
- Recorded source SHA, backup object key, encrypted checksum, restore timestamp, schema/table/migration checks, measured RPO/RTO and reviewer evidence.

Until the external destination and secure restore target are configured and a full restore passes, W5 remains **IMPLEMENTED / EXECUTION BLOCKED**, not complete.


## 2026-12-28 exact-main verification update

- Audited main SHA `622e8d79428133162b7db27569750044e10cba65`.
- Odoo 18 bridge CI run #13 (`52329768023`): SUCCESS. Isolated Odoo 18 + PostgreSQL 18 addon install and acceptance tests passed. This is CI evidence, not a live target Odoo reconciliation.
- Backup/restore smoke run #4 (`52329768157`): SUCCESS. Synthetic PostgreSQL 18 dump/encrypt/decrypt/restore passed. This is not a production backup or independent bucket restore.
- Main application CI run #859 (`52329768091`): SUCCESS, both jobs passed on the same SHA.
- W4 remains open until the real Odoo 18 endpoint/addon installation, secure runtime secrets and a controlled partner reconciliation are evidenced.
- W5 remains open until an approved independent bucket/lifecycle, scheduled encrypted backup, read-back verification and restore of that exact backup into the isolated PostgreSQL 18 target are evidenced.
- No live Odoo record, accounting posting, production backup/restore, Neon branch or project was changed. Keep both feature gates disabled until their secure prerequisites are complete.
