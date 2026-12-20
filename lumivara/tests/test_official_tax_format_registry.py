# ruff: noqa: I001

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import frappe

from lumivara.tax_operations.official_format_registry import (
    OfficialTaxFormatUnavailable,
    get_verified_official_format,
)


class TestOfficialTaxFormatRegistry(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.private_root = Path(self.temp_dir.name) / "private" / "files"
        self.private_root.mkdir(parents=True)
        self.fixture = self.private_root / "official-fixture.xlsx"
        self.fixture.write_bytes(b"official fixture bytes")
        self.sha256 = hashlib.sha256(self.fixture.read_bytes()).hexdigest()
        self.record = {
            "source_url": "https://www.pajak.go.id/official/workflow",
            "retrieved_on": "2026-12-20",
            "schema_version": "2026.12",
            "fixture_path": "official-fixture.xlsx",
            "sha256": self.sha256,
            "approved_by": "tax.practitioner@example.test",
            "practitioner_approved": True,
        }

    def _lookup(self, record=None):
        config = {
            "lumivara_tax_official_formats": {
                "VAT Output": {"2026.12": record if record is not None else self.record}
            }
        }
        with (
            patch("frappe.conf", frappe._dict(config)),
            patch("frappe.get_site_path", return_value=str(self.private_root)),
        ):
            return get_verified_official_format("VAT Output", "2026.12")

    def test_verified_official_fixture_is_returned_with_provenance(self):
        result = self._lookup()
        self.assertEqual(result["sha256"], self.sha256)
        self.assertEqual(result["approved_by"], "tax.practitioner@example.test")
        self.assertEqual(result["schema_version"], "2026.12")

    def test_missing_registration_fails_closed(self):
        with patch("frappe.conf", frappe._dict()):
            with self.assertRaises(OfficialTaxFormatUnavailable):
                get_verified_official_format("VAT Output", "2026.12")

    def test_unapproved_fixture_fails_closed(self):
        record = {**self.record, "practitioner_approved": False}
        with self.assertRaises(OfficialTaxFormatUnavailable):
            self._lookup(record)

    def test_non_official_source_fails_closed(self):
        record = {**self.record, "source_url": "https://example.com/template.xlsx"}
        with self.assertRaises(OfficialTaxFormatUnavailable):
            self._lookup(record)

    def test_checksum_mismatch_fails_closed(self):
        record = {**self.record, "sha256": "0" * 64}
        with self.assertRaises(OfficialTaxFormatUnavailable):
            self._lookup(record)

    def test_path_traversal_fails_closed(self):
        record = {**self.record, "fixture_path": "../outside.xlsx"}
        with self.assertRaises(OfficialTaxFormatUnavailable):
            self._lookup(record)

    def test_schema_version_mismatch_fails_closed(self):
        record = {**self.record, "schema_version": "2026.11"}
        with self.assertRaises(OfficialTaxFormatUnavailable):
            self._lookup(record)


if __name__ == "__main__":
    unittest.main()
