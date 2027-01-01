# Coretax source follow-up — 2027-01-01

## Findings and classification

### 1. e-Bupot 21/26 manual (official DJP, historical system)

- Official DJP landing page: https://pajak.go.id/id/baca-sinopsis-dan-unduh-buku-petunjuk-penggunaan-aplikasi-e-bupot-2126
- Direct PDF locator: https://static.pajak.go.id/download/bupot21/User_Manual_Ebupot2126.pdf
- Search-indexed title: **Petunjuk Penggunaan Aplikasi e-Bupot 21/26, Versi 1.4**.
- DJP describes it as a short guide for PPh 21/26 withholding agents **non-government agencies**, applied starting tax period January 2024. The PDF's indexed cover identifies edition 20240319.
- Classification: **official historical e-Bupot 21/26 application guide; supplementary legacy reference**. It is not evidence of a missing numbered Coretax manual and must not be renamed or represented as DJP-MANUAL-021 without a source-issued series identifier.
- The supplied URL could not be downloaded as binary in the current execution environment. Its search-indexed text was discoverable, but no original bytes, byte count, page count or SHA-256 have been archived. Status: **LOCATOR VERIFIED / BINARY NOT ACQUIRED**.
- Use it only for historical workflow context. Do not use old DJP Online navigation or process steps as current Coretax instructions without checking current DJP material.

### 2. PER-11/PJ/2025 and current amendment

- Official JDIH record for PER-11/PJ/2025: https://jdih.kemenkeu.go.id/dok/per-11pj2025
- Official JDIH record for amendment PER-12/PJ/2026: https://jdih.kemenkeu.go.id/dok/per-12pj2026/overview
- Official DJP publication for PER-12/PJ/2026: https://pajak.go.id/id/edukasi-pajak/sumber-belajar-pajak/per-12-pj-2026
- JDIH identifies PER-12/PJ/2026 as the amendment to PER-11/PJ/2025, dated 28 September 2026 and effective from that date until revoked. Therefore, as of this review date, PER-11/PJ/2025 must not be treated as an unamended standalone current rule. Read it together with PER-12/PJ/2026 and check subsequent changes before encoding tax logic.
- The third-party Klikpajak PDF URL supplied in the conversation is not the preferred canonical legal source. Use the official JDIH/DJP records above for provenance and legal review.
- No regulation binary has been added by this note; this is a source register, not a claim of PDF archival.

### 3. Official Coretax manual portal

- DJP's announcement for the Coretax Quick Guide states that the Coretax guide and released Coretax manuals are made available through https://pajak.go.id/reformdjp/coretax/.
- Official announcement: https://pajak.go.id/id/pengumuman/panduan-ringkas-coretax-djp
- Official education/manual index: https://www.pajak.go.id/id/edukasi-pajak/sumber-belajar-pajak/646-materi-edukasi
- A missing numbered manual (including any hypothesized DJP-MANUAL-021) must be resolved by matching the exact title, series identifier, edition/date and source attachment on the official portal. Do not infer that the e-Bupot 21/26 guide is that manual.

## Repository archive status after the PDF folder consolidation

- The 22 owner-supplied compressed PDFs are present under `knowledge/coretax/raw/djp-manuals/` on `main`.
- Their Git blob object IDs were preserved exactly during the move from the temporary upload folders; the post-move Git tree contains all 22 PDF blobs and no remaining `pdf-part-1` or `pdf-part-2` paths.
- The prior local compression manifest contains SHA-256 values for the compressed PDFs. This GitHub connector readback verified presence and preserved Git blob IDs, but did not independently stream the remote binary bytes to recompute those SHA-256 values. Therefore use status `PRESENT_IN_MAIN_GIT_BLOB_PRESERVED_SHA256_NOT_RECOMPUTED`, not `SHA256_REVERIFIED`.
- DJP-MANUAL-011-C1 remains a candidate replacement document, not original manual 011. DJP-MANUAL-021 remains unresolved as a numbered Coretax manual until the official portal's exact series entry is found.
- The 22-PDF archive is a set of owner-supplied files, not a claim that it is the complete official Coretax manual catalogue.

## Acceptance boundaries

1. Preserve original filenames, source URL, publisher, edition, retrieval timestamp, content type, byte count and SHA-256 for every new binary.
2. Keep legacy e-Bupot guides separate from current Coretax manual series.
3. Keep legislation in a distinct legal-source collection with amendment/supersession relationships.
4. Do not turn search snippets into archived source documents.
5. Do not run production RAG ingestion or change production database state as part of source discovery.
