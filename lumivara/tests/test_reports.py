# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.inventory_control.report.lumivara_batch_traceability.lumivara_batch_traceability import (
    execute as trace_execute,
)
from lumivara.inventory_control.report.lumivara_fefo_pick_list.lumivara_fefo_pick_list import (
    execute as fefo_execute,
)
from lumivara.inventory_control.report.lumivara_recall_impact.lumivara_recall_impact import (
    execute as recall_execute,
)


class TestFEFOPickListReport(unittest.TestCase):
    def test_rows_are_cumulative_and_flag_the_covering_batch(self):
        batches = [
            {
                "batch_no": "B-1",
                "expiry_date": "2027-01-01",
                "available_qty": 5.0,
                "quality_status": "Released",
            },
            {
                "batch_no": "B-2",
                "expiry_date": "2027-02-01",
                "available_qty": 10.0,
                "quality_status": "Released",
            },
        ]
        with patch(
            "lumivara.inventory_control.report.lumivara_fefo_pick_list.lumivara_fefo_pick_list.get_fefo_batches",
            return_value=batches,
        ):
            _, data, message = fefo_execute(
                {"item_code": "ITEM-1", "warehouse": "WH-1", "required_qty": 12}
            )
        self.assertEqual([row["batch_no"] for row in data], ["B-1", "B-2"])
        self.assertEqual(data[0]["cumulative_qty"], 5.0)
        self.assertEqual(data[1]["cumulative_qty"], 15.0)
        self.assertEqual(data[0]["covers_required"], 0)
        self.assertEqual(data[1]["covers_required"], 1)
        self.assertTrue(message)

    def test_item_and_warehouse_are_required(self):
        _, data, _ = fefo_execute({"item_code": "ITEM-1"})
        self.assertEqual(data, [])


class TestBatchTraceabilityReport(unittest.TestCase):
    def _run_trace(self, legacy_delivery_note_rows):
        entries = [
            frappe._dict(parent="SBB-1", qty=3.0, warehouse="WH-1"),
            frappe._dict(parent="SBB-2", qty=4.0, warehouse="WH-1"),
        ]
        parents = [
            frappe._dict(
                name="SBB-1",
                voucher_type="Delivery Note",
                voucher_no="DN-1",
                type_of_transaction="Outward",
                posting_date="2026-12-01",
                voucher_detail_no="DNI-1",
            ),
            frappe._dict(
                name="SBB-2",
                voucher_type="Delivery Note",
                voucher_no="DN-1",
                type_of_transaction="Outward",
                posting_date="2026-12-01",
                voucher_detail_no="DNI-2",
            ),
        ]

        def fake_get_all(doctype, filters=None, fields=None, **kwargs):
            if doctype == "Serial and Batch Entry":
                return entries
            if doctype == "Serial and Batch Bundle":
                return parents
            if doctype == "Delivery Note Item":
                return legacy_delivery_note_rows
            if doctype == "Sales Invoice Item":
                return []
            if doctype == "Purchase Receipt Item":
                return [frappe._dict(parent="PR-1", qty=2.0, warehouse="WH-1", item_code="ITEM-9")]
            if doctype == "Purchase Invoice Item":
                return []
            raise AssertionError(doctype)

        def fake_get_value(doctype, name=None, fieldname=None, **kwargs):
            if doctype == "Delivery Note Item" and fieldname == "item_code":
                return {"DNI-1": "ITEM-1", "DNI-2": "ITEM-2"}.get(name)
            if doctype == "Delivery Note" and fieldname == "docstatus":
                return 1
            if doctype == "Delivery Note" and fieldname == "customer":
                return "CUST-1"
            if doctype == "Delivery Note" and fieldname == "posting_date":
                return "2026-12-01"
            if doctype == "Purchase Receipt" and fieldname == "docstatus":
                return 1
            if doctype == "Purchase Receipt" and fieldname == "posting_date":
                return "2026-11-20"
            if doctype == "Purchase Receipt" and fieldname == "supplier":
                return "SUP-1"
            if doctype == "Lumivara Batch Quality Control":
                return "Released"
            return None

        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_all", side_effect=fake_get_all),
            patch("frappe.db.get_value", side_effect=fake_get_value),
        ):
            _, data, message = trace_execute({"batch_no": "B-1"})
        return data, message

    def test_combines_bundle_and_legacy_movements_without_double_counting(self):
        data, message = self._run_trace([])
        self.assertEqual(
            [
                (row["voucher_no"], row["item_code"], row["qty"], row["direction"], row["source"])
                for row in data
            ],
            [
                ("PR-1", "ITEM-9", 2.0, "In", "Legacy Field"),
                ("DN-1", "ITEM-1", 3.0, "Out", "Bundle"),
                ("DN-1", "ITEM-2", 4.0, "Out", "Bundle"),
            ],
        )
        self.assertTrue(
            all(row["party"] == "CUST-1" for row in data if row["voucher_no"] == "DN-1")
        )
        self.assertTrue(all(row["qc_status"] == "Released" for row in data))
        self.assertIn("Released", message)

    def test_legacy_duplicate_of_bundle_movement_is_suppressed(self):
        legacy = [
            frappe._dict(parent="DN-1", qty=3.0, warehouse="WH-1", item_code="ITEM-1"),
        ]
        data, _ = self._run_trace(legacy)
        self.assertEqual(
            [(row["voucher_no"], row["item_code"], row["qty"], row["source"]) for row in data],
            [
                ("PR-1", "ITEM-9", 2.0, "Legacy Field"),
                ("DN-1", "ITEM-1", 3.0, "Bundle"),
                ("DN-1", "ITEM-2", 4.0, "Bundle"),
            ],
        )

    def test_batch_is_required(self):
        with self.assertRaises(frappe.ValidationError):
            trace_execute({})


class TestRecallImpactReport(unittest.TestCase):
    def test_summarizes_acknowledgement_and_remaining_stock(self):
        parties = [
            frappe._dict(
                parent="LRC-0001",
                party_type="Customer",
                party="CUST-1",
                delivery_note="DN-1",
                quantity_affected=5.0,
                quantity_recovered=2.0,
                acknowledged=1,
                notified_on="2026-12-10",
            ),
            frappe._dict(
                parent="LRC-0001",
                party_type="Customer",
                party="CUST-2",
                delivery_note="DN-2",
                quantity_affected=3.0,
                quantity_recovered=0.0,
                acknowledged=0,
                notified_on="2026-12-11",
            ),
        ]

        def fake_get_value(doctype, name=None, fieldname=None, **kwargs):
            if doctype == "Lumivara Recall Case" and fieldname == "batch":
                return "B-1"
            if doctype == "Batch" and fieldname == "batch_qty":
                return 4.5
            return None

        def fake_get_all(doctype, filters=None, fields=None, **kwargs):
            if doctype == "Lumivara Recall Case":
                return ["LRC-0001"]
            if doctype == "Lumivara Recall Affected Party":
                return parties
            if doctype == "Lumivara Batch Quality Control":
                return [frappe._dict(status="Recalled")]
            raise AssertionError(doctype)

        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", side_effect=fake_get_value),
            patch("frappe.get_all", side_effect=fake_get_all),
        ):
            _, data, message = recall_execute({"recall_case": "LRC-0001"})
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["recall_case"], "LRC-0001")
        self.assertEqual(data[0]["party_doctype"], "Customer")
        self.assertIn("1", message)
        self.assertIn("Recalled", message)

    def test_recall_case_is_required(self):
        _, data, _ = recall_execute({})
        self.assertEqual(data, [])


if __name__ == "__main__":
    unittest.main()
