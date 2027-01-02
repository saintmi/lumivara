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
        "email_otp_requests": [],
        "mutation_requests": [],
        "po_payload": None,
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
            state["email_otp_requests"].append(state["email_otp_payload"])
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
            if state["email"] == "owner@example.test":
                fulfill(
                    route,
                    {"owner": state["email"], "enabled": False, "enforcement_enabled": False},
                )
            else:
                fulfill(route, {"detail": "Owner identity required"}, 403)
        elif path == "/v1/supplier_alkes/legal-entity":
            fulfill(route, {"legal_entity": {"legal_name": None, "tax_identifier": None}})
        elif path == "/v1/supplier_alkes/owner/tax-configuration":
            fulfill(route, {"configured": False, "profile": None, "categories": []})
        elif path in {
            "/v1/owner/mfa/enroll",
            "/v1/owner/mfa/confirm",
            "/v1/owner/mfa/verify",
        }:
            fulfill(route, {"detail": "Obsolete TOTP endpoint"}, 404)
        elif path == "/v1/supplier_alkes/me":
            if state["email"] == "division.admin@example.com":
                fulfill(
                    route,
                    {
                        "role": "division_admin",
                        "subject": "division-admin",
                        "division": "supplier_alkes",
                    },
                )
            elif state["email"] == "operator@example.com":
                fulfill(
                    route,
                    {
                        "role": "operator",
                        "subject": "division-operator",
                        "division": "supplier_alkes",
                    },
                )
            else:
                fulfill(route, {"detail": "Division membership required"}, 403)
        elif path == "/v1/cadas/me":
            if state["email"] == "cadas.admin@example.com":
                fulfill(
                    route, {"role": "division_admin", "subject": "cadas-admin", "division": "cadas"}
                )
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
        elif path == "/v1/cadas/enrollments/ENR-1/progress" and request.method == "PUT":
            fulfill(
                route,
                {
                    "id": "PROG-1",
                    "enrollment_id": "ENR-1",
                    "student_id": "STU-1",
                    "progress_key": "fractions/unit-01",
                    "title": "Pecahan dasar",
                    "status": "in_progress",
                    "progress_percent": 25,
                },
            )
        elif path == "/v1/cadas/reports/learning-progress" and request.method == "GET":
            fulfill(
                route,
                {
                    "items": [
                        {
                            "id": "PROG-1",
                            "enrollment_code": "ENR-1",
                            "student_name": "Test Student",
                            "progress_key": "fractions/unit-01",
                            "title": "Pecahan dasar",
                            "status": "in_progress",
                            "progress_percent": 25,
                        }
                    ]
                },
            )
        elif path.startswith("/v1/supplier_alkes/owner/inspect/catalog/"):
            fulfill(
                route,
                {
                    "items": [
                        {"id": "SUP-1", "supplier_code": "SUP-01", "legal_name": "Test Supplier"}
                    ]
                },
            )
        elif "/catalog/" in path:
            resource = path.rsplit("/", 1)[-1]
            fixtures = {
                "suppliers": [
                    {"id": "SUP-1", "supplier_code": "SUP-01", "legal_name": "Test Supplier"}
                ],
                "products": [{"id": "PROD-1", "sku": "SKU-1", "name": "Test Product"}],
                "units": [{"id": "UOM-1", "code": "EA", "name": "Each"}],
                "warehouses": [{"id": "WH-1", "code": "WH-01", "name": "Main Warehouse"}],
                "students": [{"id": "STU-1", "student_code": "S-01", "full_name": "Test Student"}],
                "services": [{"id": "SRV-1", "service_code": "MATH", "name": "Matematika"}],
                "class_groups": [{"id": "GRP-1", "group_code": "G-01", "name": "Kelas 9"}],
            }
            fulfill(route, {"items": fixtures.get(resource, [])})
        elif "/workflows/" in path and request.method == "GET":
            resource = path.split("/workflows/", 1)[1].split("?", 1)[0]
            fixtures = {
                "purchase-orders": [{"id": "PO-1", "po_number": "PO-1", "status": "draft"}],
                "purchase-order-lines": [{"id": "POL-1", "line_no": 1}],
                "grn-staging": [{"id": "GRN-1", "grn_number": "GRN-1"}],
                "grn-lines": [{"id": "GRNL-1", "supplier_batch_no": "B-1"}],
                "inventory-batches": [{"id": "BATCH-1", "batch_number": "B-1"}],
                "serial-units": [{"id": "SER-1", "serial_number": "SN-1"}],
                "qc-inspections": [{"id": "QC-1", "inspection_number": "QC-1"}],
                "quarantine-events": [{"id": "EVT-1", "reason_code": "QC"}],
                "recalls": [{"id": "RCL-1", "recall_number": "RCL-1"}],
                "recall-targets": [{"id": "TGT-1", "customer_name": "Test Customer"}],
                "sales-orders": [{"id": "SO-1", "order_number": "SO-1"}],
                "sales-order-lines": [{"id": "SOL-1", "line_no": 1}],
                "picklists": [{"id": "PICK-1", "picklist_number": "PICK-1"}],
                "picklist-lines": [{"id": "PL-1"}],
                "delivery-runs": [{"id": "RUN-1", "run_number": "RUN-1"}],
                "equipment-assets": [{"id": "ASSET-1", "asset_tag": "ASSET-1"}],
                "equipment-service-orders": [{"id": "SVC-1", "service_number": "SVC-1"}],
                "class-sessions": [{"id": "SESSION-1", "session_code": "SESSION-1"}],
                "attendance": [{"id": "ATT-1"}],
                "enrollments": [{"id": "ENR-1", "enrollment_code": "ENR-1"}],
            }
            fulfill(route, {"items": fixtures.get(resource, [{"id": "WF-1", "status": "draft"}])})
        elif path == "/v1/supplier_alkes/purchase-orders" and request.method == "POST":
            payload = request.post_data_json or {}
            state["po_payload"] = payload
            if not payload.get("lines") or not payload["lines"][0].get("uom_id"):
                fulfill(
                    route, {"detail": "PO line must include product, UOM, quantity and price"}, 422
                )
            else:
                fulfill(
                    route,
                    {"id": "PO-TEST", "po_number": payload.get("po_number"), "status": "draft"},
                )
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
            page.on("pageerror", lambda error: print("BROWSER PAGE ERROR:", error))

            def log_console(message) -> None:
                if message.type == "error":
                    print("BROWSER CONSOLE ERROR:", message.text)

            def log_http_response(response) -> None:
                if response.status >= 400:
                    print(
                        "BROWSER HTTP RESPONSE:",
                        response.status,
                        response.request.method,
                        response.url,
                    )

            page.on("console", log_console)
            page.on("response", log_http_response)
            page.route("**/lumivara/auth/**", auth_mock)
            page.route("**/v1/**", api_mock)
            page.route("**/healthz", lambda route: fulfill(route, {"status": "ok"}))
            base_url = f"http://127.0.0.1:{server.server_port}"
            page.goto(
                base_url + "/?division=owner&token=browser-reset-token",
                wait_until="domcontentloaded",
            )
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

            page.fill("#auth-email", "owner@example.test")
            page.click("#auth-verify-email")
            page.wait_for_selector("#auth-email-verify-step:not([hidden])")
            assert state["email_otp_payload"] == {
                "email": "owner@example.test",
                "type": "email-verification",
            }
            page.click("#auth-email-verify-resend")
            page.wait_for_function(
                "document.getElementById('auth-message').textContent.includes('Permintaan kode baru')"
            )
            assert len(state["email_otp_requests"]) == 2
            assert state["email_otp_payload"] == {
                "email": "owner@example.test",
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
                "document.getElementById('auth-message').textContent.includes('berhasil diverifikasi. Silakan masuk.')"
            )
            assert state["email_verified"] is True

            page.goto(base_url + "/?division=owner", wait_until="domcontentloaded")
            page.fill("#auth-email", "owner@example.test")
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
            page.fill("#auth-email", "owner@example.test")
            page.fill("#auth-password", "browser-test-password")
            page.click("#auth-login")
            page.wait_for_selector("#page-owner.active")

            state["signed_in"] = False
            state["email"] = ""
            page.goto(base_url + "/?division=supplier_alkes", wait_until="domcontentloaded")
            page.fill("#auth-email", "division.admin@example.com")
            page.fill("#auth-password", "browser-test-password")
            page.click("#auth-login")
            page.wait_for_selector("#page-alkes.active")
            assert page.locator("#alkes-suppliers-count").inner_text() == "1"
            assert page.locator("#alkes-products-count").inner_text() == "1"
            assert page.locator('[data-page="cadas"]').is_hidden()
            assert page.locator('[data-page="imports"]').is_visible()
            page.click('[data-page="transactions"]')
            page.wait_for_selector("#page-transactions.active")

            # Every Supplier Alkes operation must render without a raw JSON editor or unresolved lookup.
            for operation_index in range(30):
                page.select_option("#tx-operation", index=operation_index)
                page.wait_for_function(
                    "document.getElementById('tx-form').dataset.ready === 'true'"
                )
            page.select_option("#tx-operation", index=0)
            page.wait_for_function("document.getElementById('tx-form').dataset.ready === 'true'")
            assert page.locator("#tx-payload").count() == 0
            assert page.locator("#tx-path-params").count() == 0
            page.wait_for_selector('#tx-form [data-path="supplier_id"]')
            page.fill('#tx-form [data-path="po_number"]', "PO-TEST")
            page.select_option('#tx-form [data-path="supplier_id"]', "SUP-1")
            page.fill('#tx-form [data-path="order_date"]', "2026-12-28")
            page.select_option('#tx-form [data-path="currency_code"]', "IDR")
            page.select_option('#tx-form [data-path="lines.0.product_id"]', "PROD-1")
            page.select_option('#tx-form [data-path="lines.0.uom_id"]', "UOM-1")
            page.fill('#tx-form [data-path="lines.0.ordered_qty"]', "1")
            page.fill('#tx-form [data-path="lines.0.unit_price"]', "0")
            assert page.locator("#tx-submit").is_disabled()
            page.check("#tx-confirm")
            assert page.locator("#tx-submit").is_enabled()
            page.click("#tx-submit")
            page.wait_for_function(
                "document.getElementById('tx-result').textContent.includes('PO-TEST')"
            )
            assert state["po_payload"]["supplier_id"] == "SUP-1"
            assert state["po_payload"]["lines"][0]["product_id"] == "PROD-1"
            assert state["po_payload"]["lines"][0]["uom_id"] == "UOM-1"
            assert state["mutation_requests"][-1]["method"] == "POST"
            assert state["mutation_requests"][-1]["key"]

            page.select_option("#tx-operation", index=12)
            page.wait_for_selector('#tx-path-form [data-path="recall_id"]')
            page.select_option('#tx-path-form [data-path="recall_id"]', "RCL-1")
            page.select_option('#tx-path-form [data-path="target_id"]', "TGT-1")
            page.select_option('#tx-form [data-path="containment_state"]', "customer_notified")
            page.fill('#tx-form [data-path="notes"]', "browser retry test")
            page.check("#tx-confirm")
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
            page.goto(base_url + "/?division=cadas", wait_until="domcontentloaded")
            page.fill("#auth-email", "cadas.admin@example.com")
            page.fill("#auth-password", "browser-test-password")
            page.click("#auth-login")
            page.wait_for_selector("#page-cadas.active")
            assert page.locator("#cadas-students-count").inner_text() == "1"
            assert page.locator("#cadas-tutors-count").inner_text() == "0"
            assert page.locator('[data-page="alkes"]').is_hidden()
            page.click('[data-page="transactions"]')
            page.wait_for_selector("#page-transactions.active")
            for operation_index in range(4):
                page.select_option("#tx-operation", index=operation_index)
                page.wait_for_function(
                    "document.getElementById('tx-form').dataset.ready === 'true'"
                )
            page.select_option("#tx-operation", index=3)
            page.wait_for_function("document.getElementById('tx-form').dataset.ready === 'true'")
            page.wait_for_selector('#tx-path-form [data-path="session_id"]')
            page.select_option('#tx-path-form [data-path="session_id"]', "SESSION-1")
            page.select_option('#tx-form [data-path="records.0.student_id"]', "STU-1")
            page.select_option('#tx-form [data-path="records.0.attendance_status"]', "present")
            page.check("#tx-confirm")
            page.click("#tx-submit")
            page.wait_for_function(
                "document.getElementById('tx-result').textContent.includes('SESSION-1')"
            )
            assert state["mutation_requests"][-1]["method"] == "PUT"
            assert state["mutation_requests"][-1]["key"]

            page.click('[data-page="cadas"]')
            page.click("#cadas-progress-load")
            page.wait_for_function(
                "document.getElementById('cadas-progress-table').textContent.includes('fractions/unit-01')"
            )
            page.click('[data-page="transactions"]')
            page.select_option("#tx-operation", index=4)
            page.wait_for_function("document.getElementById('tx-form').dataset.ready === 'true'")
            page.select_option('#tx-path-form [data-path="enrollment_id"]', "ENR-1")
            page.fill('#tx-form [data-path="progress_key"]', "fractions/unit-01")
            page.fill('#tx-form [data-path="title"]', "Pecahan dasar")
            page.select_option('#tx-form [data-path="status"]', "in_progress")
            page.fill('#tx-form [data-path="progress_percent"]', "25")
            page.check("#tx-confirm")
            page.click("#tx-submit")
            page.wait_for_function(
                "document.getElementById('tx-result').textContent.includes('PROG-1')"
            )
            assert state["mutation_requests"][-1]["path"] == "/v1/cadas/enrollments/ENR-1/progress"
            assert state["mutation_requests"][-1]["key"]

            state["signed_in"] = False
            state["email"] = ""
            page.goto(base_url + "/?division=supplier_alkes", wait_until="domcontentloaded")
            page.fill("#auth-email", "operator@example.com")
            page.fill("#auth-password", "browser-test-password")
            page.click("#auth-login")
            page.wait_for_selector("#page-alkes.active")
            assert page.locator('[data-page="cadas"]').is_hidden()
            page.click('[data-page="transactions"]')
            page.wait_for_selector("#page-transactions.active")
            page.check("#tx-confirm")
            assert page.locator("#tx-submit").is_disabled()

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
