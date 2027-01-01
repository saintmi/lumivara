# Coretax PDF compression validation — 2027-01-01

## Input and output

- Owner-supplied compressed archive: `pdf24_compressed.zip`
- Archive SHA-256: `9c6ed11dd1d8cbf3d8dcbf6cf7fb02ece7bd2d72f54cf92c2c73c9dd54783033`
- ZIP integrity test: PASS; 22 PDF entries; no corrupt ZIP member detected.
- Source originals: `lumivara-coretax-w1-full-archive.zip`
- Original PDF total: 182,313,643 bytes.
- Compressed PDF total: 53,590,495 bytes.
- Total reduction: 70.6% (128,723,148 bytes saved).
- The compressed ZIP itself is 44,648,868 bytes.

## Validation performed

- All 22 compressed PDFs opened successfully with a PDF parser.
- Page count was compared against the matching source PDF: 22/22 unchanged.
- Extracted text was normalized for Unicode and whitespace, then compared page-by-page with the source: 22/22 PDFs had zero text-mismatch pages.
- Each compressed file received a SHA-256 below.
- This is structural/text validation. A complete human visual review of every image, diagram and small-print page has not yet been performed; image legibility remains a visual QA follow-up.
- The original DJP-MANUAL-011 remains unavailable. DJP-MANUAL-011-C1 is the separately approved candidate replacement and must not be represented as the original 011.

## Per-file manifest

| File | Pages | Original bytes | Compressed bytes | Reduction | Compressed SHA-256 |
|---|---:|---:|---:|---:|---|
| DJP-MANUAL-001-pendaftaran-wajib-pajak-orang-pribadi.pdf | 26 | 6,430,531 | 1,524,907 | 76.3% | `aea23f4d1ffcc538ae7d1b16595a3d84f937bd1b254a6c00821b736ecbd25c16` |
| DJP-MANUAL-002-pendaftaran-wajib-pajak-badan.pdf | 25 | 4,757,330 | 782,087 | 83.6% | `53477d7aa384a999c58a890f247cc753ab668e0ce3ffc3afa5617fb115843bcd` |
| DJP-MANUAL-003-pengukuhan-pengusaha-kena-pajak.pdf | 17 | 7,104,345 | 1,072,835 | 84.9% | `847f79afc7a859f9dd9dfa412944b2a9b62ee670bb643d54fbb11385e16d792c` |
| DJP-MANUAL-004-pencabutan-pengusaha-kena-pajak.pdf | 12 | 2,459,698 | 843,559 | 65.7% | `11aeafe2dbda6494e26873b4d4e068e40b918c0f93c36e3780ff2f14c0b5823a` |
| DJP-MANUAL-005-pendaftaran-objek-pajak-bumi-dan-bangunan-p5l.pdf | 18 | 5,935,586 | 1,301,027 | 78.1% | `d31a7f2e8bae24a821e60b7cca5995bcee5d8455f4951afd7cddf82c6e182496` |
| DJP-MANUAL-006-penetapan-pemungut-bea-meterai.pdf | 20 | 2,253,769 | 624,205 | 72.3% | `e11353712f549c2832adb696292e49a20223a12b0d064dfae5ba4c3b4d8fcd3b` |
| DJP-MANUAL-007-pendaftaran-wajib-pajak-perdagangan-melalui-sistem-elektronik.pdf | 23 | 1,708,633 | 581,349 | 66.0% | `0ca0d2ba44d5f5b1da0c0de46c7626aadd81c59e16e4f1564f5cc0e601185665` |
| DJP-MANUAL-008-perubahan-data-wajib-pajak.pdf | 33 | 5,821,720 | 1,768,776 | 69.6% | `43eaf48eab23ff880b01893bc1e9d2a8d48e395f18515b16e32d5e511761e539` |
| DJP-MANUAL-009-perubahan-status-wajib-pajak.pdf | 40 | 9,879,447 | 2,215,306 | 77.6% | `59f74230aad48cf2595ee27710f0eb3473e7cbf86b133ff351b7cd06f5910eeb` |
| DJP-MANUAL-010-penghapusan-npwp.pdf | 19 | 2,688,535 | 525,142 | 80.5% | `630c21bc7571e569e1d2cbf0cb6052a01babf8f617360b0d2df1fe0e252a3b3d` |
| DJP-MANUAL-011-C1-petunjuk-penggunaan-aplikasi-e-bupot-21-26-kandidat-pengganti-djp-manu.pdf | 82 | 12,427,220 | 2,467,022 | 80.1% | `eb9ec5dd53f0776468723588734ad829ae6cb4b9cd46466f11e32ec649d46661` |
| DJP-MANUAL-012-pelaporan-spt-masa-ppn.pdf | 220 | 7,763,682 | 5,243,811 | 32.5% | `165b00dd3b8b2150f1e926e4d416d37d2a5e54c781309f3bdad53fadd3e25d6d` |
| DJP-MANUAL-013-pelaporan-spt-masa-unifikasi.pdf | 76 | 7,376,470 | 2,137,531 | 71.0% | `e7544f67a3b76a94313b8a7748ab1ee3779b5613a0d5720134ea5e0ac5c626c3` |
| DJP-MANUAL-014-pelaporan-spt-tahunan-pph-orang-pribadi.pdf | 105 | 7,812,055 | 2,324,652 | 70.2% | `8536d974b6c00c884352b6a78bc8e2ac731828980675fb8e7092a25548c0281f` |
| DJP-MANUAL-015-pembayaran.pdf | 49 | 7,864,664 | 1,518,724 | 80.7% | `91ca5d34d3ca135733d3e5c6dfd8a2239c77eecbe3d3324a7b4135dc5798f333` |
| DJP-MANUAL-016-layanan-wajib-pajak.pdf | 47 | 12,316,511 | 3,409,213 | 72.3% | `cfcba4545797615401cfcb372dc992f094a2ba714f03498d4319c428cf9e8275` |
| DJP-MANUAL-017-pemberitahuan-penggunaan-norma-penghitungan-penghasilan-neto.pdf | 41 | 4,518,854 | 2,390,876 | 47.1% | `f123ed62c133d077d41bd57b4f7c282baf091f48beed8807961f41f7701e6135` |
| DJP-MANUAL-018-lapor-realisasi-investasi.pdf | 24 | 11,019,187 | 5,530,810 | 49.8% | `e91383af324cabcd7d4b497b67f35ef6de6f102494af577c24505c2fc9044d30` |
| DJP-MANUAL-019-wajib-pajak-instansi-pemerintah.pdf | 295 | 23,493,981 | 10,195,529 | 56.6% | `841daac953ada750435dcfe1754134062564e0483d1ba4665c18de0ca7cbc880` |
| DJP-MANUAL-020-wajib-pajak-di-sektor-migas.pdf | 220 | 29,937,986 | 5,554,877 | 81.4% | `b5e7bcb2b28c98667c1164a2f868c21c59b5c27e192f5b6c56178e6b39aeb385` |
| DJP-MANUAL-D02-permintaan-kode-otorisasi-djp-atau-sertifikat-digital-discovered.pdf | 15 | 6,395,337 | 1,043,089 | 83.7% | `79f3c42d44ee5668f2728ccfd685b049fd6900b93417f86f27c4b0c763e0ae00` |
| DJP-MANUAL-D03-pendaftaran-wp-instansi-pemerintah-seri-3-discovered.pdf | 21 | 2,348,102 | 535,168 | 77.2% | `1b495ad3956f981b2260463c553986e0923ab3ed66b241da27ab6fbe2982e192` |

## Repository status and target

Canonical target directory: `knowledge/coretax/raw/djp-manuals/`.

**Important:** the PDFs are validated locally but are not yet present in GitHub `main`. The available GitHub connector can create/update UTF-8 text files and Git objects, but it does not expose a safe local-file/binary upload handoff from this conversation attachment. Do not mark any PDF as pushed or archived in the repository until the binary object is committed and read back from `main` with matching SHA-256.

Machine-readable copy: `pdf-compression-manifest-2027-01-01.csv`.

## Follow-up

1. Transfer the 22 PDF binaries to the canonical directory without re-encoding their bytes.
2. Verify repository readback SHA-256 against this manifest.
3. Run visual sampling across dense tables, diagrams, screenshots and small text, especially the larger 220/295-page manuals.
4. Reconcile acquisition-manifest repository status only after readback.
5. Continue HTML/FAQ normalization, extraction remediation and RAG completeness after the Lumivara application is running, as already sequenced in ROADMAP.md.
