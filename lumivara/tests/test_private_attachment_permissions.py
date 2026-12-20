# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from frappe.core.doctype.file.file import File

from lumivara.equipment_service.file_permissions import LumivaraFile


class TestPrivateAttachmentFieldPermissions(unittest.TestCase):
    def _file(self, **overrides):
        values = {
            "doctype": "File",
            "name": "FILE-P6-TEST",
            "is_private": 1,
            "attached_to_doctype": "Lumivara Equipment Service Visit",
            "attached_to_name": "LESV-P6-TEST",
            "attached_to_field": "certificate_file",
        }
        values.update(overrides)
        return LumivaraFile(values)

    def _parent(self, permlevel=1, accessible_levels=None):
        field = frappe._dict(permlevel=permlevel)
        meta = frappe._dict(
            get_field=lambda fieldname: field if fieldname == "certificate_file" else None,
            get_permlevel_access=lambda permission_type="read", user=None: accessible_levels or [0],
        )
        return frappe._dict(meta=meta)

    def test_private_restricted_attachment_denied_to_base_role(self):
        doc = self._file()
        parent = self._parent(accessible_levels=[0])
        previous_user = frappe.session.user
        frappe.set_user("maintenance.user@example.test")
        self.addCleanup(frappe.set_user, previous_user)
        with (
            patch.object(File, "is_downloadable", return_value=True),
            patch("frappe.get_lazy_doc", return_value=parent),
        ):
            self.assertFalse(doc.is_downloadable())

    def test_private_restricted_attachment_allowed_to_manager_level(self):
        doc = self._file()
        parent = self._parent(accessible_levels=[0, 1])
        previous_user = frappe.session.user
        frappe.set_user("maintenance.manager@example.test")
        self.addCleanup(frappe.set_user, previous_user)
        with (
            patch.object(File, "is_downloadable", return_value=True),
            patch("frappe.get_lazy_doc", return_value=parent),
        ):
            self.assertTrue(doc.is_downloadable())

    def test_public_or_unrestricted_attachment_keeps_native_file_rules(self):
        doc = self._file(is_private=0)
        with patch.object(File, "is_downloadable", return_value=True):
            self.assertTrue(doc.is_downloadable())

        doc = self._file(attached_to_field="notes")
        parent = self._parent(permlevel=0)
        with (
            patch.object(File, "is_downloadable", return_value=True),
            patch("frappe.get_lazy_doc", return_value=parent),
        ):
            self.assertTrue(doc.is_downloadable())


if __name__ == "__main__":
    unittest.main()
