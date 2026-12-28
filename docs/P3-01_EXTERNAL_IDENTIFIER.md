> **HISTORICAL DESIGN — superseded 2026-12-29:** This document describes the former Frappe/ERPNext/MariaDB and/or Odoo-era implementation. It is retained for audit history and behavior-reference only. Do not execute its runtime, schema, database, posting, integration or deployment instructions. Current authority is [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3: Vercel serverless + FastAPI + Neon PostgreSQL 18, with native Lumivara Finance/Tax still subject to implementation and acceptance.

# P3-01 — External Identifier Mapping

## Scope

The first shared-master-data slice records an external identifier against an existing ERPNext master record. It does not create, merge, or overwrite Customer, Supplier, Item, UOM, Warehouse, or Company records.

## Contract

- One exact external identifier is unique within its source system.
- The same identifier text may exist in a different source system.
- Source-system and external-ID values are trimmed but otherwise preserved. Case and punctuation are significant; no case folding or fuzzy normalization is applied.
- A SHA-256 identity key is derived from the exact source-system/external-ID pair. The unique database index applies to this fixed lowercase hex key, avoiding case-insensitive text-collation ambiguity.
- The internal target must be an existing record of an allowlisted master DocType.
- The initial allowlist is Company, Customer, Item, Supplier, UOM, and Warehouse.
- Only System Manager can access the DocType until the role/company/branch/warehouse permission matrix is defined and tested.
- Changes are tracked by Frappe's document change timeline.
- Uniqueness is enforced both in server-side validation and by a database unique constraint on the derived identity key.

## Explicit non-goals

- No fuzzy matching or automatic duplicate merge.
- No automatic master creation from Odoo or other source systems.
- No inferred legal identity, customer qualification, credit, tax, or branch policy.
- No accounting entries or ERPNext AR/AP/GL ownership.

## Acceptance

The slice is accepted only after clean-site install/migrate, app tests, and static checks pass in CI. It remains subject to administrator UAT before operational rollout.
