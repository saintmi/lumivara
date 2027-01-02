from unittest.mock import patch

from fastapi import HTTPException

from api.index import app
from api.workflows import (
    WORKFLOW_READS,
    _context,
    _write_context,
    router,
    sensitive_division_claims,
)

required = {
    ("POST", "/v1/{division}/purchase-orders"),
    ("POST", "/v1/{division}/purchase-orders/{po_id}/submit"),
    ("POST", "/v1/{division}/purchase-orders/{po_id}/cancel"),
    ("POST", "/v1/{division}/grn-staging"),
    ("POST", "/v1/{division}/grn-staging/{grn_id}/submit"),
    ("POST", "/v1/{division}/grn-staging/{grn_id}/cancel"),
    ("POST", "/v1/{division}/inventory/batches"),
    ("POST", "/v1/{division}/inventory/serials"),
    ("POST", "/v1/{division}/inventory/qc-inspections"),
    ("POST", "/v1/{division}/inventory/quarantine-events"),
    ("POST", "/v1/{division}/inventory/quarantine-events/{event_id}/release"),
    ("GET", "/v1/{division}/inventory/fefo"),
    ("POST", "/v1/{division}/recalls"),
    ("POST", "/v1/{division}/recalls/{recall_id}/targets"),
    ("PATCH", "/v1/{division}/recalls/{recall_id}/targets/{target_id}"),
    ("POST", "/v1/{division}/recalls/{recall_id}/close"),
    ("POST", "/v1/{division}/enrollments"),
    ("PATCH", "/v1/{division}/enrollments/{enrollment_id}/status"),
    ("POST", "/v1/{division}/class-sessions"),
    ("PUT", "/v1/{division}/class-sessions/{session_id}/attendance"),
    ("PUT", "/v1/{division}/enrollments/{enrollment_id}/progress"),
    ("GET", "/v1/{division}/reports/learning-progress"),
    ("POST", "/v1/{division}/inventory/receipts"),
    ("POST", "/v1/{division}/sales-orders"),
    ("POST", "/v1/{division}/sales-orders/{order_id}/status"),
    ("POST", "/v1/{division}/picklists"),
    ("POST", "/v1/{division}/picklists/{picklist_id}/reserve"),
    ("POST", "/v1/{division}/picklists/{picklist_id}/cancel"),
    ("PATCH", "/v1/{division}/picklists/{picklist_id}/lines/{line_id}"),
    ("POST", "/v1/{division}/delivery-runs"),
    ("POST", "/v1/{division}/delivery-runs/{run_id}/dispatch"),
    ("POST", "/v1/{division}/delivery-runs/{run_id}/complete"),
    ("POST", "/v1/{division}/returns"),
    ("POST", "/v1/{division}/equipment/assets"),
    ("POST", "/v1/{division}/equipment/assets/{asset_id}/lifecycle-events"),
    ("POST", "/v1/{division}/equipment/service-orders"),
    ("PATCH", "/v1/{division}/equipment/service-orders/{service_order_id}/status"),
    ("GET", "/v1/{division}/students"),
    ("GET", "/v1/{division}/tutors"),
    ("GET", "/v1/{division}/services"),
    ("GET", "/v1/{division}/class-groups"),
    ("GET", "/v1/{division}/reports/enrollment-by-service"),
    ("GET", "/v1/{division}/reports/attendance-by-session"),
    ("GET", "/v1/{division}/owner/inspect/catalog/{resource}"),
    ("GET", "/v1/{division}/legal-entity"),
    ("GET", "/v1/{division}/knowledge/search"),
    ("POST", "/v1/{division}/knowledge/ingest"),
    ("GET", "/v1/{division}/accounting/trial-balance"),
    ("GET", "/v1/{division}/accounting/balance-sheet"),
    ("GET", "/v1/{division}/accounting/profit-loss"),
    ("GET", "/v1/{division}/accounting/cash-flow"),
    ("GET", "/v1/{division}/accounting/ledger"),
    ("GET", "/v1/{division}/tax/calculate"),
    ("PUT", "/v1/{division}/owner/legal-entity"),
    ("GET", "/v1/{division}/owner/tax-configuration"),
    ("PUT", "/v1/{division}/owner/tax-profile"),
    ("POST", "/v1/{division}/owner/tax-categories"),
    ("POST", "/v1/{division}/owner/tax-rules/drafts"),
    ("PATCH", "/v1/{division}/knowledge/{document_id}/status"),
    ("GET", "/v1/{division}/workflows/{resource}"),
    ("GET", "/v1/{division}/workflows/{resource}/{record_id}"),
}
actual = {
    (method, route.path) for route in router.routes for method in getattr(route, "methods", set())
}
missing = sorted(required - actual)
extra = sorted(actual - required)
assert not missing and not extra, (
    f"Workflow route contract mismatch; missing={missing}, extra={extra}"
)
for route in router.routes:
    if route.path.endswith("/owner/tax-configuration") or "/owner/inspect/catalog/" in route.path:
        assert any(
            dependency.call.__name__ == "owner_sensitive_claims"
            for dependency in route.dependant.dependencies
        ), f"Sensitive Owner read lacks MFA step-up: {route.path}"
    methods = getattr(route, "methods", set())
    if methods & {"POST", "PUT", "PATCH", "DELETE"}:
        if "/owner/" in route.path:
            assert any(
                dependency.call.__name__ == "owner_sensitive_claims"
                for dependency in route.dependant.dependencies
            ), f"Owner configuration mutation lacks step-up MFA: {route.path}"
            assert {"current_user", "_idempotency", "_audit"} <= set(
                route.endpoint.__code__.co_names
            ), (
                f"Owner configuration mutation lacks authorization, idempotency or audit: {route.path}"
            )
            idempotency = [
                parameter
                for parameter in route.dependant.header_params
                if parameter.alias == "Idempotency-Key"
            ]
            assert len(idempotency) == 1, f"Owner mutation requires idempotency: {route.path}"
            continue
        if "/knowledge/" in route.path and route.path.endswith("/status"):
            assert {
                "current_user",
                "_division_connection",
                "_idempotency",
                "_audit",
            } <= set(route.endpoint.__code__.co_names)
            assert any(
                dependency.call.__name__ == "sensitive_division_claims"
                for dependency in route.dependant.dependencies
            ), "Knowledge lifecycle mutation must enforce Owner MFA step-up"
            idempotency = [
                parameter
                for parameter in route.dependant.header_params
                if parameter.alias == "Idempotency-Key"
            ]
            assert len(idempotency) == 1, "Knowledge lifecycle mutation requires idempotency"
            continue
        parameters = route.dependant.header_params
        idempotency = [
            parameter for parameter in parameters if parameter.alias == "Idempotency-Key"
        ]
        assert len(idempotency) == 1, f"Mutation lacks exact Idempotency-Key header: {route.path}"
        assert "_write_context" in route.endpoint.__code__.co_names, (
            f"Mutation lacks server-side division_admin enforcement: {route.path}"
        )
assert router.prefix == "/v1/{division}"

with (
    patch("api.workflows.OWNER_EMAIL", "owner@example.test"),
    patch("api.workflows.owner_sensitive_claims") as step_up,
):
    sensitive_division_claims(
        "cadas",
        {"sub": "owner-subject", "email": "OWNER@EXAMPLE.TEST"},
        "Bearer test-owner-token",
        "test-step-up-token",
    )
    step_up.assert_called_once_with("Bearer test-owner-token", "test-step-up-token")

with (
    patch("api.workflows.OWNER_EMAIL", "owner@example.test"),
    patch("api.workflows.owner_sensitive_claims") as step_up,
):
    sensitive_division_claims(
        "supplier_alkes",
        {"sub": "division-subject", "email": "operator@example.test"},
        "Bearer test-division-token",
        None,
    )
    step_up.assert_not_called()

for division in ("supplier_alkes", "cadas"):
    with (
        patch("api.workflows.current_user", return_value={"role": "operator"}),
        patch("api.workflows._division_connection", return_value=("dsn", "role", None)),
    ):
        assert _context(division, {}, division)[0]["role"] == "operator"
        try:
            _write_context(division, {}, division)
        except HTTPException as exc:
            assert exc.status_code == 403
        else:
            raise AssertionError(f"Operator must not mutate {division} workflows")

with (
    patch("api.workflows.current_user", return_value={"role": "division_admin"}),
    patch("api.workflows._division_connection", return_value=("dsn", "role", None)),
):
    for division in ("supplier_alkes", "cadas"):
        assert _write_context(division, {}, division)[0]["role"] == "division_admin"
    try:
        _write_context("cadas", {}, "supplier_alkes")
    except HTTPException as exc:
        assert exc.status_code == 404
    else:
        raise AssertionError("Cross-division workflow access must be rejected")
assert app.title == "Lumivara API"
assert any(route.path == "/healthz" for route in app.routes)
print(
    f"workflow API route checks: PASS ({len(required)} routes; mutation idempotency headers verified)"
)

assert set(WORKFLOW_READS) == {"supplier_alkes", "cadas"}
assert "enrollments" in WORKFLOW_READS["cadas"]
assert WORKFLOW_READS["cadas"]["enrollments"][0] == "cadas.student_enrollments"
assert "enrollment_code" in WORKFLOW_READS["cadas"]["enrollments"][1]
for division, resources in WORKFLOW_READS.items():
    assert resources, f"Workflow read catalog is empty: {division}"
    for resource, (table, columns, order_by, has_id) in resources.items():
        assert table.startswith(("alkes.", "cadas."))
        assert columns and order_by in columns
        assert ("id" in columns) is has_id, f"Invalid id contract: {division}/{resource}"
print(f"workflow read catalogs: PASS ({sum(map(len, WORKFLOW_READS.values()))} resources)")
