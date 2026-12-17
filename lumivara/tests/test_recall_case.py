# ruff: noqa: I001

import unittest
from unittest.mock import MagicMock, patch

import frappe
from lumivara.inventory_control.doctype.lumivara_recall_case.lumivara_recall_case import (
    LumivaraRecallCase,
)


def _recall_case(status, previous_status=None, **kwargs):
    doc = frappe._dict(
        name="LRC-0001",
        batch="BATCH-1",
        recall_reason="Contamination",
        recall_date="2026-12-17",
        status=status,
        description="",
        regulatory_reference="",
        affected_parties=[],
        batch_disabled=0,
        completed_on=kwargs.get("completed_on"),
        recovery_notes=kwargs.get("recovery_notes", ""),
    )
    if previous_status:
        doc.get_doc_before_save = lambda: frappe._dict(status=previous_status)
    else:
        doc.get_doc_before_save = lambda: None
    return doc


class TestRecallCase(unittest.TestCase):
    def test_activation_requires_authorized_role(self):
        doc = _recall_case("In Progress", "Open")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_roles", return_value=[]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraRecallCase.validate(doc)

    def test_activation_updates_existing_quality_control(self):
        doc = _recall_case("In Progress", "Open")
        qc = frappe._dict(
            name="LBQC-0001",
            batch="BATCH-1",
            status="Quarantined",
            reason="Failed QC",
            reviewed_by="reviewer",
            reviewed_on=None,
            review_notes="",
            save=MagicMock(),
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_roles", return_value=["Stock Manager"]),
            patch("frappe.get_doc", return_value=qc) as get_doc,
            patch("frappe.db.set_value") as set_value,
            patch("frappe.session", frappe._dict(user="qc-manager")),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            LumivaraRecallCase.validate(doc)
        self.assertEqual(qc.status, "Recalled")
        self.assertEqual(qc.reason, "Failed QC")
        self.assertEqual(doc.batch_disabled, 1)
        qc.save.assert_called_once()
        self.assertEqual(get_doc.call_args[0][0], "Lumivara Batch Quality Control")
        set_value.assert_called_once_with("Batch", "BATCH-1", "disabled", 1)

    def test_activation_creates_quality_control_when_missing(self):
        doc = _recall_case("In Progress", "Open")
        qc_doc = MagicMock()
        with (
            patch("frappe.db.exists", side_effect=[True, None]),
            patch("frappe.get_roles", return_value=["System Manager"]),
            patch("frappe.get_doc", return_value=qc_doc) as get_doc,
            patch("frappe.db.set_value") as set_value,
            patch("frappe.session", frappe._dict(user="Administrator")),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            LumivaraRecallCase.validate(doc)
        payload = get_doc.call_args[0][0]
        self.assertEqual(payload["doctype"], "Lumivara Batch Quality Control")
        self.assertEqual(payload["status"], "Recalled")
        qc_doc.insert.assert_called_once_with(ignore_permissions=True)
        set_value.assert_called_once_with("Batch", "BATCH-1", "disabled", 1)
        self.assertEqual(doc.batch_disabled, 1)

    def test_cancel_clears_batch_block_without_other_active_cases(self):
        doc = _recall_case("Cancelled", "In Progress")
        with (
            patch("frappe.db.exists", side_effect=[True, False]),
            patch("frappe.db.set_value") as set_value,
        ):
            LumivaraRecallCase.validate(doc)
        set_value.assert_called_once_with("Batch", "BATCH-1", "disabled", 0)
        self.assertEqual(doc.batch_disabled, 0)

    def test_cancel_keeps_block_when_other_active_case_exists(self):
        doc = _recall_case("Cancelled", "In Progress")
        with (
            patch("frappe.db.exists", side_effect=[True, True]),
            patch("frappe.db.set_value") as set_value,
        ):
            LumivaraRecallCase.validate(doc)
        set_value.assert_not_called()

    def test_completion_requires_recovery_notes(self):
        doc = _recall_case("Completed", "In Progress")
        with patch("frappe.db.exists", return_value=True):
            with self.assertRaises(frappe.ValidationError):
                LumivaraRecallCase.validate(doc)

    def test_completion_requires_completion_date(self):
        doc = _recall_case("Completed", "In Progress", recovery_notes="All parties recovered.")
        with patch("frappe.db.exists", return_value=True):
            with self.assertRaises(frappe.ValidationError):
                LumivaraRecallCase.validate(doc)

    def test_recall_reason_is_required(self):
        doc = _recall_case("Open")
        doc.recall_reason = "   "
        with patch("frappe.db.exists", return_value=True):
            with self.assertRaises(frappe.ValidationError):
                LumivaraRecallCase.validate(doc)

    def test_recall_case_permissions_are_limited(self):
        roles = {row.role for row in frappe.get_meta("Lumivara Recall Case").permissions}
        self.assertEqual(roles, {"System Manager", "Stock Manager", "Stock User"})

    def test_collect_affected_deliveries_appends_submitted_delivery_notes(self):
        doc = _recall_case("Open")
        doc.append = lambda field, values: doc.affected_parties.append(frappe._dict(values))
        doc.save = MagicMock()
        with (
            patch(
                "frappe.get_all",
                side_effect=[
                    [frappe._dict(parent="SBB-1", qty=2.0)],
                    [frappe._dict(name="SBB-1", voucher_no="DN-1")],
                    [],
                ],
            ),
            patch(
                "frappe.db.get_value",
                return_value=frappe._dict(docstatus=1, customer="CUST-1"),
            ),
        ):
            added = LumivaraRecallCase.collect_affected_deliveries(doc)
        self.assertEqual(added, 1)
        row = doc.affected_parties[0]
        self.assertEqual(row.delivery_note, "DN-1")
        self.assertEqual(row.quantity_affected, 2.0)
        self.assertEqual(row.party_type, "Customer")
        self.assertEqual(row.party, "CUST-1")
        doc.save.assert_called_once()

    def test_collect_affected_deliveries_skips_draft_delivery_notes(self):
        doc = _recall_case("Open")
        doc.append = lambda field, values: doc.affected_parties.append(frappe._dict(values))
        doc.save = MagicMock()
        with (
            patch(
                "frappe.get_all",
                side_effect=[
                    [],
                    [],
                    [frappe._dict(parent="DN-2", qty=1.0)],
                ],
            ),
            patch(
                "frappe.db.get_value",
                return_value=frappe._dict(docstatus=0, customer="CUST-2"),
            ),
        ):
            added = LumivaraRecallCase.collect_affected_deliveries(doc)
        self.assertEqual(added, 0)
        doc.save.assert_not_called()

    def test_collect_affected_deliveries_skips_already_listed_notes(self):
        doc = _recall_case("Open")
        doc.affected_parties = [frappe._dict(delivery_note="DN-1")]
        doc.append = lambda field, values: doc.affected_parties.append(frappe._dict(values))
        doc.save = MagicMock()
        with (
            patch(
                "frappe.get_all",
                side_effect=[
                    [frappe._dict(parent="SBB-1", qty=2.0)],
                    [frappe._dict(name="SBB-1", voucher_no="DN-1")],
                    [],
                ],
            ),
            patch("frappe.db.get_value") as get_value,
        ):
            added = LumivaraRecallCase.collect_affected_deliveries(doc)
        self.assertEqual(added, 0)
        get_value.assert_not_called()
        doc.save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
