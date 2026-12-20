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
from lumivara.equipment_service.doctype.lumivara_warranty_registration.lumivara_warranty_registration import (
    LumivaraWarrantyRegistration,
)
from lumivara.equipment_service.doctype.lumivara_warranty_claim.lumivara_warranty_claim import (
    LumivaraWarrantyClaim,
)
from lumivara.equipment_service.doctype.lumivara_pm_schedule.lumivara_pm_schedule import (
    LumivaraPMSchedule,
    sync_equipment_next_pm_date,
)
from lumivara.equipment_service.doctype.lumivara_calibration_record.lumivara_calibration_record import (
    LumivaraCalibrationRecord,
)
from lumivara.equipment_service.doctype.lumivara_equipment_due_alert.lumivara_equipment_due_alert import (
    LumivaraEquipmentDueAlert,
)
from lumivara.equipment_service.doctype.lumivara_service_contract.lumivara_service_contract import (
    LumivaraServiceContract,
)
from lumivara.equipment_service.doctype.lumivara_installation_handover.lumivara_installation_handover import (
    LumivaraInstallationHandover,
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
        permissions = {
            role: {row.permlevel for row in meta.permissions if row.role == role and row.read}
            for role in ("Maintenance User", "Maintenance Manager", "System Manager")
        }
        self.assertEqual(permissions["Maintenance User"], {0})
        self.assertEqual(permissions["Maintenance Manager"], {0, 1})
        self.assertEqual(permissions["System Manager"], {0, 1})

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


class TestInstallationHandover(unittest.TestCase):
    def _base_doc(self, **overrides):
        values = {
            "equipment": "EQ-1",
            "serial_no": None,
            "item_code": None,
            "customer": None,
            "installation_site": None,
            "installed_on": "2026-12-18",
            "commissioned_on": "2026-12-19",
            "technician": "tech@example.com",
            "source_purchase_order": None,
            "source_delivery_note": None,
            "commissioning_checklist": [],
            "handover_status": "Draft",
            "handover_to_name": None,
            "handover_date": None,
            "handover_signature": None,
            "handover_approved_by": None,
            "handover_approved_on": None,
            "handover_notes": None,
        }
        values.update(overrides)
        return frappe._dict(values)

    def _equipment(self, status="Planned"):
        return frappe._dict(
            equipment_status=status,
            serial_no="SN-1",
            item_code="ITEM-1",
            customer="CUST-1",
            installation_site="Hospital A",
        )

    def test_new_installation_handover_must_start_in_draft(self):
        doc = self._base_doc(handover_status="Handed Over")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=self._equipment()),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_retired_equipment_cannot_be_installed_or_handed_over(self):
        doc = self._base_doc()
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=self._equipment("Retired")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_commissioning_date_cannot_precede_installation(self):
        doc = self._base_doc(commissioned_on="2026-12-17")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=self._equipment()),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_invalid_status_jump_is_rejected(self):
        doc = self._base_doc(handover_status="Handed Over")
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(handover_status="Draft")
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=self._equipment()),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_required_checklist_failure_blocks_handover(self):
        doc = self._base_doc(
            handover_status="Handed Over",
            source_delivery_note="DN-1",
            commissioning_checklist=[
                frappe._dict(
                    checklist_item="Electrical safety",
                    is_required=1,
                    result="Fail",
                    notes="",
                )
            ],
            handover_to_name="Customer Representative",
            handover_signature="/private/files/signature.png",
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(handover_status="Ready for Handover")
        )
        delivery_note = frappe._dict(
            docstatus=1,
            customer="CUST-1",
            items=[frappe._dict(item_code="ITEM-1")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[self._equipment(), delivery_note]),
            patch("frappe.get_roles", return_value=["Maintenance Manager"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_not_applicable_required_check_needs_explanation(self):
        doc = self._base_doc(
            handover_status="Handed Over",
            source_delivery_note="DN-1",
            commissioning_checklist=[
                frappe._dict(
                    checklist_item="Mains connection",
                    is_required=1,
                    result="Not Applicable",
                    notes=" ",
                )
            ],
            handover_to_name="Customer Representative",
            handover_signature="/private/files/signature.png",
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(handover_status="Ready for Handover")
        )
        delivery_note = frappe._dict(
            docstatus=1,
            customer="CUST-1",
            items=[frappe._dict(item_code="ITEM-1")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[self._equipment(), delivery_note]),
            patch("frappe.get_roles", return_value=["Maintenance Manager"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_delivery_note_must_match_customer_and_item(self):
        doc = self._base_doc(source_delivery_note="DN-1")
        delivery_note = frappe._dict(
            docstatus=1,
            customer="OTHER-CUSTOMER",
            items=[frappe._dict(item_code="ITEM-1")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[self._equipment(), delivery_note]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_only_maintenance_manager_can_approve_handover(self):
        doc = self._base_doc(
            handover_status="Handed Over",
            source_delivery_note="DN-1",
            commissioning_checklist=[
                frappe._dict(
                    checklist_item="Electrical safety",
                    is_required=1,
                    result="Pass",
                    notes="Passed",
                )
            ],
            handover_to_name="Customer Representative",
            handover_signature="/private/files/signature.png",
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(handover_status="Ready for Handover")
        )
        delivery_note = frappe._dict(
            docstatus=1,
            customer="CUST-1",
            items=[frappe._dict(item_code="ITEM-1")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[self._equipment(), delivery_note]),
            patch("frappe.get_roles", return_value=["Maintenance User"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_approved_handover_makes_signature_file_private(self):
        file_doc = frappe._dict(is_private=0)
        file_doc.save = unittest.mock.Mock()
        doc = self._base_doc(
            handover_status="Handed Over",
            source_delivery_note="DN-1",
            commissioning_checklist=[
                frappe._dict(
                    checklist_item="Electrical safety",
                    is_required=1,
                    result="Pass",
                    notes="Passed",
                )
            ],
            handover_to_name="Customer Representative",
            handover_signature="/files/signature.png",
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(handover_status="Ready for Handover")
        )
        delivery_note = frappe._dict(
            docstatus=1,
            customer="CUST-1",
            items=[frappe._dict(item_code="ITEM-1")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch(
                "frappe.get_doc",
                side_effect=[self._equipment(), delivery_note, file_doc],
            ),
            patch("frappe.get_roles", return_value=["Maintenance Manager"]),
            patch("frappe.utils.nowdate", return_value="2026-12-20"),
            patch(
                "frappe.utils.now_datetime",
                return_value="2026-12-20 10:00:00",
            ),
        ):
            LumivaraInstallationHandover.validate(doc)
        self.assertEqual(file_doc.is_private, 1)
        file_doc.save.assert_called_once_with(ignore_permissions=True)
        self.assertEqual(doc.handover_date, "2026-12-20")
        self.assertEqual(doc.handover_approved_by, frappe.session.user)

    def test_completed_handover_is_immutable(self):
        doc = self._base_doc(handover_status="Handed Over")
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(handover_status="Handed Over")
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=self._equipment()),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_purchase_order_must_contain_equipment_item(self):
        doc = self._base_doc(source_purchase_order="PO-1")
        purchase_order = frappe._dict(
            docstatus=1,
            items=[frappe._dict(item_code="OTHER-ITEM")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[self._equipment(), purchase_order]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraInstallationHandover.validate(doc)

    def test_approved_handover_marks_registry_installed(self):
        doc = self._base_doc(
            handover_status="Handed Over",
            commissioned_on="2026-12-19",
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(handover_status="Ready for Handover")
        )
        with patch("frappe.db.set_value") as set_value:
            LumivaraInstallationHandover.on_update(doc)
        set_value.assert_called_once_with(
            "Lumivara Equipment Registry",
            "EQ-1",
            {
                "commissioned_on": "2026-12-19",
                "equipment_status": "Installed",
            },
        )


class TestWarrantyLifecycle(unittest.TestCase):
    def test_warranty_requires_submitted_delivery_note(self):
        doc = frappe._dict(
            equipment="EQ-1",
            source_delivery_note="DN-1",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
            warranty_provider="Principal",
            coverage_terms="Parts and labor",
            warranty_status="Active",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch(
                "frappe.get_doc",
                side_effect=[
                    frappe._dict(
                        serial_no="SN-1",
                        item_code="ITEM-1",
                        customer="CUST-1",
                    ),
                    frappe._dict(docstatus=0),
                ],
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraWarrantyRegistration.validate(doc)

    def test_warranty_delivery_note_must_match_customer_and_item(self):
        doc = frappe._dict(
            equipment="EQ-1",
            source_delivery_note="DN-1",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
            warranty_provider="Principal",
            coverage_terms="Parts and labor",
            warranty_status="Active",
        )
        delivery_note = frappe._dict(
            docstatus=1,
            customer="OTHER-CUSTOMER",
            items=[frappe._dict(item_code="OTHER-ITEM")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch(
                "frappe.get_doc",
                side_effect=[
                    frappe._dict(serial_no="SN-1", item_code="ITEM-1", customer="CUST-1"),
                    delivery_note,
                ],
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraWarrantyRegistration.validate(doc)

    def test_expired_warranty_is_not_left_active(self):
        doc = frappe._dict(
            equipment="EQ-1",
            source_delivery_note="DN-1",
            warranty_start="2025-01-01",
            warranty_end="2025-12-31",
            warranty_provider="Principal",
            coverage_terms="Parts and labor",
            warranty_status="Active",
        )
        delivery_note = frappe._dict(
            docstatus=1,
            customer="CUST-1",
            items=[frappe._dict(item_code="ITEM-1")],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch(
                "frappe.get_doc",
                side_effect=[
                    frappe._dict(serial_no="SN-1", item_code="ITEM-1", customer="CUST-1"),
                    delivery_note,
                ],
            ),
            patch("frappe.utils.getdate", return_value="2026-12-19"),
        ):
            LumivaraWarrantyRegistration.validate(doc)
        self.assertEqual(doc.warranty_status, "Expired")

    def test_claim_date_must_be_within_active_warranty(self):
        doc = frappe._dict(
            warranty_registration="WR-1",
            claim_date="2026-12-17",
            issue_description="Device does not power on",
            claim_status="Draft",
        )
        warranty = frappe._dict(
            warranty_status="Active",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=warranty),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraWarrantyClaim.validate(doc)

    def test_claim_approval_requires_manager_role(self):
        doc = frappe._dict(
            warranty_registration="WR-1",
            claim_date="2026-12-19",
            issue_description="Device does not power on",
            claim_status="Approved",
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(claim_status="Under Review")
        )
        warranty = frappe._dict(
            warranty_status="Active",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=warranty),
            patch("frappe.get_roles", return_value=["Maintenance User"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraWarrantyClaim.validate(doc)

    def test_claim_evidence_is_private(self):
        doc = frappe._dict(
            warranty_registration="WR-1",
            claim_date="2026-12-19",
            issue_description="Device does not power on",
            claim_status="Draft",
            evidence_file="/files/evidence.png",
        )
        warranty = frappe._dict(
            warranty_status="Active",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
        )
        file_doc = frappe._dict(is_private=0)
        file_doc.save = unittest.mock.Mock()
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[warranty, file_doc]),
        ):
            LumivaraWarrantyClaim.validate(doc)
        self.assertEqual(file_doc.is_private, 1)
        file_doc.save.assert_called_once_with(ignore_permissions=True)

    def test_new_claim_starts_calendar_hour_sla_from_creation(self):
        doc = frappe._dict(
            warranty_registration="WR-1",
            claim_date="2026-12-19",
            issue_description="Device does not power on",
            claim_status="Draft",
        )
        warranty = frappe._dict(
            equipment="EQ-1",
            warranty_status="Active",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
        )
        contract = frappe._dict(name="SC-1", sla_response_hours=4)
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=warranty),
            patch("frappe.get_all", return_value=[contract]),
            patch("frappe.utils.now_datetime", return_value="2026-12-20 10:00:00"),
            patch(
                "frappe.utils.add_to_date",
                return_value="2026-12-20 14:00:00",
            ) as add_to_date,
        ):
            LumivaraWarrantyClaim.validate(doc)
        self.assertEqual(doc.sla_started_on, "2026-12-20 10:00:00")
        self.assertEqual(doc.sla_due_on, "2026-12-20 14:00:00")
        self.assertEqual(doc.sla_response_status, "Pending")
        add_to_date.assert_called_once_with("2026-12-20 10:00:00", hours=4.0, as_datetime=True)

    def test_first_response_records_within_calendar_hour_sla(self):
        doc = frappe._dict(
            warranty_registration="WR-1",
            claim_date="2026-12-19",
            issue_description="Device does not power on",
            claim_status="Under Review",
            sla_due_on="2026-12-20 14:00:00",
            first_response_on=None,
            first_response_by=None,
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(claim_status="Submitted")
        )
        warranty = frappe._dict(
            equipment="EQ-1",
            warranty_status="Active",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=warranty),
            patch("frappe.utils.now_datetime", return_value="2026-12-20 13:00:00"),
            patch("frappe.session", user="maintenance.manager@example.test"),
        ):
            LumivaraWarrantyClaim.validate(doc)
        self.assertEqual(doc.first_response_on, "2026-12-20 13:00:00")
        self.assertEqual(doc.first_response_by, "maintenance.manager@example.test")
        self.assertEqual(doc.sla_response_status, "Within SLA")

    def test_first_response_marks_breached_calendar_hour_sla(self):
        doc = frappe._dict(
            warranty_registration="WR-1",
            claim_date="2026-12-19",
            issue_description="Device does not power on",
            claim_status="Under Review",
            sla_due_on="2026-12-20 14:00:00",
        )
        doc.get_doc_before_save = unittest.mock.Mock(
            return_value=frappe._dict(claim_status="Submitted")
        )
        warranty = frappe._dict(
            equipment="EQ-1",
            warranty_status="Active",
            warranty_start="2026-12-18",
            warranty_end="2027-12-18",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=warranty),
            patch("frappe.utils.now_datetime", return_value="2026-12-20 14:00:01"),
        ):
            LumivaraWarrantyClaim.validate(doc)
        self.assertEqual(doc.sla_response_status, "Breached")


class TestPMAndCalibrationLifecycle(unittest.TestCase):
    def _included_pm_visit(self, allowance, used=0):
        doc = frappe._dict(
            equipment="EQ-1",
            service_date="2026-12-19",
            service_type="Preventive Maintenance",
            pm_schedule="PM-1",
            service_contract="SC-1",
            pm_included=1,
            result="Completed",
            next_due_date="2027-12-19",
            labor_hours=0,
            labor_rate=0,
            travel_cost=0,
            service_parts=[],
        )
        equipment = frappe._dict(equipment_status="Installed")
        contract = frappe._dict(
            equipment="EQ-1",
            contract_status="Active",
            start_date="2026-01-01",
            end_date="2027-12-31",
            included_pm_visits=allowance,
        )
        schedule = frappe._dict(equipment="EQ-1", is_active=1)
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[equipment, contract, schedule]),
            patch(
                "frappe.db.sql",
                side_effect=[
                    [frappe._dict(included_pm_visits=allowance)],
                    [frappe._dict(name=f"USED-{i}") for i in range(used)],
                ],
            ) as sql,
            patch.object(LumivaraEquipmentServiceVisit, "_validate_service_parts"),
        ):
            LumivaraEquipmentServiceVisit.validate(doc)
        return sql

    def test_included_pm_visit_uses_current_read_after_contract_lock(self):
        sql = self._included_pm_visit(allowance=1, used=0)
        self.assertEqual(sql.call_count, 2)
        sql.assert_any_call(
            "SELECT included_pm_visits FROM `tabLumivara Service Contract` "
            "WHERE name = %s FOR UPDATE",
            ("SC-1",),
            as_dict=True,
        )
        sql.assert_any_call(
            "SELECT name FROM `tabLumivara Equipment Service Visit` "
            "WHERE service_contract = %s "
            "AND service_type = %s AND pm_included = 1 AND result = %s FOR UPDATE",
            ("SC-1", "Preventive Maintenance", "Completed"),
            as_dict=True,
        )

    def test_included_pm_visit_rejects_when_current_read_reaches_allowance(self):
        with self.assertRaises(frappe.ValidationError):
            self._included_pm_visit(allowance=1, used=1)

    def test_zero_included_pm_allowance_rejects_included_visit(self):
        doc = frappe._dict(
            equipment="EQ-1",
            service_date="2026-12-19",
            service_type="Preventive Maintenance",
            pm_schedule="PM-1",
            service_contract="SC-1",
            pm_included=1,
            result="Completed",
            next_due_date="2027-12-19",
            labor_hours=0,
            labor_rate=0,
            travel_cost=0,
            service_parts=[],
        )
        equipment = frappe._dict(equipment_status="Installed")
        contract = frappe._dict(
            equipment="EQ-1",
            contract_status="Active",
            start_date="2026-01-01",
            end_date="2027-12-31",
            included_pm_visits=0,
        )
        schedule = frappe._dict(equipment="EQ-1", is_active=1)
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[equipment, contract, schedule]),
            patch(
                "frappe.db.sql",
                return_value=[frappe._dict(included_pm_visits=0)],
            ),
            patch.object(LumivaraEquipmentServiceVisit, "_validate_service_parts"),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentServiceVisit.validate(doc)

    def test_pm_schedule_requires_positive_interval(self):
        doc = frappe._dict(
            equipment="EQ-1",
            schedule_name="Annual PM",
            frequency_days=0,
            next_due_date="2027-01-01",
            is_active=1,
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(equipment_status="Installed")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraPMSchedule.validate(doc)

    def test_retired_equipment_cannot_have_active_pm_schedule(self):
        doc = frappe._dict(
            equipment="EQ-1",
            schedule_name="Annual PM",
            frequency_days=365,
            next_due_date="2027-01-01",
            is_active=1,
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(equipment_status="Retired")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraPMSchedule.validate(doc)

    def test_pm_schedule_syncs_equipment_due_date(self):
        doc = frappe._dict(
            equipment="EQ-1",
            next_due_date="2027-01-01",
            is_active=1,
        )
        with (
            patch("frappe.get_all", return_value=[frappe._dict(next_due_date="2027-01-01")]),
            patch("frappe.db.set_value") as set_value,
        ):
            LumivaraPMSchedule.on_update(doc)
        set_value.assert_called_once_with(
            "Lumivara Equipment Registry", "EQ-1", "next_pm_date", "2027-01-01"
        )

    def test_pm_schedule_clears_registry_date_when_no_active_schedules(self):
        with (
            patch("frappe.get_all", return_value=[]),
            patch("frappe.db.set_value") as set_value,
        ):
            self.assertIsNone(sync_equipment_next_pm_date("EQ-1"))
        set_value.assert_called_once_with(
            "Lumivara Equipment Registry", "EQ-1", "next_pm_date", None
        )

    def test_passing_calibration_requires_certificate(self):
        doc = frappe._dict(
            equipment="EQ-1",
            calibration_date="2026-12-18",
            next_due_date="2027-12-18",
            calibration_provider="Accredited Lab",
            certificate_number="CAL-001",
            result="Pass",
            certificate_file=None,
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(equipment_status="Installed")),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraCalibrationRecord.validate(doc)

    def test_calibration_certificate_is_private(self):
        doc = frappe._dict(
            equipment="EQ-1",
            calibration_date="2026-12-18",
            next_due_date="2027-12-18",
            calibration_provider="Accredited Lab",
            certificate_number="CAL-001",
            result="Pass",
            certificate_file="/files/calibration.pdf",
        )
        equipment = frappe._dict(equipment_status="Installed")
        file_doc = frappe._dict(is_private=0)
        file_doc.save = unittest.mock.Mock()
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", side_effect=[equipment, file_doc]),
        ):
            LumivaraCalibrationRecord.validate(doc)
        self.assertEqual(file_doc.is_private, 1)
        file_doc.save.assert_called_once_with(ignore_permissions=True)

    def test_passing_calibration_updates_registry_due_date(self):
        doc = frappe._dict(
            equipment="EQ-1",
            result="Pass",
            next_due_date="2027-12-18",
        )
        with patch("frappe.db.set_value") as set_value:
            LumivaraCalibrationRecord.on_update(doc)
        set_value.assert_called_once_with(
            "Lumivara Equipment Registry",
            "EQ-1",
            "calibration_due_date",
            "2027-12-18",
        )

    def test_resolving_due_alert_sets_audit_fields(self):
        doc = frappe._dict(status="Resolved", resolved_on=None, resolved_by=None)
        with (
            patch("frappe.utils.now_datetime", return_value="2026-12-19 10:00:00"),
            patch("frappe.session", user="manager@example.com"),
        ):
            LumivaraEquipmentDueAlert.validate(doc)
        self.assertEqual(doc.resolved_on, "2026-12-19 10:00:00")
        self.assertEqual(doc.resolved_by, "manager@example.com")

    def test_reopening_due_alert_clears_resolution_audit_fields(self):
        doc = frappe._dict(
            status="Open",
            resolved_on="2026-12-19 10:00:00",
            resolved_by="manager@example.com",
        )
        LumivaraEquipmentDueAlert.validate(doc)
        self.assertIsNone(doc.resolved_on)
        self.assertIsNone(doc.resolved_by)

    def test_preventive_visit_requires_active_matching_schedule(self):
        doc = frappe._dict(
            equipment="EQ-1",
            service_date="2026-12-19",
            service_type="Preventive Maintenance",
            pm_schedule="PM-1",
            result="Completed",
            next_due_date="2027-12-19",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch(
                "frappe.get_doc",
                side_effect=[
                    frappe._dict(equipment_status="Installed"),
                    frappe._dict(equipment="OTHER-EQ", is_active=1),
                ],
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentServiceVisit.validate(doc)

    def test_completed_preventive_visit_updates_schedule_and_registry(self):
        doc = frappe._dict(
            equipment="EQ-1",
            service_type="Preventive Maintenance",
            result="Completed",
            pm_schedule="PM-1",
            service_date="2026-12-19",
            next_due_date="2027-12-19",
        )
        with (
            patch("frappe.get_all", return_value=[frappe._dict(next_due_date="2027-12-19")]),
            patch("frappe.db.set_value") as set_value,
        ):
            LumivaraEquipmentServiceVisit.on_update(doc)
        self.assertEqual(set_value.call_count, 2)
        set_value.assert_any_call(
            "Lumivara PM Schedule",
            "PM-1",
            {"last_service_date": "2026-12-19", "next_due_date": "2027-12-19"},
        )
        set_value.assert_any_call(
            "Lumivara Equipment Registry", "EQ-1", "next_pm_date", "2027-12-19"
        )


class TestServiceContractsAndCosting(unittest.TestCase):
    def test_active_service_contract_dates_cannot_overlap(self):
        doc = frappe._dict(
            equipment="EQ-1",
            start_date="2026-12-01",
            end_date="2027-11-30",
            sla_response_hours=24,
            included_pm_visits=2,
            contract_status="Active",
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc", return_value=frappe._dict(equipment_status="Installed")),
            patch(
                "frappe.get_all",
                return_value=[
                    frappe._dict(
                        name="CONTRACT-OLD",
                        start_date="2026-01-01",
                        end_date="2027-01-31",
                    )
                ],
            ),
            patch("frappe.utils.getdate", side_effect=lambda value=None: value or "2026-12-19"),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraServiceContract.validate(doc)

    def test_service_part_cost_comes_from_submitted_material_issue(self):
        doc = frappe._dict(
            equipment="EQ-1",
            service_date="2026-12-19",
            service_type="Inspection",
            result="Completed",
            service_contract=None,
            service_parts=[
                frappe._dict(
                    stock_entry="MAT-ISSUE-1",
                    stock_entry_detail="ROW-1",
                    item_code="FILTER-1",
                    warehouse="Stores - TC",
                    qty=2,
                )
            ],
            labor_hours=1.5,
            labor_rate=200,
            travel_cost=50,
        )
        stock_entry = frappe._dict(
            docstatus=1,
            purpose="Material Issue",
            items=[
                frappe._dict(
                    name="ROW-1",
                    item_code="FILTER-1",
                    s_warehouse="Stores - TC",
                    qty=2,
                    basic_rate=75,
                )
            ],
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.sql", return_value=[]),
            patch(
                "frappe.get_doc",
                side_effect=[
                    frappe._dict(equipment_status="Installed"),
                    stock_entry,
                ],
            ),
        ):
            LumivaraEquipmentServiceVisit.validate(doc)
        self.assertEqual(doc.parts_cost_total, 150)
        self.assertEqual(doc.labor_cost_total, 300)
        self.assertEqual(doc.service_cost_total, 500)

    def test_service_parts_allow_cumulative_partial_allocation_within_issue_qty(self):
        doc = frappe._dict(
            name="VISIT-2",
            service_parts=[
                frappe._dict(
                    stock_entry="MAT-ISSUE-1",
                    stock_entry_detail="ROW-1",
                    item_code="FILTER-1",
                    warehouse="Stores - TC",
                    qty=3,
                )
            ],
            labor_hours=0,
            labor_rate=0,
            travel_cost=0,
        )
        stock_entry = frappe._dict(
            docstatus=1,
            purpose="Material Issue",
            items=[
                frappe._dict(
                    name="ROW-1",
                    item_code="FILTER-1",
                    s_warehouse="Stores - TC",
                    qty=5,
                    basic_rate=75,
                )
            ],
        )
        with (
            patch("frappe.db.sql", return_value=[frappe._dict(qty=2)]),
            patch("frappe.get_doc", return_value=stock_entry),
        ):
            LumivaraEquipmentServiceVisit._validate_service_parts(doc)
        self.assertEqual(doc.parts_cost_total, 225)

    def test_service_parts_reject_cumulative_overconsumption(self):
        doc = frappe._dict(
            name="VISIT-2",
            service_parts=[
                frappe._dict(
                    stock_entry="MAT-ISSUE-1",
                    stock_entry_detail="ROW-1",
                    item_code="FILTER-1",
                    warehouse="Stores - TC",
                    qty=4,
                )
            ],
            labor_hours=0,
            labor_rate=0,
            travel_cost=0,
        )
        stock_entry = frappe._dict(
            docstatus=1,
            purpose="Material Issue",
            items=[
                frappe._dict(
                    name="ROW-1",
                    item_code="FILTER-1",
                    s_warehouse="Stores - TC",
                    qty=5,
                    basic_rate=75,
                )
            ],
        )
        with (
            patch("frappe.db.sql", return_value=[frappe._dict(qty=2)]),
            patch("frappe.get_doc", return_value=stock_entry),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentServiceVisit._validate_service_parts(doc)

    def test_service_part_requires_submitted_material_issue(self):
        doc = frappe._dict(
            service_parts=[
                frappe._dict(
                    stock_entry="MAT-ISSUE-1",
                    stock_entry_detail="ROW-1",
                    item_code="FILTER-1",
                    warehouse="Stores - TC",
                    qty=1,
                )
            ],
            labor_hours=0,
            labor_rate=0,
            travel_cost=0,
        )
        with (
            patch("frappe.db.sql", return_value=[]),
            patch(
                "frappe.get_doc",
                return_value=frappe._dict(docstatus=0, purpose="Material Issue", items=[]),
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraEquipmentServiceVisit._validate_service_parts(doc)

    def test_material_issue_is_locked_before_allocation_read(self):
        doc = frappe._dict(
            name="VISIT-LOCK",
            service_parts=[
                frappe._dict(
                    stock_entry="MAT-ISSUE-LOCK",
                    stock_entry_detail="ROW-LOCK",
                    item_code="FILTER-1",
                    warehouse="Stores - TC",
                    qty=1,
                )
            ],
            labor_hours=0,
            labor_rate=0,
            travel_cost=0,
        )
        stock_entry = frappe._dict(
            docstatus=1,
            purpose="Material Issue",
            items=[
                frappe._dict(
                    name="ROW-LOCK",
                    item_code="FILTER-1",
                    s_warehouse="Stores - TC",
                    qty=5,
                    basic_rate=75,
                )
            ],
        )
        with (
            patch("frappe.db.sql") as lock_row,
            patch("frappe.get_doc", return_value=stock_entry),
        ):
            LumivaraEquipmentServiceVisit._validate_service_parts(doc)

        self.assertEqual(len(lock_row.call_args_list), 2)
        self.assertIn("FOR UPDATE", lock_row.call_args_list[0].args[0])
        self.assertIn("tabLumivara Service Part Consumption", lock_row.call_args_list[1].args[0])
        lock_row.assert_any_call(
            "SELECT name FROM `tabStock Entry` WHERE name = %s FOR UPDATE",
            ("MAT-ISSUE-LOCK",),
        )


if __name__ == "__main__":
    unittest.main()
