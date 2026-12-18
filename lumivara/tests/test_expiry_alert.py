# ruff: noqa: I001

import unittest
from unittest.mock import MagicMock, patch

import frappe
from lumivara.inventory_control.expiry_alert import _severity_for, generate_expiry_alerts


class TestExpirySeverity(unittest.TestCase):
    def test_severity_buckets(self):
        self.assertEqual(_severity_for(-3), "Expired")
        self.assertEqual(_severity_for(0), "Critical")
        self.assertEqual(_severity_for(7), "Critical")
        self.assertEqual(_severity_for(8), "Warning")
        self.assertEqual(_severity_for(30), "Warning")
        self.assertEqual(_severity_for(31), "Notice")


class TestGenerateExpiryAlerts(unittest.TestCase):
    def _run(self, batches, existing_open=False, alert_days=None, conf_days=None, as_of=None):
        created_docs = []

        def fake_get_doc(payload):
            created_docs.append(payload)
            return MagicMock(insert=MagicMock(return_value=frappe._dict(name="LEA-0001")))

        conf = frappe._dict()
        if conf_days is not None:
            conf.lumivara_expiry_alert_days = conf_days

        with (
            patch("frappe.conf", conf),
            patch("frappe.get_all", return_value=batches) as get_all,
            patch("frappe.db.exists", return_value=existing_open),
            patch("frappe.get_doc", side_effect=fake_get_doc),
        ):
            created = generate_expiry_alerts(as_of_date=as_of, alert_days=alert_days)
        return created, created_docs, get_all

    def test_creates_alerts_within_horizon(self):
        batches = [frappe._dict(name="B-1", item="I-1", expiry_date="2027-01-05")]
        created, payloads, get_all = self._run(batches, as_of="2026-12-17")
        self.assertEqual(created, ["LEA-0001"])
        payload = payloads[0]
        self.assertEqual(payload["batch"], "B-1")
        self.assertEqual(payload["severity"], "Warning")
        self.assertEqual(payload["days_to_expiry"], 19)
        filters = get_all.call_args[1]["filters"]
        self.assertEqual(filters[1][2], "2027-03-17")

    def test_skips_batches_with_existing_open_alert(self):
        batches = [frappe._dict(name="B-1", item="I-1", expiry_date="2027-01-05")]
        # Pass an explicit as_of: without it the controller resolves "today" via
        # frappe.utils.nowdate(), which lazily resolves the system timezone and can
        # fetch System Settings through frappe.get_doc(doctype, name) on a cold
        # client cache. That two-argument call breaks the 1-argument fake and made
        # this test order/state dependent in CI. Sibling tests pass as_of anyway.
        created, payloads, _ = self._run(batches, existing_open=True, as_of="2026-12-17")
        self.assertEqual(created, [])
        self.assertEqual(payloads, [])

    def test_site_config_controls_horizon(self):
        batches = [frappe._dict(name="B-1", item="I-1", expiry_date="2027-01-05")]
        created, payloads, get_all = self._run(batches, conf_days=10, as_of="2026-12-17")
        self.assertEqual(created, ["LEA-0001"])
        filters = get_all.call_args[1]["filters"]
        self.assertEqual(filters[1][2], "2026-12-27")
        self.assertEqual(payloads[0]["severity"], "Warning")

    def test_explicit_alert_days_override_site_config(self):
        batches = [frappe._dict(name="B-1", item="I-1", expiry_date="2027-01-05")]
        created, _, get_all = self._run(batches, conf_days=90, alert_days=5, as_of="2026-12-17")
        self.assertEqual(created, ["LEA-0001"])
        filters = get_all.call_args[1]["filters"]
        self.assertEqual(filters[1][2], "2026-12-22")


if __name__ == "__main__":
    unittest.main()
