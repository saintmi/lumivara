# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.equipment_service.doctype.lumivara_equipment_registry.lumivara_equipment_registry import (
    LumivaraEquipmentRegistry,
)
from lumivara.equipment_service.doctype.lumivara_equipment_service_visit.lumivara_equipment_service_visit import (
    LumivaraEquipmentServiceVisit,
)


class TestEquipmentLifecycle(unittest.TestCase):
    def test_equipment_registry_is_limited_to_maintenance_roles(self):
        roles = {row.role for row in frappe.get_meta("Lumivara Equipment Registry").permissions}
        self.assertEqual(roles, {"System Manager", "Maintenance User", "Maintenance Manager"})

    def test_warranty_cannot_precede_commissioning(self):
        doc = frappe._dict(
            serial_no="SN-1",
            warranty_until="2026-12-16",
            commissioned_on="2026-12-17",
            equipment_status="Planned",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(item_code="ITEM-1")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentRegistry.validate(doc)

    def test_installed_equipment_requires_commissioning(self):
        doc = frappe._dict(serial_no="SN-1", equipment_status="Installed")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(item_code="ITEM-1")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentRegistry.validate(doc)

    def test_retired_equipment_cannot_receive_service_visit(self):
        doc = frappe._dict(equipment="EQ-1", service_date="2026-12-17", service_type="Inspection")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(equipment_status="Retired")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentServiceVisit.validate(doc)

    def test_service_certificate_field_is_manager_only(self):
        meta = frappe.get_meta("Lumivara Equipment Service Visit")
        certificate = meta.get_field("certificate_file")
        self.assertEqual(certificate.permlevel, 1)
        permissions = {row.role: row.permlevel for row in meta.permissions}
        self.assertEqual(permissions["Maintenance User"], 0)
        self.assertEqual(permissions["Maintenance Manager"], 1)
        self.assertEqual(permissions["System Manager"], 1)

    def test_uploaded_service_certificate_is_made_private(self):
        file_doc = frappe._dict(is_private=0)
        file_doc.save = unittest.mock.Mock()
        doc = frappe._dict(
            equipment="EQ-1",
            service_date="2026-12-17",
            service_type="Inspection",
            result="Completed",
            next_due_date=None,
            certificate_file="/files/service-certificate.pdf",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch(
                "frappe.get_doc",
                side_effect=[frappe._dict(equipment_status="In Service"), file_doc],
            ),
        ):
            LumivaraEquipmentServiceVisit.validate(doc)
        self.assertEqual(file_doc.is_private, 1)
        file_doc.save.assert_called_once_with(ignore_permissions=True)

    def test_completed_calibration_requires_certificate(self):
        doc = frappe._dict(
            equipment="EQ-1",
            service_date="2026-12-17",
            service_type="Calibration",
            result="Completed",
            next_due_date=None,
            certificate_file=None,
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(equipment_status="In Service")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentServiceVisit.validate(doc)


if __name__ == "__main__":
    unittest.main()
