# ruff: noqa: I001

import unittest
from datetime import date
from unittest.mock import Mock, patch

import frappe
from lumivara.equipment_service.equipment_due_alert import generate_equipment_due_alerts


class TestEquipmentDueAlertGeneration(unittest.TestCase):
    def test_creates_pm_and_calibration_alerts_within_configured_horizon(self):
        equipment = [
            frappe._dict(
                name="LEQ-1",
                next_pm_date="2026-12-25",
                calibration_due_date="2027-01-19",
            )
        ]
        inserted = []

        def fake_get_doc(values):
            doc = frappe._dict(values, name=f"LEDA-{len(inserted) + 1}")
            doc.insert = Mock(return_value=doc)
            inserted.append(doc)
            return doc

        def as_date(value=None):
            return date.fromisoformat(value) if value else date(2026, 12, 20)

        with (
            patch("frappe.get_all", return_value=equipment),
            patch("frappe.db.exists", return_value=False),
            patch("frappe.get_doc", side_effect=fake_get_doc),
            patch("frappe.utils.getdate", side_effect=as_date),
        ):
            created = generate_equipment_due_alerts(
                as_of_date="2026-12-20", alert_days=30
            )

        self.assertEqual(created, ["LEDA-1", "LEDA-2"])
        self.assertEqual(
            {row.due_type for row in inserted},
            {"Preventive Maintenance", "Calibration"},
        )

    def test_does_not_duplicate_existing_alerts(self):
        equipment = [
            frappe._dict(
                name="LEQ-1",
                next_pm_date="2026-12-20",
                calibration_due_date=None,
            )
        ]
        with (
            patch("frappe.get_all", return_value=equipment),
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_doc") as get_doc,
            patch(
                "frappe.utils.getdate",
                side_effect=lambda value=None: date.fromisoformat(value)
                if value
                else date(2026, 12, 20),
            ),
        ):
            created = generate_equipment_due_alerts(
                as_of_date="2026-12-20", alert_days=30
            )

        self.assertEqual(created, [])
        get_doc.assert_not_called()

    def test_ignores_dates_outside_alert_horizon(self):
        equipment = [
            frappe._dict(
                name="LEQ-1",
                next_pm_date="2027-02-01",
                calibration_due_date=None,
            )
        ]
        with (
            patch("frappe.get_all", return_value=equipment),
            patch("frappe.db.exists") as exists,
            patch("frappe.get_doc") as get_doc,
            patch(
                "frappe.utils.getdate",
                side_effect=lambda value=None: date.fromisoformat(value)
                if value
                else date(2026, 12, 20),
            ),
        ):
            created = generate_equipment_due_alerts(
                as_of_date="2026-12-20", alert_days=30
            )

        self.assertEqual(created, [])
        exists.assert_not_called()
        get_doc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
