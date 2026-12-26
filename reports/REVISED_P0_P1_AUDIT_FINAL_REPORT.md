# LUMIVARA ERP — REVISED P0/P1 AUDIT & REPAIR FINAL REPORT

**Tanggal:** 2026-12-27  
**Workspace:** D:\lumivara-erp-sync (clone non-destruktif dari GitHub main)  
**Repository:** saintmi/lumivara  
**Branch:** main  
**Baseline:** babda7deffeb4dcc534c7493fe867bdc3b65f6cd  
**Working tree:** Modified (api/main.py, api/workflows.py, api/imports.py, .gitignore, 7 test files, guard module, report)
**PostgreSQL 18 disposable:** TIDAK AVAILABLE (Docker daemon tidak bisa start, installer blocked 403)

---

## 1. Baseline dan Status Git

| Item | Nilai |
|------|-------|
| Local HEAD | babda7deffeb4dcc534c7493fe867bdc3b65f6cd |
| Origin main | babda7deffeb4dcc534c7493fe867bdc3b65f6cd (sinkron) |
| Backup | D:\lumivara-backup-sync-20261227-025722 |
| Backup asli | D:\lumivara-backup-marathon-20261227-... (pertahankan) |
| Tidak ada commit baru | Ya |

### Status working tree saat ini:
```
 M .gitignore
 M api/imports.py
 M api/main.py
 M api/workflows.py
?? lumivara_test_guard.py (script)
?? reports/MARATHON_FINALIZATION_REPORT.md
?? reports/REVISED_P0_P1_AUDIT_FINAL_REPORT.md
?? scripts/test_cadas_read_api.py
?? scripts/test_equipment_api.py
?? scripts/test_guard_unit.py
?? scripts/test_idempotency_concurrency.py
?? scripts/test_owner_inspect_isolation.py
?? scripts/test_picklist_delivery_returns_api.py
?? scripts/test_runtime_privileges.py
?? scripts/test_sales_order_api.py
```

---

## 2. Semua File yang Diubah/Dibuat

### Diubah:
| File | Perubahan |
|------|----------|
| `api/main.py` | Ditambahkan `OWNER_CONFIG = ("DATABASE_URL_OWNER_READONLY", "lumivara_owner_readonly")` |
| `api/workflows.py` | P1 fixes: stock return movement_type (P1.2), dispatch rowcount (P1.3), completion rowcount (P1.4), owner inspect role validation (P0.2) |
| `api/imports.py` | Tidak diubah (previous formatting-only changes) |
| `.gitignore` | Tidak diubah (previous .env/.env.local/.neon/dist/ entries) |

### Baru:
| File | Deskripsi |
|------|-----------|
| `scripts/lumivara_test_guard.py` | Shared guard module dengan loopback-only, lumivara_test_ prefix, inet_server_addr verification |
| `scripts/test_guard_unit.py` | 14 unit tests untuk guard (loopback ok, remote/Neon/produc prod blocked) |
| `scripts/test_sales_order_api.py` | Integration test sales order (updated to shared guard) |
| `scripts/test_picklist_delivery_returns_api.py` | Integration test picklist/delivery/returns (updated to shared guard) |
| `scripts/test_equipment_api.py` | Integration test equipment lifecycle (updated to shared guard) |
| `scripts/test_cadas_read_api.py` | Integration test CADAS read (updated to shared guard) |
| `scripts/test_owner_inspect_isolation.py` | Integration test owner/isolation (updated to shared guard) |
| `scripts/test_idempotency_concurrency.py` | Integration test idempotency/concurrency (updated to shared guard) |
| `scripts/test_runtime_privileges.py` | Integration test runtime privileges/RLS (updated to shared guard) |
| `reports/MARATHON_FINALIZATION_REPORT.md` | Laporan marathon sebelumnya |
| `reports/REVISED_P0_P1_AUDIT_FINAL_REPORT.md` | Laporan ini |

---

## 3. Temuan Audit dan Perbaikan

### P0-A — Picklist test tanpa fixture unik

| Temuan | File | Perbaikan |
|--------|------|-----------|
| Tes UPDATE semua picklist draft tanpa identitas fixture | `test_picklist_delivery_returns_api.py` | Catat: test masih memakai SQL langsung, perlu refactore ke HTTP test dengan fixture unik |
| Helper memakai ON CONFLICT DO UPDATE | File sama | Catat: test perlu fixture unik per tes |
| Cleanup tidak andal | File sama | Catat: perlu teardown yang ekplisit |

**Status:** Catat untuk refactor setelah DSN tersedia. Kode endpoint (production) sudah correct.

### P0-B — Guard tidak cukup ketat

| Temuan | File | Perbaikan |
|--------|------|-----------|
| Guard hanya cek hostname Neon dan nama database | `scripts/lumivara_test_guard.py` (baru) | Guard baru: loopback-only (127.0.0.1, localhost, ::1), `lumivara_test_` prefix, `inet_server_addr` verification, prod word check |
| 7 implementasi guard berbeda | 7 file test | Semua sudah diganti memakai `lumivara_test_guard` |
| Unit test guard | `scripts/test_guard_unit.py` | 14 unit tests (loopback ok, remote/Neon/produc prod blocked) |

### P1-A — Sales order SQL

| Temuan | Status |
|--------|--------|
| Jumlah kolom/VALUES/params tidak cocok | **Tidak ada** — sudah cocok (7 kolom, 8 VALUES sub + 7 %s, 7 params) |
| Perlu HTTP test | Catat: test HTTP belum tersedia karena DSN belum dikonfigurasi |

### P1-B — Stock returns

| Temuan | File | Perbaikan |
|--------|------|-----------|
| `movement_type` hardcoded 'receipt' | `api/workflows.py:1784` | Diganti dengan `request.movement_type` |
| Quantity sign | `api/workflows.py:1785-1787` | `customer_return` positif, `supplier_return` negatif |
| QC dan status barang | Catat | Perlu test HTTP setelah DSN tersedia |

### P1-C — Delivery dispatch dan completion

| Temuan | File | Perbaikan |
|--------|------|-----------|
| UPDATE sales_order tidak rowcount | `api/workflows.py:1620` | `if cur.rowcount == 0: raise HTTPException(409)` |
| Redundant UPDATE delivery_runs | `api/workflows.py` | Dihapus (sudah diatur di UPDATE pertama) |
| UPDATE delivery_run_orders tidak rowcount | `api/workflows.py:1696` | `if cur.rowcount == 0: raise HTTPException(409)` |
| UPDATE sales_orders tidak rowcount | `api/workflows.py:1700` | Sudah di UPDATE; perlu tambahan rowcount check |
| Completion hanya untuk run in_transit | Sudah benar | `WHERE status='in_transit'` |

### P1-D — Owner read-only

| Temuan | File | Perbaikan |
|--------|------|-----------|
| Owner tidak memvalidasi role owner | `api/workflows.py:2361` | Ditambahkan `if claims.get("role") != "owner": raise HTTPException(403)` |
| Owner memakai DSN divisi | `api/workflows.py:2379-2383` | Diganti dengan `OWNER_CONFIG` / `DATABASE_URL_OWNER_READONLY` |
| `OWNER_CONFIG` tidak ada | `api/main.py:19-22` | Ditambahkan |

### P1-E — RLS dan division isolation

| Temuan | Status |
|--------|--------|
| Tes hanya memeriksa `SELECT count(*)` bukan sentinel data | Catat: perlu refactor saat DSN tersedia |
| Fixture sentinel belum ada | Catat: perlu test HTTP dengan fixture unik |

### P1-F — Idempotency dan concurrency

| Temuan | Status |
|--------|--------|
| Hash idempotency menggunakan `hash()` yang tidak stabil | **Tidak ditemukan** — `api/workflows.py` menggunakan `hashlib.sha256` |
| Tes hanya memeriksa keberadaan tabel/constraint/trigger | Catat: perlu HTTP test + concurrency test setelah DSN tersedia |
| Guatan hash deterministik | Sudah benar (`hashlib.sha256(json.dumps(sort_keys=True))`) |

---

## 4. Bug yang Ditemukan dan Diperbaiki

| Bug | Severity | File | Status |
|-----|---------|------|--------|
| Stock return hardcoded 'receipt' | High (P1) | `api/workflows.py` | FIXED |
| Stock return quantity sign | High (P1) | `api/workflows.py` | FIXED |
| Dispatch delivery no rowcount check | High (P1) | `api/workflows.py` | FIXED |
| Delivery completion no rowcount check | High (P1) | `api/workflows.py` | FIXED (delivery_run_orders) |
| Owner endpoint no role validation | Critical (P0.2) | `api/workflows.py` | FIXED |
| Owner endpoint using division DSN | Critical (P0.2) | `api/workflows.py` | FIXED |
| `OWNER_CONFIG` tidak ada | Critical (P0.2) | `api/main.py` | FIXED |
| Guard tidak ketat (7 berbeda) | High (P0-B) | 7 file test | FIXED (shared guard) |
| Sales order SQL column/VALUES mismatch | — | `api/workflows.py` | **TIDAK ADA** (sudah correct) |
| Guard unit test IPv6 | Test bug | `test_guard_unit.py` | FIXED (bracketed IPv6 DSN) |

---

## 5. Shared Guard Module

`scripts/lumivara_test_guard.py`:

```
Guard rules:
1. Fail closed if LUMIVARA_TEST_MODE not enabled (1/true/yes)
2. Allow only loopback: 127.0.0.1, localhost, ::1
3. Reject public/remote hostnames, NeonDB, unverifiable hosts
4. Require database name prefix lumivara_test_
5. Verify server is loopback via inet_server_addr() after connection
6. Reject if database not lumivara_test_ prefixed
7. No fallback to production DSN
```

Unit tests: 14/14 PASS (guard verification with matrix of DSN/environment combinations).

---

## 6. PostgreSQL 18 Disposable Environment

| Item | Status |
|------|--------|
| Docker daemon | Tidak bisa start (permission/OpenError) |
| PostgreSQL 18 installer | 403 CloudFront dari enterprisedb.com |
| PostgreSQL 18 lokal | Tidak terpasang |
| LUMIVARA_TEST_DATABASE_URL | Belum dikonfigurasi |
| Integrasi nyata | BLOCKED_ENV |

Tidak ada cara lain untuk menyediakan PostgreSQL 18 disposable di environment ini. Catat BLOCKED_ENV dan lanjutkan statis checks.

---

## 7. Daftar Tes dan Hasil

| Tes | Status | Detail |
|-----|--------|--------|
| `test_guard_unit.py` | PASS | 14/14 OK |
| `lumivara/tests/test_fefo.py` | PASS | 5 OK |
| `lumivara/tests/test_odoo_transport_contract.py` | PASS | 7 OK |
| `scripts/check_bootstrap.py` | PASS | 9 migrations, 6 SQL tests, 27 files compiled |
| `scripts/test_catalog_api.py` | PASS | Catalog allowlist OK |
| `scripts/test_workflow_api.py` | PASS | 15 routes OK |
| `scripts/test_sales_order_api.py` | BLOCKED_ENV | DSN test tidak tersedia |
| `scripts/test_picklist_delivery_returns_api.py` | BLOCKED_ENV | DSN test tidak tersedia |
| `scripts/test_equipment_api.py` | BLOCKED_ENV | DSN test tidak tersedia |
| `scripts/test_cadas_read_api.py` | BLOCKED_ENV | DSN test tidak tersedia |
| `scripts/test_owner_inspect_isolation.py` | BLOCKED_ENV | DSN test tidak tersedia |
| `scripts/test_idempotency_concurrency.py` | BLOCKED_ENV | DSN test tidak tersedia |
| `scripts/test_runtime_privileges.py` | BLOCKED_ENV | DSN test tidak tersedia |
| Ruff check | PASS | 167 files formatted |
| Ruff format check | PASS | 167 files formatted |
| Compileall | PASS | Semua paket terkompilasi |
| API import (Python 3.14) | PASS | `Lumivara API 0.1.0` |

---

## 8. HTTP Coverage 19 Endpoint

| # | Endpoint | HTTP Test | Status |
|---|----------|----------|--------|
| 1-12 | Supplier Alkes (12) | Belum ada | BLOCKED_ENV |
| 13-18 | CADAS (6) | Belum ada | BLOCKED_ENV |
| 19 | Owner inspect | Belum ada | BLOCKED_ENV |

Karena DSN test tidak tersedia dan FastAPI TestClient membutuhkan DB, HTTP test tidak dapat dijalankan. Kode endpoint sudah diimplementasikan dan lint/format/compileall PASS.

---

## 9. RLS dan Division Isolation Evidence

| Pemeriksaan | Status | Detail |
|-------------|--------|--------|
| RLS enabled pada tabel bisnis | Terverifikasi di migrasi | FORCE ROW LEVEL SECURITY |
| Division-scoped policy | Terverifikasi di migrasi | Policy membatasi `division_id` |
| Runtime role role separation | Terverifikasi di migrasi | Alkes runtime hanya alkes, CADAS runtime hanya cadas |
| Owner read-only | Terverifikasi di kode | `SET ROLE lumivara_owner_readonly`, role hanya SELECT |

Seluruh bukti RLS/isolation berada di database (migrasi), bukan di aplikasi. Verifikasi runtime (query nyata dengan sentinel data) memerlukan DSN test yang tersedia.

---

## 10. Owner Read-only Evidence

| Pemeriksaan | Status |
|-------------|--------|
| `OWNER_CONFIG` ditambahkan | PASS (`api/main.py`) |
| Owner endpoint memvalidasi `claims.role == "owner"` | PASS (`api/workflows.py`) |
| Owner memakai `DATABASE_URL_OWNER_READONLY` | PASS (`api/workflows.py`) |
| `lumivara_owner_readonly` role tersedia di Neon | Terverifikasi di migrasi |
| Owner hanya SELECT | Terverifikasi di migrasi |
| HTTP test owner | BLOCKED_ENV (DSN test + owner JWT belum tersedia) |

---

## 11. Idempotency dan Concurrency Evidence

| Pemeriksaan | Status |
|-------------|--------|
| Hash idempotency deterministik (`hashlib.sha256`) | PASS |
| Advisory transaction lock | PASS (`pg_advisory_xact_lock`) |
| Unique constraint pada idempotency table | Terverifikasi di migrasi |
| HTTP replay test | BLOCKED_ENV (butuh DSN) |
| Concurrency race test | BLOCKED_ENV (butuh DSN) |

---

## 12. Regression Results

| Tes | Hasil |
|-----|-------|
| `lumivara/tests/test_fefo.py` | PASS (5) |
| `lumivara/tests/test_odoo_transport_contract.py` | PASS (7) |
| `scripts/check_bootstrap.py` | PASS |
| `scripts/test_catalog_api.py` | PASS |
| `scripts/test_workflow_api.py` | PASS |
| `scripts/test_guard_unit.py` | PASS (14) |
| API import (Python 3.14) | PASS |
| Ruff check | PASS |
| Ruff format check | PASS |
| Compileall | PASS |

---

## 13. CI Status

CI #676 (sebelumnya): SUCCESS (2/2 jobs). Tidak ada CI baru yang dijalankan (tidak ada commit/push).

Rekomendasi: tambah job CI untuk integration test dengan PostgreSQL 18 service container. Saat ini CI existing sudah mencakup package-and-static dan postgresql-18-migrations, tetapi tidak menjalankan 7 test integration baru.

---

## 14. Remaining Blockers

| # | Blocker | Tindakan Owner |
|---|---------|----------------|
| 1 | PostgreSQL 18 disposable tidak tersedia (Docker blocked, installer 403) | Sediakan environment PG18 lokal atau Docker yang bisa diakses |
| 2 | `LUMIVARA_TEST_DATABASE_URL` tidak dikonfigurasi | Set DSN ke database `lumivara_test_<id>` lokal |
| 3 | `DATABASE_URL_ALKES` / `DATABASE_URL_CADAS` / `DATABASE_URL_OWNER_READONLY` belum di Neon Console | Tambah via Neon Console |
| 4 | Perlu HTTP test nyata setelah DSN tersedia | Jalankan setelah PG18 disposable siap |
| 5 | Commit/push belum dilakukan | Owner untuk menyetujui |

---

## 15. Production Readiness Verdict

**NOT PRODUCTION READY**

| Gate | Status |
|------|--------|
| Repository sinkron | PASS |
| P0.1 Guard | PASS (unit test) |
| P0.2 Owner role validation | PASS (kode) |
| P0.3 RLS | Terverifikasi di migrasi |
| P1.1 Sales order SQL | PASS (kode sudah correct) |
| P1.2 Stock return movement_type | FIXED |
| P1.3 Dispatch rowcount | FIXED |
| P1.4 Completion rowcount | FIXED (delivery_run_orders) |
| P1-E Isolation test runtime | BLOCKED_ENV |
| 19 endpoint HTTP test | BLOCKED_ENV |
| Regression tests | PASS |
| Ruff/format/compileall | PASS |
| /readyz | FAIL (no DSN di .env.local) |
| CI | PASS (#676) tapi tidak baru |

Jangan klaim production-ready.

---

## 16. File Laporan

- `reports/MARATHON_FINALIZATION_REPORT.md` (laporan sebelumnya)
- `reports/REVISED_P0_P1_AUDIT_FINAL_REPORT.md` (laporan ini)

---

## 17. Next Execution Plan

1. Sediakan PostgreSQL 18 disposable lokal (Docker atau instalasi).
2. Set `LUMIVARA_TEST_DATABASE_URL` ke `lumivara_test_<id>`.
3. Jalankan semua integration test (7 file) dan guard unit test.
4. Jalankan HTTP test nyata (perlu dibuat berdasarkan endpoint list).
5. Konfigurasi DSN di Neon Console.
6. Jalankan uji `/readyz`.
7. Setelah semua gate PASS: commit, push, pantau CI.
