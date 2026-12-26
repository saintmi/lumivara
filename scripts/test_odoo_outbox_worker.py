from __future__ import annotations

import unittest

from scripts.odoo_outbox_worker import (
    failure_state,
    payload_sha256,
    retry_delay_seconds,
)
from api.odoo import canonical_payload


class OdooOutboxWorkerTests(unittest.TestCase):
    def test_retry_backoff_is_bounded_and_exponential(self):
        self.assertEqual(retry_delay_seconds(1), 30)
        self.assertEqual(retry_delay_seconds(2), 60)
        self.assertEqual(retry_delay_seconds(3), 120)
        self.assertEqual(retry_delay_seconds(20), 3600)

    def test_dead_letter_after_max_attempts(self):
        self.assertEqual(failure_state(1), "retry")
        self.assertEqual(failure_state(7), "retry")
        self.assertEqual(failure_state(8), "dead_letter")
        self.assertEqual(failure_state(3, max_attempts=3), "dead_letter")

    def test_payload_hash_uses_same_canonical_json_as_signed_adapter(self):
        payload = {"b": 2, "a": {"z": True, "x": "value"}}
        self.assertEqual(
            payload_sha256(payload),
            __import__("hashlib").sha256(canonical_payload(payload)).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()
