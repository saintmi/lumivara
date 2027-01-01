# Audit review — Coretax W1 full archive (2027-01-01)

## Scope and reproducibility

Reviewed the owner-supplied `lumivara-coretax-w1-full-archive.zip` (SHA-256:
`c67a8ba8745c1aad5826337de04e2005f2416e8baf4b9bc477859f00610c0bad`).

The ZIP contains 583 files (228,042,354 uncompressed bytes):
- 22 PDF files under `knowledge/coretax/raw/djp-manuals/`
- 280 HTML files under `knowledge/coretax/raw/coretaxpedia/` (279 FAQ pages + 1 index)
- 21 per-manual Markdown extractions + 1 extraction register
- 249 new FAQ Markdown extractions (IDs 031–279)
- acquisition metadata, logs, catalogues, checksum file, ROADMAP.md and README-PUSH.txt.

The 575 entries in `knowledge/coretax/acquisition/checksums.sha256` were independently recomputed against the extracted ZIP: **575/575 match; 0 missing; 0 mismatch**. The remaining 8 package/control files are not covered by that checksum file (including ROADMAP.md, acquisition manifest/report, checksum file itself and README-PUSH.txt). This is consistent with the README's stated 575 core-file scope, but the README must not be read as saying every ZIP entry is checksummed.

## Findings requiring correction before W1 closure

1. **The helper script referenced by the handoff is absent from this ZIP.** README-PUSH.txt tells the owner to run `scripts/coretax/stage_and_push_acquisition.py`, and the acquisition report also relies on it, but the archive contains no `scripts/` entries. The repository's current `main` already has a file with that name; use and verify that exact repository version, or include the exact script version used to generate this archive. Do not silently assume they are identical.
2. **The manifest repository status is stale.** Its `repository_write_status.pending_owner_push` still lists the PDF, HTML, extraction and ROADMAP paths as pending, while the README describes a fully staged ZIP and the acquisition report says a staging script was run. After push, update per-document `repo_availability` and the top-level status from observed GitHub readback, not from local staging.
3. **The acquisition report contains contradictory historical status statements.** Its early results and blocker table say DJP-MANUAL-011 is NOT_ACQUIRED and propose a future owner decision; its final 2027-01-01 section says owner approved 011-C1. The latter is the latest decision, but the earlier statements remain unqualified in the same report. Reconcile the summary, table, blocker status and recommendation so they consistently say that 011-C1 is a distinct owner-approved substitute, not the same historical document.
4. **The ROADMAP contains stale and conflicting W1 history.** The latest appended section records 011-C1 approval, but preceding sections still state that no substitution was made and that original bytes were not acquired. Retain those as dated historical snapshots, but add a clear superseding current-state summary and explicitly close/resolve superseded statements. The README's stated base ROADMAP SHA prefix `fb7e58eb` is not established by the current GitHub main head observed during this review (`9d310d1ae9daf0c991b29c958817a7eb3d539df9`); verify the full base SHA before applying a replacement ROADMAP.
5. **The 575-checksum file verifies the core payload, not the control metadata.** Add a separate package-level checksum or signed release manifest for the ZIP and control files if reproducible package integrity is required. Do not add a checksum of the checksum file into itself.
6. **Extraction is not yet quality-accepted.** The register records 1,346 physical pages, including 265 TABLE_REVIEW, 4 SCANNED_OR_EMPTY_TEXT and 1 LOW_TEXT flags. These are explicit W2 review items; a successful text extraction and hash check do not prove table structure, OCR completeness or semantic correctness.
7. **FAQ snapshots include page chrome and unresolved reference markers.** For example, FAQ-CORETAX-031 contains navigation/footer boilerplate and a `[#REF]` placeholder. Preserve raw HTML as source evidence, but normalize extracted FAQ content in W2 and record unresolved cross-references rather than presenting them as resolved answers.
8. **README-PUSH.txt overstates safety by calling every overwrite “aman”.** Before staging, compare all destination paths against current main and preserve existing FAQ-001–030 and other assets. A checksum-valid source does not prove that overwriting an existing repository file is safe.

## Status

- Archive integrity: **PASS** (575/575 listed payload checksums match).
- Content acquisition inventory: **PASS WITH DOCUMENTED GAPS** (011 original and 021 absent; 011-C1 separately approved; D01 blocked at source).
- Extraction quality: **PARTIAL — W2 review required**.
- Repository integration: **NOT VERIFIED**. This ZIP has no Git bundle or Git metadata, and its referenced staging script is not included. The review therefore does not claim that the 583 files have been pushed.
- Production DB, production ingestion and branch state: no changes were made by this audit.

## Required integration gate

Only mark repository integration complete after the exact files are present on existing `main`, the branch head is confirmed, all 575 listed checksums pass from a clean checkout, existing FAQ-001–030 and unrelated assets are unchanged, and the manifest/ROADMAP current-state sections are reconciled. No force push, no new branch, no production DB changes.


## Addendum — staging helper compatibility check

The repository's current `scripts/coretax/stage_and_push_acquisition.py` was inspected after this review was committed. It is **not compatible with this ZIP as delivered** without modification:

- It reads the checksum list from the repository checkout, not from the supplied bundle. The current main checksum file is the earlier 302-entry version, whereas this ZIP supplies a 575-entry version. Therefore it will not enumerate the 273 additional extraction/log/state files from this archive.
- It looks for `ROADMAP.updated.md` inside the bundle, but the ZIP contains `ROADMAP.md`. Its roadmap base-hash gate also expects the base hash in the report to match the checkout exactly.
- It expects a directory tree as `--bundle`; it does not extract a ZIP itself.

Do not run the existing helper against this ZIP and assume that it stages all 575 payload files. A corrected helper must validate the supplied 575-entry checksum file, compare destination files without clobbering unrelated content, explicitly reconcile the ROADMAP base hash, and then stage the exact verified file set. The 575/575 integrity result above is a source-archive check, not a repository-integration result.
