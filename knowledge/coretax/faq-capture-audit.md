# Coretaxpedia full-page capture audit — 2026-12-31

## Scope discovered

The official Coretaxpedia index is https://www.pajak.go.id/id/coretaxpedia. Its current index/search rendering exposes the following broad families: access and activation, registration, impersonation, roles and related parties, authorization code/digital certificate, taxpayer status/data, withholding slips, e-Faktur, SPT Masa and Tahunan, special cases, billing, deposit/ledger, services, troubleshooting, templates and manuals.

The current source catalog contains 32 individual official FAQ locator records. The index lists substantially more individual topics than those 33 records. The 33 locators are not the full portal corpus.

## Capture attempt

On 2026-12-31, 22 individual FAQ URLs were opened directly. The web extraction layer returned the page shell/navigation and title, but generally did not expose the article body in its returned text lines. The official index search result does expose topic titles and some search excerpts; these are not equivalent to a complete article capture.

The following locator groups were tested: access/reset, first access, non-DJP Online access, PIC, delegation, impersonation, data changes, permissions 96/99/225, SPT Masa PPN, SPT Masa PPh 21/26, faktur, XML, SPT history, bupot import, ledger and deposit.

## Honest status

- Individual URL locators: **32 catalogued**.
- Individual page opens attempted in this wave: **22**.
- Full article bodies captured and normalized in this wave: **0** (body not exposed by page extraction).
- Index topic titles: visible from the official Coretaxpedia index/search result, but not all mapped to canonical article URLs.
- Therefore the FAQ capture gate is **BLOCKED / NOT COMPLETE**. No source is marked as full-page captured merely because its URL resolves or title appears in search results.

## Next acquisition path

Use an approved browser/session capable of rendering the page's client-side content or obtain the official page HTML via a permitted archival/export route. Capture canonical URL, page title, updated date, full article body, headings, links and retrieval timestamp. Preserve HTML as raw source and create normalized Markdown/JSONL only as a derivative. Where the site has no article body available, record the exact failure and leave it un-ingested.
