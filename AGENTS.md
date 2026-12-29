# AGENTS.md — Lumivara ERP Operational Rules

**Purpose:** Permanent operational instructions for any coding agent working on this repository. Read this file before doing any work. Also read `ROADMAP.md` before making changes.

## 1. Repository Rules (Non-Negotiable)

- Work **only** on branch `main`. Never create a new branch, PR, or backup branch.
- **Never push**, deploy, or modify Neon production.
- Never run production DDL/DML or change production data.
- Never do live accounting/tax posting.
- Never delete historical migrations or data.
- All new migrations must be additive, idempotent where possible, with safe rollback.
- Never use dummy data as production transactions.
- Never enable live accounting/tax posting without owner approval.
- Never invent legal identity, NPWP/NITKU, opening balances, or financial data.
- Never claim CI PASS as production acceptance evidence.
- Never disable tests to make CI green.
- Never use mocks as substitutes for integration tests.

## 2. Legal/Tax Identity Policy (NOT a Development Blocker)

- Legal entity identity (names, NPWP/NITKU) and tax configuration are **NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION**.
- Owner supplies these via the application UI after login. They are not development prerequisites.
- Login, dashboard, and modules that don't depend on tax config must work with identity fields NULL.
- Modules requiring business config must show `NOT CONFIGURED` status with clear instructions; they must not crash or block other modules.
- Never invent legal names, NPWP/NITKU, tax status, or opening balances.
- Never ask the owner for secret data. Owner enters it through the UI.

## 3. Status Classifications (Use in ROADMAP.md)

| Status | Meaning |
|--------|---------|
| IMPLEMENTED | Code exists |
| TESTED | Tests run and pass (synthetic fixtures) |
| VERIFIED | Verified with CI/DB evidence |
| NOT CONFIGURED | Waiting for owner post-login config (not a dev blocker) |
| BLOCKED_ENV | Genuine environment blocker (no local PostgreSQL 18, no Docker) |
| PRODUCTION APPROVAL REQUIRED | Production migration/deploy/backup needs owner approval |

**Never use `OWNER ACTION REQUIRED` for development work that can be done independently.**

## 4. Development Priorities P0–P4

| Priority | Area | Exit Evidence |
|----------|------|---------------|
| P0 — Authentication | Login, logout, password reset, email verification, error handling, password visibility toggle, session/token security | Unit tests pass, all auth flows tested |
| P1 — Authorization | Owner dashboard, Supplier Alkes/CADAS division access, server-side separation, no cross-entity access | Negative authorization tests pass |
| P1 — MFA | Enrollment, TOTP confirmation, login verification, recovery code, single-use recovery code, DB privilege matrix | MFA unit tests pass |
| P3 — ERP | Procurement, inventory, sales, accounting, tax, reporting, RAG, AI, audit trail | Modules open and testable without real tax identity |
| P4 — Database | 19 migrations, 17 SQL tests, Python DB tests, RLS, idempotency/concurrency | BLOCKED_ENV locally; CI runs via postgres:18 |

## 5. Testing Policy

- Use **synthetic fixtures** only. No real legal/tax data for development.
- Login works with tax identity NULL.
- Dashboard opens without tax identity.
- Modules not depending on tax config are accessible.
- Tax modules show clear NOT CONFIGURED status when data missing.
- Tax transactions requiring config are rejected with proper error messages (no crashes).
- Cross-entity access blocked (RLS verified).
- MFA works without NPWP/NITKU.
- Password reset/email verification work.
- Password visibility toggle works on all password fields.
- Runtime roles have no excessive privileges.
- Migrations apply consistently (19/19 contiguous).
- ERP workflows testable with synthetic data.
- **Never change BLOCKED_ENV to PASS without actual execution.**
- **Never claim production-ready based only on unit tests.**

## 6. Before Starting Work

1. Read `ROADMAP.md` (single source of truth).
2. Read this `AGENTS.md`.
3. Check `git status` and `git log` — verify clean `main`, current SHA.
4. Run `python scripts/check_bootstrap.py`, `ruff check`, `ruff format --check`.
5. Run all local Python tests.
6. Do not start work if working tree is dirty without reconciling first.

## 7. After Finishing Work (Every Session)

1. Run all verification checks (bootstrap, lint, format, tests).
2. Update `ROADMAP.md` with actual status (not planned status).
3. Commit changes locally to `main` (never push — owner decides).
4. Do not claim completion without test evidence.

## 8. What Requires Owner Approval (Production Only)

- Production migration application (DDL)
- Production deployment
- Production backup/restore credentials and target
- Real-account owner UAT (MFA, login, email verification)
- Legal/tax identity data entry (done via UI, not by AI)
- Live accounting/tax posting

## 9. What Does NOT Require Owner Approval (Development)

- All code changes, migrations (additive, not applied to production)
- Test creation and execution (synthetic fixtures)
- Documentation updates (ROADMAP.md, AGENTS.md, README.md)
- CI workflow updates
- Bug fixes and refactoring

## 10. Prohibited Actions

- Do not create documents that duplicate ROADMAP.md content.
- Do not create a second roadmap, audit ledger, or addendum.
- Do not change the agreed architecture without impact audit and technical reason.
- Do not stop all work because one item is blocked; continue independent work.
- Do not claim work is complete without implementation and test evidence.
