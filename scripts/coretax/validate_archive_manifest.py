#!/usr/bin/env python3
"""Verify Coretax source archive manifest against archived bytes and acceptance counts."""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1] if len(sys.argv) > 1 else "build/coretax-source-archive/manifest.json")
if not manifest_path.exists():
    print(f"Manifest missing: {manifest_path}", file=sys.stderr)
    sys.exit(2)
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
root = manifest_path.parent
issues = []
counts = {"pdf_archived": 0, "pdf_blocked": 0, "html_archived": 0, "html_blocked": 0}

def verify(record, kind):
    status = record.get("status")
    counts[f"{kind}_{status}"] = counts.get(f"{kind}_{status}", 0) + 1
    if status != "archived":
        if status != "blocked":
            issues.append(f"{kind}: unknown status for {record.get('url')}")
        return
    rel = record.get("archive_path") if kind == "pdf" else record.get("archive_html")
    if not rel:
        issues.append(f"{kind}: archived record has no archive path: {record.get('url')}")
        return
    path = root / rel
    if not path.is_file():
        issues.append(f"{kind}: archived file missing: {rel}")
        return
    data = path.read_bytes()
    if record.get("bytes") != len(data):
        issues.append(f"{kind}: byte count mismatch: {rel}")
    if record.get("sha256") != hashlib.sha256(data).hexdigest():
        issues.append(f"{kind}: SHA-256 mismatch: {rel}")
    if kind == "pdf" and not data.startswith(b"%PDF-"):
        issues.append(f"pdf: invalid PDF signature: {rel}")
    if kind == "html" and not data.lstrip().startswith((b"<!doctype", b"<html", b"<?xml", b"<")):
        issues.append(f"html: unexpected document signature: {rel}")
    if kind == "pdf" and not isinstance(record.get("page_count"), int):
        issues.append(f"pdf: page count absent/unverified: {rel}")

for item in manifest.get("pdfs", []):
    verify(item, "pdf")
for item in manifest.get("html_pages", []):
    verify(item, "html")

expected = manifest.get("manual_indexed_count")
if expected is not None and len(manifest.get("pdfs", [])) != expected:
    issues.append(f"PDF inventory mismatch: manifest has {len(manifest.get('pdfs', []))}, expected {expected}")
if len(manifest.get("discovered_faq_urls", [])) != len(set(manifest.get("discovered_faq_urls", []))):
    issues.append("FAQ URL inventory contains duplicates")

# A diagnostics-only ZIP must never be accepted as a complete archive.
if counts["pdf_archived"] != expected:
    issues.append(f"Official PDF coverage incomplete: {counts['pdf_archived']} archived, {expected} required")
faq_expected = manifest.get("faq_catalog_unique_count", 0)
if counts["html_archived"] < faq_expected:
    issues.append(f"FAQ HTML coverage incomplete: {counts['html_archived']} archived, {faq_expected} catalogued URLs required")

report = {"manifest": str(manifest_path), "counts": counts,
          "pdf_inventory": len(manifest.get("pdfs", [])),
          "faq_inventory": len(manifest.get("discovered_faq_urls", [])),
          "issues": issues, "valid": not issues}
print(json.dumps(report, ensure_ascii=False, indent=2))
sys.exit(1 if issues else 0)
