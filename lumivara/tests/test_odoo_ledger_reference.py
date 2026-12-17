# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.distribution.doctype.lumivara_odoo_ledger_reference.lumivara_odoo_ledger_reference import (
    LumivaraOdooLedgerReference,
)


class TestOdooLedgerReference(unittest.TestCase):
    def test_reference_key_is_stable_and_source_scoped(self):
        doc = frappe._dict(source_doctype="account.move", odoo_document_id="  123  ", name=None)
        with patch("frappe.db.exists", return_value=False):
            LumivaraOdooLedgerReference.validate(doc)
        self.assertEqual(len(doc.reference_key), 64)
        self.assertEqual(doc.odoo_document_id, "123")

    def test_duplicate_reference_is_rejected(self):
        doc = frappe._dict(source_doctype="account.move", odoo_document_id="123", name=None)
        with patch("frappe.db.exists", return_value="OLR-00001"):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooLedgerReference.validate(doc)

    def test_source_snapshot_hash_must_be_sha256(self):
        doc = frappe._dict(
            source_doctype="account.move",
            odoo_document_id="123",
            name=None,
            payload_sha256="not-a-hash",
        )
        with patch("frappe.db.exists", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooLedgerReference.validate(doc)


if __name__ == "__main__":
    unittest.main()
