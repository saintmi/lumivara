#!/usr/bin/env python3
"""Run a real HTTP role matrix for Lumivara private equipment attachments.

Configure LUMIVARA_P6_HTTP_CASES as JSON. Cookie values are read from named
environment variables and are never printed. This script deliberately refuses
to infer file URLs or user credentials.
"""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RESTRICTED_FIELDS = {
    "certificate_file",
    "handover_signature",
    "evidence_file",
}
REQUIRED_ROLES = {
    "Guest",
    "Maintenance User",
    "Maintenance Manager",
    "System Manager",
}


def load_cases():
    raw = os.environ.get("LUMIVARA_P6_HTTP_CASES", "")
    if not raw:
        raise SystemExit("LUMIVARA_P6_HTTP_CASES is required; no HTTP requests were made.")
    try:
        cases = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"LUMIVARA_P6_HTTP_CASES is invalid JSON: {exc}") from exc
    if not isinstance(cases, list) or not cases:
        raise SystemExit("LUMIVARA_P6_HTTP_CASES must be a non-empty JSON array.")
    return cases


def run_case(case):
    required = {"role", "field", "url", "expected_status"}
    if not isinstance(case, dict) or not required.issubset(case):
        raise ValueError("Each case requires role, field, url and expected_status.")
    role = case["role"]
    field = case["field"]
    url = case["url"]
    expected = case["expected_status"]
    if role not in REQUIRED_ROLES:
        raise ValueError(f"Unsupported test role: {role}")
    if field not in RESTRICTED_FIELDS:
        raise ValueError(f"Unsupported restricted attachment field: {field}")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ValueError("Every private-file test URL must use HTTPS.")
    if not isinstance(expected, list) or not expected:
        raise ValueError("expected_status must be a non-empty list of HTTP status codes.")

    headers = {"User-Agent": "Lumivara-P6-Private-File-HTTP-Test/1.0"}
    cookie_env = case.get("cookie_env")
    if role == "Guest":
        if cookie_env:
            raise ValueError("Guest cases must not use an authenticated cookie.")
    else:
        if not cookie_env:
            raise ValueError(f"{role} case must name a cookie_env variable.")
        cookie = os.environ.get(cookie_env, "")
        if not cookie:
            raise ValueError(f"Cookie environment variable {cookie_env} is missing.")
        headers["Cookie"] = cookie

    request = Request(url, headers=headers, method="GET")
    try:
        with urlopen(request, timeout=20) as response:
            status = response.status
            final_url = response.geturl()
    except HTTPError as exc:
        status = exc.code
        final_url = exc.geturl()
    except URLError as exc:
        raise RuntimeError(
            f"HTTP request failed for role {role}, field {field}: {exc.reason}"
        ) from exc

    if "login" in final_url.lower() and status == 200:
        raise AssertionError(f"{role}/{field}: redirected to login but returned HTTP 200.")
    if status not in expected:
        raise AssertionError(f"{role}/{field}: expected HTTP {expected}, received HTTP {status}.")
    return status


def main():
    cases = load_cases()
    observed = set()
    failures = []
    for index, case in enumerate(cases, start=1):
        try:
            status = run_case(case)
            observed.add((case["role"], case["field"]))
            print(f"PASS case {index}: {case['role']} / {case['field']} -> HTTP {status}")
        except Exception as exc:
            failures.append((index, str(exc)))
            print(f"FAIL case {index}: {exc}")

    missing = [
        (role, field)
        for role in REQUIRED_ROLES
        for field in RESTRICTED_FIELDS
        if (role, field) not in observed
    ]
    if missing:
        failures.append(("coverage", f"Missing role/field cases: {missing}"))
    if failures:
        print(f"P6 HTTP matrix: FAIL ({len(failures)} failure(s))")
        return 1
    print(f"P6 HTTP matrix: PASS ({len(cases)} cases; all role/field combinations covered)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
