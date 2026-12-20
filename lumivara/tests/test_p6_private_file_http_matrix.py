import os
import unittest
from urllib.error import HTTPError
from urllib.request import Request
from unittest.mock import patch

from scripts.p6_private_file_http_matrix import (
    ROLE_EXPECTED_STATUS,
    _NoRedirectHandler,
    _read_response,
    _validate_case,
    run_case,
    validate_matrix,
)


class _Headers(dict):
    def get(self, key, default=None):
        return super().get(key, default)


class TestP6PrivateFileHttpMatrix(unittest.TestCase):
    def _case(self, role="Guest", expected=None):
        return {
            "role": role,
            "field": "certificate_file",
            "url": "https://staging.example.test/private/files/certificate.pdf",
            "expected_status": expected
            if expected is not None
            else sorted(ROLE_EXPECTED_STATUS[role]),
        }

    def test_role_policy_cannot_be_weakened(self):
        with self.assertRaises(ValueError):
            _validate_case(self._case("Guest", [200]))
        with self.assertRaises(ValueError):
            _validate_case(self._case("Maintenance Manager", [403, 404]))

    def test_guest_cannot_supply_cookie(self):
        case = self._case()
        case["cookie_env"] = "P6_COOKIE_GUEST"
        with self.assertRaises(ValueError):
            _validate_case(case)

    def test_authenticated_role_requires_cookie_environment_variable(self):
        case = self._case("Maintenance User")
        case["cookie_env"] = "P6_COOKIE_MAINTENANCE_USER"
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                _validate_case(case)

    def test_url_rejects_http_embedded_credentials_and_fragments(self):
        for url in (
            "http://staging.example.test/private/file",
            "https://user:secret@staging.example.test/private/file",
            "https://staging.example.test/private/file#fragment",
        ):
            case = self._case()
            case["url"] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                _validate_case(case)

    def test_read_response_uses_no_redirect_opener(self):
        url = "https://staging.example.test/private/files/certificate.pdf"
        with patch("scripts.p6_private_file_http_matrix.build_opener") as build_opener:
            opener = build_opener.return_value
            opener.open.side_effect = HTTPError(
                url, 302, "Found", _Headers({"Location": "https://other.example.test/file"}), None
            )
            status, final_url, _headers = _read_response(Request(url))
        build_opener.assert_called_once_with(_NoRedirectHandler)
        opener.open.assert_called_once()
        self.assertEqual(status, 302)
        self.assertEqual(final_url, url)

    def test_redirect_handler_never_follows_redirects(self):
        handler = _NoRedirectHandler()
        self.assertIsNone(
            handler.redirect_request(
                None, None, 302, "Found", {}, "https://other.example.test/file"
            )
        )

    def test_run_case_rejects_cross_origin_redirect(self):
        case = self._case()
        with patch(
            "scripts.p6_private_file_http_matrix._read_response",
            return_value=(
                404,
                "https://other.example.test/private/file",
                _Headers({"Cache-Control": "private, no-store"}),
            ),
        ):
            with self.assertRaises(AssertionError):
                run_case(case)

    def test_run_case_requires_private_cache_policy(self):
        case = self._case()
        with patch(
            "scripts.p6_private_file_http_matrix._read_response",
            return_value=(404, case["url"], _Headers({"Cache-Control": "public, max-age=600"})),
        ):
            with self.assertRaises(AssertionError):
                run_case(case)

    def test_run_case_requires_both_private_and_no_store(self):
        case = self._case()
        for cache_control in ("private", "no-store"):
            with (
                self.subTest(cache_control=cache_control),
                patch(
                    "scripts.p6_private_file_http_matrix._read_response",
                    return_value=(404, case["url"], _Headers({"Cache-Control": cache_control})),
                ),
                self.assertRaises(AssertionError),
            ):
                run_case(case)

    def test_run_case_accepts_expected_denial_with_no_store(self):
        case = self._case()
        with patch(
            "scripts.p6_private_file_http_matrix._read_response",
            return_value=(404, case["url"], _Headers({"Cache-Control": "private, no-store"})),
        ):
            result = run_case(case)
        self.assertEqual(result["status"], 404)
        self.assertEqual(result["cache"]["Cache-Control"], "private, no-store")

    def test_matrix_preflight_rejects_duplicate_and_incomplete_cases(self):
        cases = []
        for role in ROLE_EXPECTED_STATUS:
            for field in ("certificate_file", "handover_signature", "evidence_file"):
                case = self._case(role)
                case["field"] = field
                if role != "Guest":
                    case["cookie_env"] = "P6_COOKIE_" + role.upper().replace(" ", "_")
                cases.append(case)
        with patch.dict(
            os.environ,
            {
                "P6_COOKIE_MAINTENANCE_USER": "x",
                "P6_COOKIE_MAINTENANCE_MANAGER": "x",
                "P6_COOKIE_SYSTEM_MANAGER": "x",
            },
        ):
            self.assertTrue(validate_matrix(cases))
            with self.assertRaises(ValueError):
                validate_matrix(cases[:-1] + [cases[0]])
            with self.assertRaises(ValueError):
                validate_matrix(cases[:-1])


if __name__ == "__main__":
    unittest.main()
