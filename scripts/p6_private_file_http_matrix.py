#!/usr/bin/env python3
"""Run a fail-closed real HTTP role matrix for Lumivara private attachments.

Configure LUMIVARA_P6_HTTP_CASES as JSON. Cookie values are read from named
environment variables and are never printed. URLs and credentials are never
printed. Only an explicitly supplied non-production HTTPS endpoint is used.
"""

import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

RESTRICTED_FIELDS = {
    "certificate_file",
    "handover_signature",
    "evidence_file",
}
ROLE_EXPECTED_STATUS = {
    "Guest": {403, 404},
    "Maintenance User": {403, 404},
    "Maintenance Manager": {200},
    "System Manager": {200},
}
REQUIRED_ROLES = set(ROLE_EXPECTED_STATUS)
CACHE_EVIDENCE_HEADERS = (
    "Cache-Control",
    "Pragma",
    "Expires",
    "Vary",
    "Age",
    "X-Cache",
    "CDN-Cache-Control",
    "Surrogate-Control",
)


def _origin(url):
    parsed = urlparse(url)
    return (parsed.scheme.lower(), (parsed.hostname or "").lower(), parsed.port)


def _validate_case(case):
    required = {"role", "field", "url", "expected_status"}
    if not isinstance(case, dict) or not required.issubset(case):
        raise ValueError("Each case requires role, field, url and expected_status.")

    role = case["role"]
    field = case["field"]
    url = case["url"]
    if role not in REQUIRED_ROLES:
        raise ValueError(f"Unsupported test role: {role}")
    if field not in RESTRICTED_FIELDS:
        raise ValueError(f"Unsupported restricted attachment field: {field}")
    if not isinstance(url, str):
        raise ValueError("Every private-file test URL must be a string.")
    parsed = urlparse(url)
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
    ):
        raise ValueError(
            "Every private-file URL must be HTTPS without embedded credentials or fragments."
        )

    expected = case["expected_status"]
    if not isinstance(expected, list) or set(expected) != ROLE_EXPECTED_STATUS[role]:
        raise ValueError(
            f"{role} must expect exactly HTTP {sorted(ROLE_EXPECTED_STATUS[role])}; "
            "the test input cannot weaken the access policy."
        )

    cookie_env = case.get("cookie_env")
    if role == "Guest":
        if cookie_env:
            raise ValueError("Guest cases must not use an authenticated cookie.")
    else:
        if not isinstance(cookie_env, str) or not re.fullmatch(
            r"[A-Z][A-Z0-9_]{2,127}", cookie_env
        ):
            raise ValueError(f"{role} must name a valid uppercase cookie_env variable.")
        if not os.environ.get(cookie_env):
            raise ValueError(f"Cookie environment variable {cookie_env} is missing.")
    return role, field, url, cookie_env


def load_cases():
    raw = os.environ.get("LUMIVARA_P6_HTTP_CASES", "")
    if not raw:
        raise SystemExit("LUMIVARA_P6_HTTP_CASES is required; no HTTP requests were made.")
    try:
        cases = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"LUMIVARA_P6_HTTP_CASES is invalid JSON: {exc}") from exc
    if not isinstance(cases, list) or len(cases) != 12:
        raise SystemExit("LUMIVARA_P6_HTTP_CASES must contain exactly 12 role/field cases.")
    return cases


class _NoRedirectHandler(HTTPRedirectHandler):
    """Never follow redirects: authenticated cookies must not reach a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _read_response(request):
    try:
        opener = build_opener(_NoRedirectHandler)
        with opener.open(request, timeout=20) as response:
            return response.status, response.geturl(), response.headers
    except HTTPError as exc:
        try:
            return exc.code, exc.geturl(), exc.headers
        finally:
            exc.close()
    except URLError as exc:
        raise RuntimeError(f"HTTPS request failed: {exc.reason}") from exc


def run_case(case):
    role, field, url, cookie_env = _validate_case(case)
    headers = {"User-Agent": "Lumivara-P6-Private-File-HTTP-Test/2.0"}
    if cookie_env:
        headers["Cookie"] = os.environ[cookie_env]

    status, final_url, response_headers = _read_response(
        Request(url, headers=headers, method="GET")
    )
    if _origin(final_url) != _origin(url):
        raise AssertionError(
            f"{role}/{field}: redirect changed origin; refusing cross-origin private-file response."
        )
    final_path = urlparse(final_url).path.lower()
    if "login" in final_path:
        raise AssertionError(f"{role}/{field}: request redirected to a login route.")
    if status not in ROLE_EXPECTED_STATUS[role]:
        raise AssertionError(
            f"{role}/{field}: policy requires HTTP {sorted(ROLE_EXPECTED_STATUS[role])}, received HTTP {status}."
        )

    cache_control = (response_headers.get("Cache-Control") or "").lower()
    directives = {
        part.strip().split("=", 1)[0] for part in cache_control.split(",") if part.strip()
    }
    if "public" in directives or "s-maxage" in directives:
        raise AssertionError(
            f"{role}/{field}: private attachment response permits shared/public caching."
        )
    if not {"private", "no-store"}.issubset(directives):
        raise AssertionError(
            f"{role}/{field}: Cache-Control must include both private and no-store."
        )

    cache_evidence = {
        name: response_headers.get(name)
        for name in CACHE_EVIDENCE_HEADERS
        if response_headers.get(name) is not None
    }
    return {
        "role": role,
        "field": field,
        "status": status,
        "host": urlparse(final_url).hostname,
        "cache": cache_evidence,
    }


def validate_matrix(cases):
    """Validate the entire matrix before sending the first network request."""
    if not isinstance(cases, list) or len(cases) != 12:
        raise ValueError("The HTTP matrix must contain exactly 12 cases.")
    observed = set()
    for case in cases:
        role, field, _url, _cookie_env = _validate_case(case)
        key = (role, field)
        if key in observed:
            raise ValueError(f"Duplicate role/field case: {role} / {field}")
        observed.add(key)
    expected = {(role, field) for role in REQUIRED_ROLES for field in RESTRICTED_FIELDS}
    if observed != expected:
        raise ValueError(f"Matrix coverage mismatch; missing={sorted(expected - observed)}")
    return True


def main():
    cases = load_cases()
    try:
        validate_matrix(cases)
    except ValueError as exc:
        print(f"P6 HTTP matrix configuration error: {exc}")
        return 2

    failures = []
    for index, case in enumerate(cases, start=1):
        try:
            result = run_case(case)
            print(
                f"PASS case {index}: {result['role']} / {result['field']} "
                f"-> HTTP {result['status']} on {result['host']}; "
                f"cache={json.dumps(result['cache'], sort_keys=True)}"
            )
        except Exception as exc:
            failures.append((index, str(exc)))
            print(f"FAIL case {index}: {exc}")

    if failures:
        print(f"P6 HTTP matrix: FAIL ({len(failures)} failure(s))")
        return 1
    print("P6 HTTP matrix: PASS (12 unique role/field cases; access and cache policy verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
