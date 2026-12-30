#!/usr/bin/env python3
"""Validate the official tax source registry and case index integrity."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "knowledge/tax/registry/source-registry.json"
CASE_INDEX_PATH = ROOT / "knowledge/tax/cases/case-index.jsonl"


def main() -> None:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    sources = registry["sources"]
    source_ids = [item["source_id"] for item in sources]
    assert len(source_ids) == len(set(source_ids)), "duplicate tax source IDs"
    required = {
        "ID-TAX-UU-6-1983-KUP",
        "ID-TAX-UU-7-1983-PPh",
        "ID-TAX-UU-8-1983-PPN",
        "ID-TAX-UU-14-2002-PP",
        "ID-TAX-UU-7-2021",
        "ID-TAX-UU-6-2023",
        "ID-TAX-PP-20-2026",
        "ID-TAX-PMK-71-2026",
        "ID-TAX-PMK-28-2026",
        "ID-TAX-PMK-1-2026",
        "ID-TAX-MK-26-PUU-XXI-2023",
        "ID-TAX-MK-33-PUU-XXII-2024",
    }
    missing = required.difference(source_ids)
    assert not missing, f"missing required tax sources: {sorted(missing)}"
    cases = [
        json.loads(line)
        for line in CASE_INDEX_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert cases, "case index must not be empty"
    for case in cases:
        assert case["source_id"] in source_ids, case["case_id"]
        assert case["source_url"].startswith("https://"), case["case_id"]
        assert case["review_status"], case["case_id"]
        if case["case_class"] == "tax_dispute_procedure":
            assert case["is_real_case"] is False, case["case_id"]
    print(f"Tax registry: {len(sources)} unique sources; case index: {len(cases)} records")


if __name__ == "__main__":
    main()
