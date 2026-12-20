# ruff: noqa: I001

import unittest
from unittest.mock import Mock, patch

import frappe
from lumivara.equipment_service.due_alerts import generate_equipment_due_alerts


class TestEquipmentDueAlerts(unittest.TestCase):
    def test_creates_due_and_overdue_alerts(self):
        equipment = [
            frappe._dict(
                name="LEQ-1",
                next_pm_date="2026-12-19",
                calibration_due_date="2026-12-20",
            )
        ]
        inserted = []

        def fake_get_doc(values):
            doc = frappe._dict(values)
            doc.insert = Mock()
            inserted.append(doc)
            return doc

        with (
            patch("frappe.get_all", return_value=equipment),
            patch("frappe.db.exists", return_value=False),
            patch("frappe.get_doc", side_effect=fake_get_doc),
            patch("frappe.utils.getdate", side_effect=lambda value=None: value or "2026-12-20"),
        ):
            count = generate_equipment_due_alerts("2026-12-20")

        self.assertEqual(count, 2)
        self.assertEqual(
            {doc.due_type for doc in inserted},
            {"Preventive Maintenance", "Calibration"},
        )
        self.assertTrue(all(doc.status == "Open" for doc in inserted))
        self.assertTrue(all(doc.insert.call_args.kwargs["ignore_permissions"] for doc in inserted))

    def test_does_not_duplicate_existing_open_alert(self):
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
            patch("frappe.utils.getdate", side_effect=lambda value=None: value or "2026-12-20"),
        ):
            count = generate_equipment_due_alerts("2026-12-20")

        self.assertEqual(count, 0)
        get_doc.assert_not_called()

    def test_ignores_future_due_dates(self):
        equipment = [
            frappe._dict(
                name="LEQ-1",
                next_pm_date="2026-12-21",
                calibration_due_date="2027-01-01",
            )
        ]
        with (
            patch("frappe.get_all", return_value=equipment),
            patch("frappe.db.exists") as exists,
            patch("frappe.get_doc") as get_doc,
            patch("frappe.utils.getdate", side_effect=lambda value=None: value or "2026-12-20"),
        ):
            count = generate_equipment_due_alerts("2026-12-20")

        self.assertEqual(count, 0)
        exists.assert_not_called()
        get_doc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
