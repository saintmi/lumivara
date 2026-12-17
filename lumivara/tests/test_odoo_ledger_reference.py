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

    def test_ledger_reference_is_read_only_for_accounts_roles(self):
        permissions = frappe.get_meta("Lumivara Odoo Ledger Reference").permissions
        accounts = {
            row.role: row
            for row in permissions
            if row.role in ("Accounts User", "Accounts Manager")
        }
        self.assertTrue(accounts)
        self.assertTrue(all(row.read for row in accounts.values()))
        self.assertTrue(all(not row.write and not row.create for row in accounts.values()))

    def test_database_unique_index_exists_after_migrate(self):
        indexes = frappe.db.sql(
            """
            SELECT NON_UNIQUE AS non_unique
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = 'tabLumivara Odoo Ledger Reference'
              AND INDEX_NAME = 'uniq_lumivara_odoo_ledger_reference_key'
            """,
            as_dict=True,
        )
        self.assertTrue(indexes)
        self.assertEqual(int(indexes[0].non_unique), 0)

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
