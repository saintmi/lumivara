# Coretaxpedia FAQ capture audit — Wave 2 (2026-12-31)

## Discovery scope

Official index: https://www.pajak.go.id/id/coretaxpedia  
The index exposes a much larger set of topics than the current source catalog. Families include access/activation, registration, impersonation, roles/PIC, authorization code, status/data changes, bupot, e-Faktur, SPT, billing, PBK/refund, deposit/ledger, services, special cases, troubleshooting, general explanations, forms and templates.

## Capture result for the catalogued set

- Individual FAQ locator records: **32**.
- Distinct canonical FAQ URLs: **31** (one duplicate locator refers to the same deposit-code article).
- Distinct article URLs opened at the article-content line offset: **31/31**.
- Article-body sections successfully exposed and reviewed: **31/31**.
- Source-linked FAQ chunks normalized: **31**.
- FAQ gold answers: **10**, reviewed against the opened official article text.
- Duplicate URL: the two deposit-code source IDs refer to the same article; the source catalog retains the historical/updated locator distinction.

The web extraction did not return the whole raw HTML document as a single archival object. Article content was opened in successive line ranges and the relevant Q&A/steps were normalized into concise source-linked chunks. These chunks are derivatives, not verbatim full-page HTML archives. The full page's images/diagrams and every article subheading have not been visually archived.

## What remains incomplete

The portal index lists substantially more individual FAQ topics than these 31 distinct URLs. The 31/31 result applies only to the currently catalogued locator set, **not the entire Coretaxpedia portal**. The next crawl must enumerate every remaining title from the index, resolve canonical links, and repeat the content-offset extraction. Until that is done, the global FAQ corpus is not exhaustive.

## Normalization and quality

Each new FAQ chunk retains source ID, canonical URL, DJP publisher, article update date, retrieval date, module, UI-version caveat, review status and citation locator. Source claims involving deadlines, legal eligibility or tax consequences must still be linked to current legal instruments before production use. Never infer legal effect solely from an operational FAQ.

## Status

- Catalogued FAQ subset: **captured at relevant article-body section level**.
- Complete portal FAQ inventory: **OPEN**.
- Full raw HTML archive and visual asset capture: **OPEN**.
- Production-ready exhaustive FAQ RAG: **NOT ACCEPTED**.
