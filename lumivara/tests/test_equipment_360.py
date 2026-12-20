# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.equipment_service.report.equipment_360.equipment_360 import execute


class TestEquipment360Report(unittest.TestCase):
    def _run(self, due_only=0):
        equipment = frappe._dict(
            name="LEQ-00001",
            serial_no="SN-001",
            item_code="PUMP-1",
            customer="CUST-1",
            installation_site="Plant A",
            equipment_status="Installed",
            commissioned_on="2026-01-01",
            warranty_until="2027-01-01",
            next_pm_date="2026-12-25",
            calibration_due_date="2027-01-15",
        )
        records = {
            "Lumivara Equipment Registry": [equipment],
            "Lumivara Equipment Service Visit": [
                frappe._dict(
                    equipment="LEQ-00001",
                    service_date="2026-12-10",
                    service_cost_total=500,
                    parts_cost_total=200,
                ),
                frappe._dict(
                    equipment="LEQ-00001",
                    service_date="2026-11-10",
                    service_cost_total=300,
                    parts_cost_total=100,
                ),
            ],
            "Lumivara Installation Handover": [
                frappe._dict(
                    name="LEIH-00001",
                    equipment="LEQ-00001",
                    installed_on="2025-12-30",
                    commissioned_on="2026-01-01",
                    handover_status="Handed Over",
                )
            ],
            "Lumivara Commissioning Checklist Item": [
                frappe._dict(parent="LEIH-00001", is_required=1, result="Pass")
            ],
            "Lumivara Commissioning Checklist Item": [
                frappe._dict(parent="LEIH-00001", is_required=1, result="Pass"),
                frappe._dict(parent="LEIH-00001", is_required=1, result="Fail"),
                frappe._dict(parent="LEIH-00001", is_required=0, result="Pass"),
            ],
            "Lumivara Warranty Registration": [
                frappe._dict(
                    equipment="LEQ-00001",
                    warranty_start="2026-01-01",
                    warranty_end="2027-01-01",
                    warranty_status="Active",
                )
            ],
            "Lumivara Warranty Claim": [
                frappe._dict(
                    equipment="LEQ-00001",
                    name="LEWC-1",
                    claim_status="Under Review",
                )
            ],
            "Lumivara Service Contract": [
                frappe._dict(
                    equipment="LEQ-00001",
                    contract_reference="AMC-1",
                    sla_response_hours=24,
                    start_date="2026-01-01",
                    end_date="2027-01-01",
                )
            ],
            "Lumivara PM Schedule": [
                frappe._dict(equipment="LEQ-00001", next_due_date="2026-12-19")
            ],
            "Lumivara Calibration Record": [
                frappe._dict(
                    equipment="LEQ-00001",
                    calibration_date="2026-06-01",
                    next_due_date="2027-06-01",
                    result="Pass",
                    certificate_number="CAL-1",
                )
            ],
            "Lumivara Equipment Due Alert": [
                frappe._dict(
                    equipment="LEQ-00001",
                    due_type="Preventive Maintenance",
                    due_date="2026-12-19",
                )
            ],
        }

        def fake_get_all(doctype, filters=None, fields=None, **kwargs):
            if doctype == "Lumivara Equipment Service Visit":
                self.assertEqual(filters["result"], "Completed")
            return records.get(doctype, [])

        with (
            patch("frappe.get_all", side_effect=fake_get_all),
            patch("frappe.utils.getdate", return_value="2026-12-20"),
        ):
            return execute({"due_only": due_only})

    def test_equipment_360_aggregates_full_lifecycle(self):
        columns, rows = self._run()
        self.assertGreaterEqual(len(columns), 20)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["handover_status"], "Handed Over")
        self.assertEqual(row["required_checklist_items"], 2)
        self.assertEqual(row["passed_checklist_items"], 1)
        self.assertEqual(row["warranty_status"], "Active")
        self.assertEqual(row["open_claims"], 1)
        self.assertEqual(row["active_contract"], "AMC-1")
        self.assertEqual(row["service_visit_count"], 2)
        self.assertEqual(row["last_service_date"], "2026-12-10")
        self.assertEqual(row["active_pm_schedules"], 1)
        self.assertEqual(row["calibration_result"], "Pass")
        self.assertEqual(row["open_due_alerts"], 1)
        self.assertEqual(row["lifetime_parts_cost"], 300)
        self.assertEqual(row["lifetime_service_cost"], 800)

    def test_due_only_includes_due_pm_and_open_alerts(self):
        _, rows = self._run(due_only=1)
        self.assertEqual([row["equipment"] for row in rows], ["LEQ-00001"])

    def test_empty_registry_returns_no_rows(self):
        with patch("frappe.get_all", return_value=[]):
            _, rows = execute({})
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
