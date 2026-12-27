from api.index import app
from api.workflows import WORKFLOW_READS, router

required = {
    ("POST", "/v1/{division}/purchase-orders"),
    ("GET", "/v1/{division}/workflows/{resource}"),
    ("GET", "/v1/{division}/workflows/{resource}/{record_id}"),
    ("POST", "/v1/{division}/purchase-orders/{po_id}/submit"),
    ("POST", "/v1/{division}/grn-staging"),
    ("POST", "/v1/{division}/grn-staging/{grn_id}/submit"),
    ("POST", "/v1/{division}/inventory/batches"),
    ("POST", "/v1/{division}/inventory/serials"),
    ("POST", "/v1/{division}/inventory/qc-inspections"),
    ("POST", "/v1/{division}/inventory/quarantine-events"),
    ("POST", "/v1/{division}/inventory/quarantine-events/{event_id}/release"),
    ("POST", "/v1/{division}/inventory/receipts"),
    ("GET", "/v1/{division}/inventory/fefo"),
    ("POST", "/v1/{division}/recalls"),
    ("POST", "/v1/{division}/recalls/{recall_id}/targets"),
    ("PATCH", "/v1/{division}/recalls/{recall_id}/targets/{target_id}"),
    ("POST", "/v1/{division}/recalls/{recall_id}/close"),
    ("POST", "/v1/{division}/enrollments"),
    ("PATCH", "/v1/{division}/enrollments/{enrollment_id}/status"),
    ("PATCH", "/v1/{division}/equipment/service-orders/{service_order_id}/status"),
    ("POST", "/v1/{division}/class-sessions"),
    ("PUT", "/v1/{division}/class-sessions/{session_id}/attendance"),
}
actual = {
    (method, route.path) for route in router.routes for method in getattr(route, "methods", set())
}
missing = sorted(required - actual)
assert not missing, f"Missing workflow routes: {missing}"
assert router.prefix == "/v1/{division}"
assert app.title == "Lumivara API"
assert any(route.path == "/healthz" for route in app.routes)
print(f"workflow API route checks: PASS ({len(required)} required routes)")

assert set(WORKFLOW_READS) == {"supplier_alkes", "cadas"}
for division, resources in WORKFLOW_READS.items():
    assert resources, f"Workflow read catalog is empty: {division}"
    for resource, (table, columns, order_by, has_id) in resources.items():
        assert table.startswith(("alkes.", "cadas."))
        assert columns and order_by in columns
        assert ("id" in columns) is has_id, f"Invalid id contract: {division}/{resource}"
print(f"workflow read catalogs: PASS ({sum(map(len, WORKFLOW_READS.values()))} resources)")
