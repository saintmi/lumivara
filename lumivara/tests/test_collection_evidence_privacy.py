# ruff: noqa: I001

import unittest
from unittest.mock import MagicMock, patch

import frappe
from lumivara.collections.doctype.lumivara_collection_followup.lumivara_collection_followup import (
    LumivaraCollectionFollowup,
)


def _followup(**kwargs):
    doc = frappe._dict(
        name="LCF-0001",
        status="Open",
        outcome_notes="",
        invoice_due_date=None,
        next_followup_on=None,
        evidence_file=kwargs.get("evidence_file", ""),
    )
    return doc


class TestCollectionEvidencePrivacy(unittest.TestCase):
    def test_evidence_file_is_forced_private(self):
        doc = _followup(evidence_file="/files/evidence.pdf")
        file_doc = frappe._dict(is_private=0, save=MagicMock())
        with patch("frappe.get_doc", return_value=file_doc) as get_doc:
            LumivaraCollectionFollowup.validate(doc)
        self.assertEqual(file_doc.is_private, 1)
        file_doc.save.assert_called_once_with(ignore_permissions=True)
        self.assertEqual(get_doc.call_args[0][0], "File")

    def test_missing_evidence_file_is_untouched(self):
        doc = _followup()
        with patch("frappe.get_doc") as get_doc:
            LumivaraCollectionFollowup.validate(doc)
        get_doc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
