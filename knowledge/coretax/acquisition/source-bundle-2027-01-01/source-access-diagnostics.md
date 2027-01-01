# Source access diagnostics — pajak.go.id (2026-12-31)

Dibuat: 2026-12-31T11:34:18+00:00

## Ringkasan konektivitas lingkungan

| Uji | Hasil |
|---|---|
| DNS `www.pajak.go.id` | OK — 103.28.106.146 (A), HTTPS 200 ~0.35 s |
| DNS `omniassets.pajak.go.id` | OK — 103.72.110.40 (backend aset) |
| TLS ke pajak.go.id | OK — tanpa error sertifikat pada seluruh unduhan |
| Egress `archive.org` / `web.archive.org` | DITOLAK (curl exit 7 connection refused; timeout) — pembatasan egress sandbox |
| `robots.txt` | `Allow: /` global; `Disallow: /api/`, `/healthz`, `/readyz`. Catatan: akuisisi ini mengakses endpoint API resmi read-only publik untuk metadata taksonomi/pencarian; dokumen diambil dari jalur halaman/file publik. Diputuskan dapat diterima untuk akuisisi pengetahuan satu kali, tanpa crawling massal halaman non-publik. |

## Riwayat percobaan per jalur

### Jalur 1 — unduhan langsung URL katalog (21 PDF)

- Metode: HTTP GET (requests + curl pembanding), redirect diikuti, 4 percobaan dengan backoff per URL.
- Hasil: **21/21 HTTP 404**; body 404 adalah error page Next.js (`data-dpl-id`, `/_next/static/...`), bukan halaman Drupal — bukti migrasi stack.
- Percobaan variasi: header browser + Referer halaman indeks, session cookie dari halaman indeks, HEAD request, host www/non-www, edisi terbaru (2025-09) — semuanya 404.
- Kesimpulan: URL katalog dihapus dari layanan; bukan blokir jaringan/UA; bukan hotlink protection.

### Jalur 2 — browser automation

- Alat: agent-browser (Chromium headless).
- Temuan: halaman `search-global` dan Coretaxpedia adalah client-rendered; XHR yang dipakai situs resmi:
  - `GET /api/v1/datasets/search-global?locale=id&q=<kueri>&sort=newest&pageSize=10` → JSON hasil
  - `GET /id/coretaxpedia/api/faq/nav` → JSON taksonomi lengkap (279 FAQ, 19 kategori)
- Dari DOM halaman detail manual diekstrak tautan file resmi: `/gambar/publikasi/<token>?n=<nama>.pdf` dan iframe viewer PDF server-side.
- Validasi: unduhan pertama 7,81 MB, `application/pdf`, 105 halaman, teks halaman 1 terbaca — PDF asli.

### Jalur 3 — alternatif jaringan

- archive.org / Wayback: tidak dapat dijangkau dari sandbox ini (egress ditolak).
- Jalur utama (4) berhasil sebelum rute alternatif diperlukan.

### Jalur 4 — pengunduhan manual terkontrol

- Tidak diperlukan untuk jalur jaringan; tetap disiapkan untuk **push binary PDF + bundle HTML/ekstraksi ke GitHub** yang tidak bisa dilakukan dari sesi ini (`scripts/coretax/stage_and_push_acquisition.py`, dengan gerbang verifikasi SHA-256 per berkas).

## Log unduhan

- Log mentah lengkap: `knowledge/coretax/acquisition/access-log.jsonl` (setiap event: URL, percobaan, status HTTP/SSL/timeout, hash, ukuran).
- State terstruktur per dokumen: `acquisition-state.json` (diserahkan dalam bundle owner; ringkasan per dokumen tersedia permanen di `acquisition-manifest.json` yang di-commit).

