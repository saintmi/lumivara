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


class TestPrivateEquipmentFileHTTPAuthorization(unittest.TestCase):
    """Exercise the same File lookup used by Frappe's private download route."""

    def setUp(self):
        from frappe.utils import today

        suffix = frappe.generate_hash(length=8)
        self.users = {
            "Maintenance User": f"p6.maintenance.user.{suffix}@example.test",
            "Maintenance Manager": f"p6.maintenance.manager.{suffix}@example.test",
            "System Manager": f"p6.system.manager.{suffix}@example.test",
        }
        for role, email in self.users.items():
            frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": f"P6 {role}",
                    "user_type": "System User",
                    "roles": [{"role": role}],
                }
            ).insert(ignore_permissions=True)
            frappe.clear_cache(user=email)

        self.item = (
            frappe.get_doc(
                {
                    "doctype": "Item",
                    "item_code": f"P6-SEC-{suffix}",
                    "item_name": f"P6 Security {suffix}",
                    "item_group": "_Test Item Group",
                    "stock_uom": "_Test UOM",
                    "is_stock_item": 1,
                    "has_serial_no": 1,
                }
            )
            .insert(ignore_permissions=True)
            .name
        )
        serial = frappe.get_doc(
            {
                "doctype": "Serial No",
                "serial_no": f"P6-SEC-SN-{suffix}",
                "item_code": self.item,
                "company": "_Test Company",
            }
        ).insert(ignore_permissions=True)
        equipment = frappe.get_doc(
            {
                "doctype": "Lumivara Equipment Registry",
                "serial_no": serial.name,
                "customer": "_Test Customer",
                "installation_site": "P6 private-file CI fixture",
                "commissioned_on": today(),
                "equipment_status": "In Service",
            }
        ).insert(ignore_permissions=True)
        visit = frappe.get_doc(
            {
                "doctype": "Lumivara Equipment Service Visit",
                "equipment": equipment.name,
                "service_date": today(),
                "service_type": "Inspection",
                "result": "Completed",
            }
        ).insert(ignore_permissions=True)
        handover = frappe.get_doc(
            {
                "doctype": "Lumivara Installation Handover",
                "equipment": equipment.name,
                "installed_on": today(),
                "commissioned_on": today(),
                "technician": "Administrator",
                "handover_status": "Draft",
            }
        )
        handover.flags.ignore_validate = True
        handover.flags.ignore_mandatory = True
        handover.flags.ignore_links = True
        handover.insert(ignore_permissions=True)

        claim = frappe.get_doc(
            {
                "doctype": "Lumivara Warranty Claim",
                "warranty_registration": "P6-TEST-WARRANTY",
                "claim_date": today(),
                "issue_description": "P6 private attachment CI fixture",
                "priority": "Normal",
                "claim_status": "Draft",
            }
        )
        claim.flags.ignore_validate = True
        claim.flags.ignore_mandatory = True
        claim.flags.ignore_links = True
        claim.insert(ignore_permissions=True)

        self.files = [
            frappe.get_doc(
                {
                    "doctype": "File",
                    "file_name": f"p6-private-certificate-{suffix}.pdf",
                    "is_private": 1,
                    "attached_to_doctype": "Lumivara Equipment Service Visit",
                    "attached_to_name": visit.name,
                    "attached_to_field": "certificate_file",
                    "content": b"P6 private certificate test",
                }
            ).insert(ignore_permissions=True),
            frappe.get_doc(
                {
                    "doctype": "File",
                    "file_name": f"p6-private-handover-{suffix}.pdf",
                    "is_private": 1,
                    "attached_to_doctype": "Lumivara Installation Handover",
                    "attached_to_name": handover.name,
                    "attached_to_field": "handover_signature",
                    "content": b"P6 private handover test",
                }
            ).insert(ignore_permissions=True),
            frappe.get_doc(
                {
                    "doctype": "File",
                    "file_name": f"p6-private-claim-{suffix}.pdf",
                    "is_private": 1,
                    "attached_to_doctype": "Lumivara Warranty Claim",
                    "attached_to_name": claim.name,
                    "attached_to_field": "evidence_file",
                    "content": b"P6 private claim test",
                }
            ).insert(ignore_permissions=True),
        ]
        frappe.db.commit()

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        for email in self.users.values():
            frappe.clear_cache(user=email)

    def test_private_certificate_download_obeys_attachment_field_permlevel(self):
        from frappe.core.doctype.file.utils import find_file_by_url

        for role in ("Maintenance User", "Maintenance Manager", "System Manager"):
            frappe.set_user(self.users[role])
            for file_doc in self.files:
                downloadable = find_file_by_url(file_doc.file_url)
                if role == "Maintenance User":
                    self.assertIsNone(
                        downloadable,
                        f"Maintenance User must not download restricted file {file_doc.name}",
                    )
                else:
                    self.assertIsNotNone(
                        downloadable, f"{role} should retain access to {file_doc.name}"
                    )
                    self.assertEqual(downloadable.name, file_doc.name)

        frappe.set_user("Guest")
        for file_doc in self.files:
            self.assertIsNone(
                find_file_by_url(file_doc.file_url),
                f"Guest must not download private equipment file {file_doc.name}",
            )


if __name__ == "__main__":
    unittest.main()
