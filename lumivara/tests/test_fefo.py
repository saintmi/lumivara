import unittest
from datetime import date

from lumivara.inventory_control.fefo import select_fefo_batches


class TestFefoSelection(unittest.TestCase):
    def setUp(self):
        self.candidates = [
            {
                "batch_no": "B-03",
                "warehouse": "WH-A",
                "expiry_date": "2027-03-01",
                "available_qty": 4,
                "quality_status": "Released",
            },
            {
                "batch_no": "B-01",
                "warehouse": "WH-A",
                "expiry_date": "2027-01-01",
                "available_qty": 2,
                "quality_status": "Released",
            },
            {
                "batch_no": "B-02",
                "warehouse": "WH-A",
                "expiry_date": "2027-02-01",
                "available_qty": 1,
                "quality_status": "Released",
            },
        ]

    def test_orders_by_expiry_earliest_first(self):
        result = select_fefo_batches(self.candidates, "WH-A", date(2026, 12, 17))
        self.assertEqual([row["batch_no"] for row in result], ["B-01", "B-02", "B-03"])

    def test_excludes_wrong_warehouse_empty_quarantine_recall_and_expired(self):
        rows = self.candidates + [
            {
                "batch_no": "WRONG",
                "warehouse": "WH-B",
                "expiry_date": "2027-01-01",
                "available_qty": 10,
            },
            {
                "batch_no": "EMPTY",
                "warehouse": "WH-A",
                "expiry_date": "2027-01-01",
                "available_qty": 0,
            },
            {
                "batch_no": "HOLD",
                "warehouse": "WH-A",
                "expiry_date": "2027-01-01",
                "available_qty": 5,
                "is_quarantined": True,
            },
            {
                "batch_no": "RECALL",
                "warehouse": "WH-A",
                "expiry_date": "2027-01-01",
                "available_qty": 5,
                "is_recalled": True,
            },
            {
                "batch_no": "OLD",
                "warehouse": "WH-A",
                "expiry_date": "2026-12-16",
                "available_qty": 5,
            },
        ]
        result = select_fefo_batches(rows, "WH-A", date(2026, 12, 17))
        self.assertEqual([row["batch_no"] for row in result], ["B-01", "B-02", "B-03"])

    def test_pending_quality_control_is_not_eligible(self):
        rows = self.candidates + [
            {
                "batch_no": "PENDING",
                "warehouse": "WH-A",
                "expiry_date": "2027-01-01",
                "available_qty": 5,
                "quality_status": "Pending Review",
            }
        ]
        result = select_fefo_batches(rows, "WH-A", date(2026, 12, 17))
        self.assertNotIn("PENDING", [row["batch_no"] for row in result])

    def test_non_expiring_batches_sort_after_expiring_batches(self):
        rows = self.candidates + [
            {
                "batch_no": "NO-EXP",
                "warehouse": "WH-A",
                "available_qty": 2,
                "quality_status": "Released",
            }
        ]
        result = select_fefo_batches(rows, "WH-A", date(2026, 12, 17))
        self.assertEqual(result[-1]["batch_no"], "NO-EXP")

    def test_requires_warehouse_and_as_of_date(self):
        with self.assertRaises(ValueError):
            select_fefo_batches(self.candidates, "", date(2026, 12, 17))
        with self.assertRaises(ValueError):
            select_fefo_batches(self.candidates, "WH-A", None)


if __name__ == "__main__":
    unittest.main()
