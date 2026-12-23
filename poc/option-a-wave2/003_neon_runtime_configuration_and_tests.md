# Neon runtime configuration and application proof plan

**Status:** design/test plan only; not yet executed against Balaka runtime.  
**Balaka source audited:** `2b7815864956331415f0891fc56f1006ca8e0b24`.

## Source facts verified

- Balaka's `application.properties` uses `spring.datasource.url`, username and password from environment variables, SSL mode `require`, and `spring.jpa.hibernate.ddl-auto=validate`.
- Balaka uses Spring Data JPA, Flyway and the PostgreSQL JDBC driver.
- `TransactionSequenceRepository.findBySequenceTypeAndYearForUpdate` uses `@Lock(LockModeType.PESSIMISTIC_WRITE)`; this is a row lock used inside the JPA transaction.
- Balaka's operations guide says Flyway migrations run automatically at application startup.
- The inspected repository search returned no matches for `pg_advisory_lock`, `pg_advisory_xact_lock`, `SET search_path` or `set_config`. This is search evidence, not a proof that no indirect/session-state dependency exists.

## Neon behavior relevant to Balaka

Neon documents that its pooled endpoint uses PgBouncer in transaction mode. The pooled hostname adds `-pooler`. Session-dependent features such as persistent `SET`, `LISTEN/NOTIFY`, SQL `PREPARE/DEALLOCATE`, temporary tables that preserve rows and session-level advisory locks are not supported through that pooled endpoint. Neon recommends direct connections for schema migrations, backup/restore, session-level advisory locks and other work requiring a continuous session.

Neon also documents transaction-local context via `set_config(name, value, true)` inside a transaction; the value is cleared at commit/rollback and avoids leaking request context across pooled clients. Do not use session-persistent `SET` or `set_config(..., false)` on the transaction pooler.

## Candidate configuration split to test

This is a test hypothesis, not a production setting already verified:

- Runtime `spring.datasource.url`: Neon pooled JDBC hostname (`-pooler`) with SSL required; let HikariCP manage the application-side pool with a deliberately small maximum pool size for the 0.25 CU POC.
- Migration `spring.flyway.url`: Neon direct JDBC hostname (no `-pooler`), with separately injected Flyway username/password. Spring Boot supports a dedicated Flyway datasource when `spring.flyway.url` or `spring.flyway.user` is set.
- Keep `spring.jpa.hibernate.ddl-auto=validate`; Flyway owns schema evolution.
- Verify Flyway's PostgreSQL transactional advisory-lock mode is enabled. Do not fall back to session-level locks through the pooled endpoint.
- Keep all SQL schema names explicit or use transaction-local `SET LOCAL`; never depend on session-persistent `search_path` across pooled requests.
- If division RLS is implemented, set trusted actor/division context transaction-locally after authentication and within the same transaction as the query. A browser-supplied division value is not authorization.

## Required runtime tests

| ID | Test | PASS condition |
|---|---|---|
| NR-01 | Clean startup with direct Flyway URL + pooled runtime URL | Flyway applies all migrations; JPA validates; application health is UP. |
| NR-02 | Restart on already migrated branch | No checksum drift or duplicate schema creation; startup remains idempotent. |
| NR-03 | Hikari connection lifecycle | Pool recovers after idle/suspend/resume; validation/reconnect behavior is observable and bounded. |
| NR-04 | Pessimistic row lock | Two concurrent requests for the same transaction-sequence row serialize correctly; no duplicate sequence. |
| NR-05 | Transactional advisory lock, if used by Flyway | Migration locking works without session-level locks through transaction pooler. |
| NR-06 | Session-state negative tests | Persistent SET, LISTEN/NOTIFY and session-level advisory-lock assumptions are absent from runtime pooler path or routed to direct connection where justified. |
| NR-07 | Transaction-local actor/division context | Context is present within transaction and absent after commit/rollback; no cross-request leakage under pool reuse. |
| NR-08 | Concurrent accounting transactions | Balanced journal creation and source sequence allocation remain correct under contention; retries do not duplicate events. |
| NR-09 | Compute restart/recovery | Application detects stale connections and recovers without corrupting an in-flight transaction; retry is idempotent. |
| NR-10 | Backup/restore | Direct connection backup and restore produce a verifiable checksum and clean application restart. |

## External documentation

- Neon connection pooling (last updated 2026-12-22): https://neon.com/docs/connect/connection-pooling
- Spring Boot 4.1 common application properties (`spring.flyway.url`, `spring.flyway.user`): https://docs.spring.io/spring-boot/4.1/appendix/application-properties/index.html
- Spring Boot database initialization and dedicated Flyway datasource: https://docs.spring.io/spring-boot/how-to/data-initialization.html
- Spring Boot SQL datasource/Hikari behavior: https://docs.spring.io/spring-boot/reference/data/sql.html

## Acceptance boundary

No application-level compatibility PASS is claimed until the exact Balaka source commit is built and started against a disposable Neon branch using the configuration split above, and all applicable tests pass. SQL DDL acceptance alone is not enough. No production DB, Odoo ledger, tax filing, stock posting or production migration is involved.
