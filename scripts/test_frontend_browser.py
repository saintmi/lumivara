from __future__ import annotations

import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return


def fulfill(
    route, data, status: int = 200, cors: bool = False, extra_headers: dict[str, str] | None = None
) -> None:
    headers = {"Content-Type": "application/json"}
    if cors:
        origin = route.request.headers.get("origin", "*")
        headers.update(
            {
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Credentials": "true",
                "Access-Control-Allow-Headers": "content-type",
                "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
                "Access-Control-Expose-Headers": "Set-Auth-Jwt",
            }
        )
    if extra_headers:
        headers.update(extra_headers)
    route.fulfill(status=status, headers=headers, body=json.dumps(data))


def main() -> None:
    public_dir = str((Path(__file__).resolve().parents[1] / "public").resolve())
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=public_dir))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state = {
        "signed_in": False,
        "email": "",
        "reset_payload": None,
        "email_verified": False,
        "email_otp_payload": None,
        "mutation_requests": [],
        "patch_attempts": 0,
        "patch_keys": [],
    }

    def auth_mock(route) -> None:
        request = route.request
        path = urlparse(request.url).path
        if request.method == "OPTIONS":
            fulfill(route, {}, 204, cors=True)
        elif path.endswith("/sign-in/email"):
            payload = request.post_data_json or {}
            state["signed_in"] = True
            state["email"] = payload.get("email", "")
            fulfill(route, {"user": {"email": state["email"]}}, cors=True)
        elif path.endswith("/get-session"):
            if state["signed_in"]:
                fulfill(
                    route,
                    {"user": {"email": state["email"]}, "session": {}},
                    cors=True,
                    extra_headers={"Set-Auth-Jwt": "neon-test-token"},
                )
            else:
                fulfill(route, {"message": "No session"}, 401, cors=True)
        elif path.endswith("/request-password-reset"):
            fulfill(route, {"status": True}, cors=True)
        elif path.endswith("/reset-password"):
            state["reset_payload"] = request.post_data_json or {}
            fulfill(route, {"status": True}, cors=True)
        elif path.endswith("/email-otp/send-verification-otp"):
            state["email_otp_payload"] = request.post_data_json or {}
            state["email"] = state["email_otp_payload"].get("email", "")
            fulfill(route, {"success": True}, cors=True)
        elif path.endswith("/email-otp/verify-email"):
            payload = request.post_data_json or {}
            if payload.get("otp") == "654321" and payload.get("email") == state["email"]:
                state["email_verified"] = True
                fulfill(route, {"success": True}, cors=True)
            else:
                fulfill(route, {"message": "Invalid OTP"}, 400, cors=True)
        elif path.endswith("/sign-out"):
            state["signed_in"] = False
            fulfill(route, {"success": True}, cors=True)
        else:
            fulfill(route, {}, 404, cors=True)

    def api_mock(route) -> None:
        request = route.request
        path = urlparse(request.url).path
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            key = request.headers.get("idempotency-key")
            state["mutation_requests"].append({"method": request.method, "path": path, "key": key})
            if not key:
                fulfill(route, {"detail": "Idempotency-Key header required"}, 400)
                return
        if path == "/healthz":
            fulfill(route, {"status": "ok"})
        elif path == "/v1/owner/mfa/status":
            if state["email"] == "koenbroto@gmail.com":
                fulfill(route, {"owner": state["email"], "enabled": False})
            else:
                fulfill(route, {"detail": "Owner identity required"}, 403)
        elif path in {
            "/v1/owner/mfa/enroll",
            "/v1/owner/mfa/confirm",
            "/v1/owner/mfa/verify",
        }:
            fulfill(route, {"detail": "Obsolete TOTP endpoint"}, 404)
        elif path == "/v1/supplier_alkes/me":
            if state["email"] == "division.admin@example.com":
                fulfill(route, {"role": "division_admin", "subject": "division-admin"})
            else:
                fulfill(route, {"detail": "Division membership required"}, 403)
        elif path == "/v1/cadas/me":
            if state["email"] == "cadas.admin@example.com":
                fulfill(route, {"role": "division_admin", "subject": "cadas-admin"})
            else:
                fulfill(route, {"detail": "Division membership required"}, 403)
        elif path == "/v1/supplier_alkes/recalls/RCL-1/targets/TGT-1" and request.method == "PATCH":
            state["patch_attempts"] += 1
            state["patch_keys"].append(request.headers.get("idempotency-key"))
            if state["patch_attempts"] == 1:
                fulfill(route, {"detail": "Temporary test outage"}, 503)
            else:
                fulfill(route, {"id": "TGT-1", "containment_state": "customer_notified"})
        elif path == "/v1/cadas/class-sessions/SESSION-1/attendance" and request.method == "PUT":
            fulfill(route, {"session_id": "SESSION-1", "updated": 1})
        elif path.startswith("/v1/supplier_alkes/owner/inspect/catalog/"):
            fulfill(
                route,
                {
                    "items": [
                        {"id": "SUP-1", "supplier_code": "SUP-01", "legal_name": "Test Supplier"}
                    ]
                },
            )
        elif path.startswith("/v1/supplier_alkes/workflows/"):
            fulfill(route, {"items": [{"id": "WF-1", "status": "draft"}]})
        elif path == "/v1/supplier_alkes/purchase-orders" and request.method == "POST":
            payload = request.post_data_json or {}
            if not payload.get("lines") or not payload["lines"][0].get("uom_id"):
                fulfill(
                    route, {"detail": "PO line must include product, UOM, quantity and price"}, 422
                )
            else:
                fulfill(route, {"id": "PO-TEST", "status": "draft"})
        elif path == "/v1/supplier_alkes/imports/preview":
            fulfill(route, {"batch_id": "batch-1", "status": "validated", "row_count": 1})
        elif path == "/v1/supplier_alkes/imports/batch-1/apply":
            fulfill(route, {"batch_id": "batch-1", "status": "applied"})
        elif path == "/v1/supplier_alkes/imports":
            fulfill(route, {"items": [{"id": "batch-1", "status": "applied"}]})
        else:
            fulfill(route, {"detail": "Unexpected test route: " + path}, 404)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.route("**/lumivara/auth/**", auth_mock)
            page.route("**/v1/**", api_mock)
            base_url = f"http://127.0.0.1:{server.server_port}"
            page.goto(base_url + "/?token=browser-reset-token", wait_until="domcontentloaded")
            page.wait_for_selector("#auth-reset-step:not([hidden])")
            password_inputs = page.locator('input[type="password"]')
            assert password_inputs.count() == 3
            for index in range(password_inputs.count()):
                field = password_inputs.nth(index)
                assert field.locator("xpath=..").locator("button.password-toggle").count() == 1
            page.fill("#reset-new-password", "new-browser-password-123")
            page.fill("#reset-confirm-password", "new-browser-password-123")
            confirm_toggle = (
                page.locator("#reset-confirm-password")
                .locator("xpath=..")
                .locator("button.password-toggle")
            )
            confirm_toggle.click()
            assert page.locator("#reset-confirm-password").get_attribute("type") == "text"
            confirm_toggle.click()
            assert page.locator("#reset-confirm-password").get_attribute("type") == "password"
            reset_toggle = (
                page.locator("#reset-new-password")
                .locator("xpath=..")
                .locator("button.password-toggle")
            )
            reset_toggle.click()
            assert page.locator("#reset-new-password").get_attribute("type") == "text"
            reset_toggle.click()
            assert page.locator("#reset-new-password").get_attribute("type") == "password"
            page.click("#auth-reset-submit")
            page.wait_for_function(
                "document.getElementById('auth-message').textContent.includes('berhasil diperbarui')"
            )
            assert state["reset_payload"] == {
                "newPassword": "new-browser-password-123",
                "token": "browser-reset-token",
            }
            assert page.locator("#auth-login-step").is_visible()

            page.click("#auth-verify-email")
            page.wait_for_selector("#auth-email-verify-step:not([hidden])")
            assert state["email_otp_payload"] == {
                "email": "koenbroto@gmail.com",
                "type": "email-verification",
            }
            page.fill("#email-verification-code", "abc123")
            page.click("#auth-email-verify-submit")
            page.wait_for_function(
                "document.getElementById('auth-message').textContent.includes('kode verifikasi 6 digit')"
            )
            page.fill("#email-verification-code", "654321")
            page.click("#auth-email-verify-submit")
            page.wait_for_function(
                "document.getElementById('auth-message').textContent.includes('Email berhasil diverifikasi')"
            )
            assert state["email_verified"] is True

            page.goto(base_url, wait_until="domcontentloaded")
            page.fill("#auth-password", "browser-test-password")
            login_toggle = (
                page.locator("#auth-password").locator("xpath=..").locator("button.password-toggle")
            )
            login_toggle.click()
            assert page.locator("#auth-password").get_attribute("type") == "text"
            login_toggle.click()
            assert page.locator("#auth-password").get_attribute("type") == "password"
            page.click("#auth-login")
            page.wait_for_selector("#page-owner.active")
            assert "Test Supplier" in page.locator("#owner-table").inner_text()
            assert not page.locator("#auth-enroll-step").count()
            assert not page.locator("#auth-verify-step").count()
            assert not page.locator("#totp-enroll-code").count()
            assert not page.locator("#totp-login-code").count()

            state["signed_in"] = False
            page.reload(wait_until="domcontentloaded")
            page.fill("#auth-email", "koenbroto@gmail.com")
            page.fill("#auth-password", "browser-test-password")
            page.click("#auth-login")
            page.wait_for_selector("#page-owner.active")

            state["signed_in"] = False
            state["email"] = ""
            page.reload(wait_until="domcontentloaded")
            page.fill("#auth-email", "division.admin@example.com")
            page.fill("#auth-password", "browser-test-password")
            page.click("#auth-login")
            page.wait_for_selector("#page-transactions.active")
            assert page.locator('[data-page="imports"]').is_visible()

            page.fill(
                "#tx-payload",
                '{"po_number":"PO-TEST","supplier_id":"00000000-0000-0000-0000-000000000001","order_date":"2026-12-27","currency_code":"IDR","lines":[{"product_id":"00000000-0000-0000-0000-000000000002","uom_id":"00000000-0000-0000-0000-000000000003","ordered_qty":1,"unit_price":0}]}',
            )
            page.click("#tx-submit")
            page.wait_for_function(
                "document.getElementById('tx-result').textContent.includes('PO-TEST')"
            )
            assert state["mutation_requests"][-1]["method"] == "POST"
            assert state["mutation_requests"][-1]["key"]
            page.select_option("#tx-operation", index=12)
            page.fill("#tx-path-params", '{"recall_id":"RCL-1","target_id":"TGT-1"}')
            page.fill(
                "#tx-payload",
                '{"containment_state":"customer_notified","notes":"browser retry test"}',
            )
            page.click("#tx-submit")
            page.wait_for_function(
                "document.getElementById('auth-message').textContent.includes('Temporary test outage')"
            )
            page.click("#tx-submit")
            page.wait_for_function(
                "document.getElementById('tx-result').textContent.includes('TGT-1')"
            )
            assert len(state["patch_keys"]) == 2
            assert state["patch_keys"][0]
            assert state["patch_keys"][0] == state["patch_keys"][1]
            page.click('[data-page="imports"]')
            page.set_input_files(
                "#import-file",
                {
                    "name": "suppliers.csv",
                    "mimeType": "text/csv",
                    "buffer": b"supplier_code,legal_name\nSUP-01,Test Supplier\n",
                },
            )
            page.click("#import-preview")
            page.wait_for_function("document.getElementById('import-apply').disabled === false")
            page.click("#import-apply")
            page.wait_for_function(
                "document.getElementById('import-status').textContent.includes('selesai')"
            )

            state["signed_in"] = False
            state["email"] = ""
            page.reload(wait_until="domcontentloaded")
            page.fill("#auth-email", "cadas.admin@example.com")
            page.fill("#auth-password", "browser-test-password")
            page.click("#auth-login")
            page.wait_for_selector("#page-transactions.active")
            page.select_option("#tx-operation", index=3)
            page.fill("#tx-path-params", '{"session_id":"SESSION-1"}')
            page.fill(
                "#tx-payload",
                '{"records":[{"student_id":"00000000-0000-0000-0000-000000000001","attendance_status":"present","notes":null}]}',
            )
            page.click("#tx-submit")
            page.wait_for_function(
                "document.getElementById('tx-result').textContent.includes('SESSION-1')"
            )
            assert state["mutation_requests"][-1]["method"] == "PUT"
            assert state["mutation_requests"][-1]["key"]

            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    print(
        "Lumivara browser E2E: password reset callback, email OTP verification, "
        "Neon Auth Owner dashboard without TOTP, transactions and import PASS"
    )


if __name__ == "__main__":
    main()
