import unittest

from lumivara.distribution.odoo_transport_contract import (
    OdooEventIdentity,
    OdooTransportNotConfigured,
    canonical_payload_hash,
    is_transient_http_status,
    require_transport_configuration,
    validate_acknowledgement,
)


class TestOdooTransportContract(unittest.TestCase):
    def test_identity_is_stable_and_company_scoped(self):
        identity = OdooEventIdentity("Company A", "Sales Invoice", "SINV-1", "Created")
        self.assertEqual(identity.idempotency_key(), identity.idempotency_key())
        other_company = OdooEventIdentity("Company B", "Sales Invoice", "SINV-1", "Created")
        self.assertNotEqual(identity.idempotency_key(), other_company.idempotency_key())

    def test_correction_reference_changes_identity(self):
        original = OdooEventIdentity("Company A", "Sales Invoice", "SINV-1", "Created")
        correction = OdooEventIdentity(
            "Company A", "Sales Invoice", "SINV-1", "Created", "CREDIT-NOTE-1"
        )
        self.assertNotEqual(original.idempotency_key(), correction.idempotency_key())

    def test_payload_hash_uses_canonical_json(self):
        self.assertEqual(
            canonical_payload_hash({"a": 1, "b": 2}), canonical_payload_hash({"b": 2, "a": 1})
        )

    def test_non_json_numeric_payload_is_rejected(self):
        with self.assertRaises(ValueError):
            canonical_payload_hash({"amount": float("nan")})

    def test_only_transient_statuses_are_retryable(self):
        for status in (408, 425, 429, 500, 502, 503, 599):
            self.assertTrue(is_transient_http_status(status))
        for status in (200, 400, 401, 403, 404, 409, 422):
            self.assertFalse(is_transient_http_status(status))

    def test_acknowledgement_requires_external_id_and_hash(self):
        valid_hash = "a" * 64
        self.assertEqual(
            validate_acknowledgement(
                {"external_id": "account.move,42", "payload_sha256": valid_hash}
            )["external_id"],
            "account.move,42",
        )
        with self.assertRaises(ValueError):
            validate_acknowledgement({"payload_sha256": valid_hash})
        with self.assertRaises(ValueError):
            validate_acknowledgement({"external_id": "account.move,42", "payload_sha256": "bad"})

    def test_transport_requires_versioned_approved_endpoint_and_secret(self):
        config = {
            "odoo_edition": "Enterprise",
            "odoo_version": "18.0",
            "odoo_url": "https://odoo.example.test",
            "odoo_database": "lumivara_test",
            "odoo_user": "integration@example.test",
            "odoo_api_secret": "provided-by-secret-manager",
        }
        self.assertTrue(require_transport_configuration(config))
        with self.assertRaises(OdooTransportNotConfigured):
            require_transport_configuration({})
        with self.assertRaises(OdooTransportNotConfigured):
            require_transport_configuration({**config, "odoo_url": "http://odoo.example.test"})


if __name__ == "__main__":
    unittest.main()
