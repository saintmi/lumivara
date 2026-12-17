import unittest
from unittest.mock import patch

import frappe


class TestLumivaraExternalIdentifier(unittest.TestCase):
    def make_doc(self, source_system=" Odoo ", external_id=" CUST-001 "):
        return frappe.get_doc(
            {
                "doctype": "Lumivara External Identifier",
                "source_system": source_system,
                "external_id": external_id,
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
        self.assertEqual(len(doc.external_key), 64)

    def test_identity_key_preserves_case_and_source_scope(self):
        upper = self.make_doc(source_system="Odoo", external_id="AbC-001")
        lower = self.make_doc(source_system="odoo", external_id="AbC-001")
        different_id_case = self.make_doc(source_system="Odoo", external_id="abc-001")

        with patch.object(frappe.db, "exists", side_effect=[True, None, True, None, True, None]):
            upper.validate()
            lower.validate()
            different_id_case.validate()

        self.assertNotEqual(upper.external_key, lower.external_key)
        self.assertNotEqual(upper.external_key, different_id_case.external_key)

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

    def test_database_unique_index_exists_after_migrate(self):
        indexes = frappe.db.sql(
            """
            SELECT NON_UNIQUE AS non_unique
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = %s
              AND INDEX_NAME = %s
            """,
            ("tabLumivara External Identifier", "uniq_lumivara_external_identifier_key"),
            as_dict=True,
        )
        self.assertTrue(indexes, "External identity unique index was not installed")
        self.assertEqual(indexes[0].non_unique, 0)

    def test_permissions_are_restricted_to_system_manager(self):
        meta = frappe.get_meta("Lumivara External Identifier")
        permissions = [
            permission
            for permission in meta.permissions
            if permission.read or permission.create or permission.write
        ]
        self.assertEqual({permission.role for permission in permissions}, {"System Manager"})
        self.assertTrue(permissions[0].read)
        self.assertTrue(permissions[0].create)
        self.assertTrue(permissions[0].write)
