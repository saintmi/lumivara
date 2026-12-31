# Coretax DJP acquisition report — W1 (2026-12-31)

Base ROADMAP.md sha256 before update: fb7e58eb589e5e50f090c139ff317bc21155daf9342bb613b9105ff8281a8cf1
Dibuat: 2026-12-31T11:34:18+00:00

## A. Executive Summary

| Metrik | Nilai |
|---|---:|
| Target PDF (katalog) | 21 |
| PDF katalog berhasil diarsipkan | 19 / 21 |
| PDF katalog gagal | 2 |
| PDF tambahan hasil penemuan (discovered, di luar katalog) | 2 |
| Target HTML FAQ (seed sebelumnya) | 30 |
| Target HTML FAQ (indeks resmi terkini) | 279 |
| HTML FAQ berhasil diarsipkan | 279 |
| HTML FAQ gagal | 0 |
| Total byte dokumen asli (termasuk snapshot indeks) | 209869813 (200.1 MB) |
|  - PDF asli | 169886423 (162.0 MB) |
|  - HTML asli | 39859248 (38.0 MB) |
| Status keseluruhan W1 | **PARTIAL — mayoritas tercapai; 2 PDF katalog tidak ditemukan pada CMS resmi saat ini** |

Rincian penting:

- Seluruh 21 URL katalog lama (`pajak.go.id/sites/default/files/...`) terbukti mati (HTTP 404) setelah migrasi situs DJP ke stack Next.js/Vercel — dibuktikan dengan log percobaan per URL.
- PDF kini diperoleh dari infrastruktur resmi terkini DJP (API pencarian resmi + halaman detail edukasi + endpoint file resmi), dengan judul edisi terbaru dari DJP (beberapa berlabel 2026).
- Seluruh PDF yang diarsipkan lolos: magic bytes `%PDF-`, ukuran > 0, tipe MIME `application/pdf`, jumlah halaman terbaca (pypdf), dan verifikasi ambil-ulang SHA-256 (21/21 MATCH).
- FAQ: indeks resmi (`/id/coretaxpedia/api/faq/nav`) memuat 279 artikel, bukan hanya 30 seed; seluruhnya diarsipkan. 30 seed semuanya cocok dengan slug resmi saat ini.
- **Keterbatasan penulisan file besar:** lingkungan eksekusi hanya memiliki akses tulis GitHub melalui API konten berbasis teks dengan batas payload per panggilan. Artefak inti (manifest, checksums, laporan, diagnostik, CSV, log, skrip) di-commit langsung ke `main` dari sesi ini. PDF biner (163 MB) tidak dapat lewat jalur tersebut tanpa risiko korupsi byte, dan raw HTML (39 MB, 280 berkas) + ekstraksi (4 MB) + ROADMAP (911 KB) melebihi payload per panggilan. Seluruhnya diserahkan ke owner dengan script staging terverifikasi (`scripts/coretax/stage_and_push_acquisition.py`) yang memverifikasi SHA-256 setiap berkas terhadap `checksums.sha256` sebelum staging, lalu commit dan push tanpa force. `repo_availability` pada manifest mencatat status per dokumen.

## B. Hasil per dokumen

### PDF (manual resmi)

| ID | Judul (edisi resmi saat ini) | Status | Ukuran | SHA-256 | Hal | Verifikasi | Lokasi |
|---|---|---|---:|---|---:|---|---|
| DJP-MANUAL-001 | Buku Manual Coretax 2024 - Pendaftaran WP Orang Pribadi 20261230 | ARCHIVED_VERIFIED | 6430531 | `b9e2648d3d42489b…` | 26 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-001-pendaftaran-wajib-pajak-orang-pribadi.pdf` |
| DJP-MANUAL-002 | Buku Manual Coretax 2026 - Pendaftaran WP Badan 20260802 | ARCHIVED_VERIFIED | 4757330 | `7b9f6d8828472f6f…` | 25 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-002-pendaftaran-wajib-pajak-badan.pdf` |
| DJP-MANUAL-003 | Buku Manual Coretax 2024 - Permohonan Pengukuhan Pengusaha Kena Pajak (PKP) 20261209 | ARCHIVED_VERIFIED | 7104345 | `8534dd3004c8e987…` | 17 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-003-pengukuhan-pengusaha-kena-pajak.pdf` |
| DJP-MANUAL-004 | Buku Manual Coretax 2024 - Pencabutan Pengukuhan Pengusaha Kena Pajak (PKP) 20260827 | ARCHIVED_VERIFIED | 2459698 | `6667de01d8c42fe7…` | 12 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-004-pencabutan-pengusaha-kena-pajak.pdf` |
| DJP-MANUAL-005 | Buku Manual Coretax 2024 - Pendaftaran Obyek PBB P5L 20260723 | ARCHIVED_VERIFIED | 5935586 | `8423f6669784fa45…` | 18 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-005-pendaftaran-objek-pajak-bumi-dan-bangunan-p5l.pdf` |
| DJP-MANUAL-006 | Buku Manual Coretax 2026 - Penetapan Pemungut Bea Meterai 20260813 | ARCHIVED_VERIFIED | 2253769 | `069012be3a569a4a…` | 20 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-006-penetapan-pemungut-bea-meterai.pdf` |
| DJP-MANUAL-007 | Buku Manual Coretax 2024 - Pendaftaran WP PMSE 20261230 | ARCHIVED_VERIFIED | 1708633 | `8841f1ed7d5140c0…` | 23 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-007-pendaftaran-wajib-pajak-perdagangan-melalui-sistem-elektronik.pdf` |
| DJP-MANUAL-008 | Buku Manual Coretax 2026 - Perubahan Data Wajib Pajak 20260818 | ARCHIVED_VERIFIED | 5821720 | `7aca43c6dfd3a425…` | 33 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-008-perubahan-data-wajib-pajak.pdf` |
| DJP-MANUAL-009 | Buku Manual Coretax 2024 - Perubahan Status Wajib Pajak 20261230 | ARCHIVED_VERIFIED | 9879447 | `a86a2b002aabf6e8…` | 40 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-009-perubahan-status-wajib-pajak.pdf` |
| DJP-MANUAL-010 | 9. Buku Manual Coretax 2024 - Penghapusan NPWP | ARCHIVED_VERIFIED | 2688535 | `5966d3d029293a87…` | 19 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-010-penghapusan-npwp.pdf` |
| DJP-MANUAL-012 | Buku Panduan Pelaporan SPT Masa PPN 20260808 | ARCHIVED_VERIFIED | 7763682 | `dc2d9c5129e67d76…` | 220 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-012-pelaporan-spt-masa-ppn.pdf` |
| DJP-MANUAL-013 | 3. Buku Manual Coretax 2024 - 12 Seri SPT Masa Unifikasi | ARCHIVED_VERIFIED | 7376470 | `8d5af43d2574a903…` | 76 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-013-pelaporan-spt-masa-unifikasi.pdf` |
| DJP-MANUAL-014 | Buku Manual Coretax 2024 - Pelaporan SPT Tahunan PPh OP | ARCHIVED_VERIFIED | 7812055 | `a59c26a1f7c6b209…` | 105 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-014-pelaporan-spt-tahunan-pph-orang-pribadi.pdf` |
| DJP-MANUAL-015 | 4. Buku Manual Coretax 2024 - 17 Seri Pembayaran FA20241129 | ARCHIVED_VERIFIED | 7864664 | `599579190db3da8d…` | 49 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-015-pembayaran.pdf` |
| DJP-MANUAL-016 | Buku Manual Coretax 2024 - Layanan Wajib Pajak 20260930 | ARCHIVED_VERIFIED | 12316511 | `de045e83b330ba80…` | 47 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-016-layanan-wajib-pajak.pdf` |
| DJP-MANUAL-017 | Panduan Coretax - Pemberitahuan Penggunaan Norma Penghitungan Penghasilan Neto (NPPN) - 20261204 | ARCHIVED_VERIFIED | 4518854 | `aec672ca2a91a3ab…` | 41 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-017-pemberitahuan-penggunaan-norma-penghitungan-penghasilan-neto.pdf` |
| DJP-MANUAL-018 | Cara Lapor Realisasi Investasi pada Aplikasi Coretax | ARCHIVED_VERIFIED | 11019187 | `072706419e8a8916…` | 24 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-018-lapor-realisasi-investasi.pdf` |
| DJP-MANUAL-019 | Buku Panduan Coretax bagi Instansi Pemerintah 20250528 | ARCHIVED_VERIFIED | 23493981 | `ac424b85af22fa98…` | 295 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-019-wajib-pajak-instansi-pemerintah.pdf` |
| DJP-MANUAL-020 | Buku Panduan Coretax bagi Wajib Pajak Badan Migas | ARCHIVED_VERIFIED | 29937986 | `01be92f92461bf48…` | 220 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-020-wajib-pajak-di-sektor-migas.pdf` |
| DJP-MANUAL-D01 | Buku Manual Coretax 2026 - Seri Taxpayer Account Management (TAM) 20260731 | BLOCKED_ACCESS | 0 | `-` | - | - | - (halaman detail hidup, endpoint file resmi 404 JSON `File not found`) |
| DJP-MANUAL-D02 | Buku Manual Coretax 2024 - Permintaan Kode Otorisasi DJP atau Sertifikat Digital 20261230 | ARCHIVED_VERIFIED | 6395337 | `2e6c4a1c0c118373…` | 15 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-D02-permintaan-kode-otorisasi-djp-atau-sertifikat-digital-discovered.pdf` |
| DJP-MANUAL-D03 | Buku Manual Coretax 2024 - 3 Pendaftaran WP Instansi Pemerintah | ARCHIVED_VERIFIED | 2348102 | `aebe9077bf3b4295…` | 21 | MATCH | `knowledge/coretax/raw/djp-manuals/DJP-MANUAL-D03-pendaftaran-wp-instansi-pemerintah-seri-3-discovered.pdf` |
| DJP-MANUAL-011 | Bukti potong PPh (Seri Bukti Potong PPh) | NOT_ACQUIRED | - | - | - | - | - |
| DJP-MANUAL-021 | Wajib pajak lembaga keuangan (User Guide CORETAX Portal Lembaga Keuangan) | NOT_ACQUIRED | - | - | - | - | - |

### HTML (Coretaxpedia FAQ)

Seluruh 279 artikel: 279 ARCHIVED_VERIFIED, 0 gagal.

Ringkasan per kategori (dari taksonomi resmi):

- PELAPORAN SPT: 88 artikel
- LAIN-LAIN: 87 artikel
- REGISTRASI: 63 artikel
- PEMBAYARAN: 31 artikel
- LAYANAN PERPAJAKAN: 8 artikel
- BERKAS DIGITAL: 2 artikel

## C. Diagnosis teknis

### Jalur akuisisi yang dicoba

| # | Jalur | Hasil | Bukti |
|---|---|---|---|
| 1 | HTTP GET langsung ke 21 URL katalog (`/sites/default/files/...`) | **GAGAL — HTTP 404 untuk 21/21** (bukan masalah jaringan) | `access-log.jsonl` event `http_error` status=404 per URL; body 404 adalah halaman error Next.js (`__next_error__`, aset `/_next/static/...`) |
| 2 | Browser automation (agent-browser/Chromium) membuka situs resmi | **BERHASIL — membuka jalur baru** | Halaman detail manual dirender; tautan PDF `/gambar/publikasi/<token>?n=<nama>.pdf` diekstrak dari DOM; unduhan langsung menghasilkan PDF valid 7,8 MB/105 halaman |
| 3 | Alternatif jaringan/arsip (archive.org/Wayback) | **TIDAK TERSEDIA di lingkungan ini** — koneksi ke `archive.org` ditolak oleh egress sandbox | curl exit=7 (connection refused), timeout 124 |
| 4 | API resmi terkini (temuan jalur 2) | **BERHASIL — jalur utama akuisisi** | `GET /api/v1/datasets/search-global` (200 JSON), `GET /id/coretaxpedia/api/faq/nav` (200 JSON, 279 artikel), halaman detail server-rendered |

### Temuan kunci

1. **Sumber DJP tidak sedang mati.** Semua halaman HTML inti merespons 200 dalam <1 s dari lingkungan ini. Kegagalan historis (GitHub Actions timeout, DNS gagal di lingkungan lain) adalah masalah jaringan lingkungan, bukan sumber.
2. **URL katalog sudah usang.** Situs DJP bermigrasi ke Next.js (indikator: header `data-dpl-id`, chunk `/_next/static/...`). Jalur file Drupal lama tidak lagi dilayani; halaman indeks resmi `buku-panduan-coretax-djp` masih menautkan URL lama yang mati (stale content di CMS).
3. **Lokasi resmi baru PDF manual:** halaman `/id/edukasi-pajak/sumber-belajar-pajak/<slug>` menyertakan tautan file token; judul di CMS terbaru (beberapa sudah edisi 'Coretax 2026').
4. **2 manual katalog hilang dari CMS baru:** 'Seri Bukti Potong PPh' dan 'User Guide CORETAX Portal Lembaga Keuangan' tidak memiliki padanan pada API pencarian resmi; tidak ada substitusi diam-diam.
5. **FAQ resmi jauh lebih besar dari seed:** 279 artikel aktif pada taksonomi resmi (19 kategori).

### Klasifikasi kendala

- Jaringan/runner: **bukan penyebab** pada lingkungan ini (egress ke pajak.go.id sehat).
- Sumber DJP: sebagian — URL lama dihapus saat migrasi (404); konten indeks masih menautkan URL mati.
- Collector lama (`collect_official_sources.py`): tidak salah URL, tetapi mengandalkan URL katalog lama; perlu pembaruan rute ke API resmi terkini (lihat rekomendasi).
- Autentikasi/pembatasan: tidak ditemukan (tanpa login, tanpa CAPTCHA, tanpa rate-limit yang mengganggu).

## D. Daftar blocker

| ID | Deskripsi | Dampak | Bukti | Prioritas | Solusi disarankan | Ketergantungan | Status |
|---|---|---|---|---|---|---|---|
| B-01 | PDF biner, raw HTML, berkas ekstraksi, dan pembaruan ROADMAP belum dapat di-commit dari sesi ini (API tulis berbasis teks dengan batas payload; binary akan rusak melalui encoding string) | Byte asli tervalidasi tersimpan di workspace + diserahkan ke owner; repo belum memuat biner | Manifest field `repo_availability=PENDING_OWNER_PUSH_VIA_VERIFIED_SCRIPT` | **TINGGI** | Jalankan `scripts/coretax/stage_and_push_acquisition.py --bundle <bundle> --repo <checkout> --push` (verifikasi SHA-256 per berkas sebelum staging; tanpa force push) | Checkout git + bundle dari owner | OPEN |
| B-02 | DJP-MANUAL-011 'Seri Bukti Potong PPh' tidak ada di CMS resmi saat ini | W1 kurang 1 manual katalog; topik bukti potong tetap tercakup oleh FAQ (e.g. 'Jenis-jenis bukti potong', panduan e-Bupot) | Pencarian API resmi tanpa hasil padanan; URL katalog 404 | SEDANG | Konfirmasi ke DJP/owner apakah manual digantikan panduan e-Bupot 21/26 & 2126 (ditemukan di CMS, bisa diadopsi sebagai dokumen pengganti dengan persetujuan owner) | Keputusan owner | OPEN |
| B-03 | DJP-MANUAL-021 'User Guide CORETAX Portal Lembaga Keuangan' tidak ada di CMS resmi saat ini | W1 kurang 1 manual katalog untuk segmen lembaga keuangan | Pencarian API resmi 'Portal Lembaga Keuangan'/'User Guide CORETAX' tanpa hasil padanan | SEDANG | Cek portal khusus lembaga keuangan / konfirmasi ke DJP; atau adopsi dokumen segmen terkait setelah persetujuan owner | Keputusan owner | OPEN |
| B-04 | Halaman indeks resmi `buku-panduan-coretax-djp` masih menautkan 21 URL mati | Risiko bagi pengguna/pemangkasan otomatis lain yang memercayai tautan indeks | Bukti href lama pada HTML indeks + log 404 | RENDAH | Laporkan ke DJP (kontak resmi); katalog Lumivara sudah memakai rute baru | - | OPEN |
| B-05 | Wayback/archive.org tidak dapat dijangkau dari sandbox ini (egress dibatasi) | Alternatif pemulihan byte historis tidak tersedia di lingkungan ini | curl exit=7 / timeout | RENDAH | Jika diperlukan byte versi lama, jalankan dari mesin owner | Lingkungan owner | OPEN |

## E. Kualitas dokumen

- PDF dibaca penuh (pypdf + PyMuPDF): 21 dokumen.
- Halaman terdeteksi scan/tanpa teks (perlu OCR/review): 4.
- Halaman dengan indikasi tabel (flag `TABLE_REVIEW`, tata letak perlu review pada W2): 265.
- Total halaman terekstrak: 1346 (tercatat di `extracted/manuals/extraction-register.json`).
- HTML gagal diparse: 0 dari 279 (semua lolos validasi judul + doctype; konten Q&A terverifikasi server-rendered).
- Duplikat: nama file unik per source_id; slug FAQ unik menurut taksonomi resmi; tidak ada duplikat byte (dua FAQ seed lama ber-URL berbeda tetap diperlakukan sebagai artikel berbeda sesuai taksonomi).
- Perlu pemeriksaan lanjutan: halaman ber-flag `SCANNED_OR_EMPTY_TEXT`/`TABLE_REVIEW` (lihat register ekstraksi); 2 manual katalog yang hilang (B-02, B-03).

## F. Rekomendasi tahap berikutnya

- **W1 (sisa):** owner push PDF biner + raw HTML + ekstraksi ke repo (B-01); putuskan substitusi/manual pengganti untuk B-02/B-03; opsional simpan snapshot byte versi lama via Wayback dari mesin owner untuk histori.
- **W2 (ekstraksi & normalisasi):** sudah diawali di sesi ini (teks per halaman + register flag; ekstraksi FAQ verbatim). Lanjutkan: pemetaan halaman-cetak ke halaman fisik, OCR untuk halaman ber-flag, regenerasi snapshot 30 FAQ pertama dari raw HTML, normalisasi tanggal & nomor regulasi.
- **W3 (chunking & metadata RAG):** chunk per bagian FAQ (pertanyaan/jawab) dan per halaman/section manual; metadata: document_id, halaman fisik/cetak, kategori, tanggal resmi, SHA-256 sumber, URL.
- **W4 (evaluasi retrieval):** gunakan benchmark 300-query yang ada; target sumber diarahkan ke document_id/halaman dari manifest ini.
- **W5 (jawaban & validasi ahli):** jawaban gold per kasus; validasi praktisi pajak sebelum klaim apa pun.
- **Batas tetap:** tidak ada ingestion produksi, tidak ada perubahan DB produksi, tidak ada branch baru. Dokumen resmi lebih penting daripada jumlah snapshot; integritas sumber (SHA-256 + byte asli) adalah gerbang W1.
