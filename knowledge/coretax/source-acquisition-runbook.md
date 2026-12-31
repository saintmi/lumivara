# Coretax official source archive — execution runbook

## Purpose

Acquire the original 21 official DJP Coretax manuals and raw HTML for the currently catalogued FAQ URLs, then create a checksum/page-count manifest and a durable GitHub Release archive.

## Automated implementation

- Collector: `scripts/coretax/collect_official_sources.py`
- Workflow: `.github/workflows/coretax-source-archive.yml`
- Target branch: `main` only
- Release tag: `coretax-source-archive-2026-12-31`
- Outputs: ZIP archive, `manifest.json`, `manifest.md`
- The collector validates PDF magic bytes, records content type/size/SHA-256, calls `pdfinfo` for page counts, preserves raw HTML, and writes normalized text derivatives.
- The collector also parses the Coretaxpedia index HTML for additional same-domain article links, then combines those with the 31 distinct catalogued FAQ URLs.
- Failed URLs are retained in the manifest as `blocked`; they are not silently omitted.

## Trigger

The workflow has a `workflow_dispatch` trigger and also watches source catalog/collector/workflow changes on `main`.

If a push does not start it automatically:
1. Open GitHub repository `saintmi/lumivara`.
2. Open **Actions**.
3. Select **Coretax official source archive**.
4. Select **Run workflow**, branch `main`.
5. Wait for the `collect-and-archive` job to finish.
6. Inspect the job summary and download the `coretax-official-source-archive` artifact, or open the release `coretax-source-archive-2026-12-31`.

## Acceptance after run

Do not mark acquisition complete until the run proves:
- PDF archived count equals 21 indexed manuals, or each inaccessible PDF has an explicit error/status.
- Every archived PDF has PDF magic bytes, byte size, SHA-256 and page count.
- FAQ HTML pages have raw HTML bytes, content type, SHA-256 and normalized text.
- The discovered FAQ URL count is reconciled against the Coretaxpedia index; any link that cannot be captured remains blocked.
- The release archive and its manifest are downloadable and checksum-consistent.

The collector workflow has been committed, but no execution result is claimed until GitHub Actions reports a completed run. No production NeonDB operation is part of this workflow.


## Integrity validation and Gemini model evaluation

### Archive integrity validation
After the collector runs, the workflow now invokes:
`python3 scripts/coretax/validate_archive_manifest.py build/coretax-source-archive/manifest.json`
The validator checks archived file existence, byte count, SHA-256, PDF signature, PDF page count, FAQ URL deduplication and manual inventory count. A blocked source is not automatically a validator failure; a missing or corrupt file marked archived is.

### Gemini 3.8 Flash evaluation
- Workflow: `.github/workflows/coretax-gemini-evaluation.yml`
- Runner: `scripts/coretax/evaluate_gemini.py`
- Model: `gemini-3.8-flash`
- Secret: `GEMINI_API_KEY` (GitHub Actions repository secret; never place its value in logs or repository files).
- Trigger: GitHub Actions > Coretax Gemini evaluation > Run workflow on `main`.
- Inputs: case_limit (1–25) and thinking_level (LOW, MEDIUM, HIGH).
- Output artifact: `coretax-gemini-evaluation`, containing redacted question IDs, answer text, expected source/page, source/page mention screening, response hash, latency and usage metadata.
- Initial default is 10 cases. Increase the limit only after inspecting output and cost/latency.
- A source/page mention is not proof that a citation entails the answer. Human tax expert review remains pending for model-reviewed gold records.
- Do not include taxpayer personal data, credentials, tax identifiers, bank data or confidential correspondence. Do not connect this runner to production APIs or NeonDB.
