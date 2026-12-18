# ruff: noqa: E501, ERA001

import os

# CI diagnostics: emit one `::error` workflow command per failing test so the
# failure surfaces as a check-run annotation (readable without job log access).
# GitHub Actions only, guarded; inert in normal development runs.
if os.environ.get("CI") and os.environ.get("GITHUB_ACTIONS") == "true":

    import traceback

    from frappe.testing.result import TestResult as _FrappeTestResult

    def _emit_annotation(kind, test, err):
        try:
            tb_lines = traceback.format_exception(*err)
            summary = tb_lines[-1].strip()
            frame = ""
            for line in tb_lines:
                if "/apps/lumivara/" in line:
                    frame = line.strip()
            message = f"{kind} {test.id()} | {summary} | {frame}"
            message = message.replace("\n", " ").replace("\r", " ")
            print(f"::error title={kind}::{message[:1500]}", file=os.sys.stderr, flush=True)
        except Exception:
            pass

    _orig_add_error = _FrappeTestResult.addError
    _orig_add_failure = _FrappeTestResult.addFailure

    def _patched_add_error(self, test, err):
        _emit_annotation("ERROR", test, err)
        _orig_add_error(self, test, err)

    def _patched_add_failure(self, test, err):
        _emit_annotation("FAIL", test, err)
        _orig_add_failure(self, test, err)

    _FrappeTestResult.addError = _patched_add_error
    _FrappeTestResult.addFailure = _patched_add_failure
