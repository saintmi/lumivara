import unittest
from unittest.mock import patch

import frappe

from lumivara.distribution.doctype.lumivara_external_identifier.lumivara_external_identifier import (
    LumivaraExternalIdentifier,
)


class TestLumivaraExternalIdentifier(unittest.TestCase):
    def make_doc(self):
        return frappe.get_doc(
            {
                "doctype": "Lumivara External Identifier",
                "source_system": " Odoo ",
                "external_id": " CUST-001 ",
                "reference_doctype": "Customer",
                "reference_name": "CUST-LOCAL-001",
            }
        )

    def test_valid_mapping_normalizes_whitespace(self):
        doc = self.make_doc()
        with patch.object(frappe.db, "exists", side_effect=[True, None]):
            doc.validate()
        self.assertEqual(doc.source_system, "Odoo")
        self.assertEqual(doc.external_id, "CUST-001")
        self.assertEqual(doc.reference_name, "CUST-LOCAL-001")

    def test_duplicate_source_identifier_is_rejected(self):
        doc = self.make_doc()
        with patch.object(frappe.db, "exists", side_effect=[True, "existing-record"]):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_unapproved_reference_doctype_is_rejected(self):
        doc = self.make_doc()
        doc.reference_doctype = "Sales Invoice"
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_missing_internal_record_is_rejected(self):
        doc = self.make_doc()
        with patch.object(frappe.db, "exists", return_value=None):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()
