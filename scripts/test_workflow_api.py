from api.index import app
from api.workflows import router

required = {
    ("POST", "/v1/{division}/purchase-orders"),
    ("POST", "/v1/{division}/purchase-orders/{po_id}/submit"),
    ("POST", "/v1/{division}/grn-staging"),
    ("POST", "/v1/{division}/grn-staging/{grn_id}/submit"),
    ("POST", "/v1/{division}/inventory/batches"),
    ("POST", "/v1/{division}/inventory/serials"),
    ("POST", "/v1/{division}/inventory/qc-inspections"),
    ("POST", "/v1/{division}/inventory/receipts"),
    ("GET", "/v1/{division}/inventory/fefo"),
    ("POST", "/v1/{division}/recalls"),
    ("POST", "/v1/{division}/recalls/{recall_id}/targets"),
    ("POST", "/v1/{division}/enrollments"),
    ("PATCH", "/v1/{division}/enrollments/{enrollment_id}/status"),
    ("POST", "/v1/{division}/class-sessions"),
    ("PUT", "/v1/{division}/class-sessions/{session_id}/attendance"),
}
actual = {
    (method, router.prefix + route.path)
    for route in router.routes
    for method in getattr(route, "methods", set())
}
missing = sorted(required - actual)
assert not missing, f"Missing workflow routes: {missing}"
assert router.prefix == "/v1/{division}"
assert app.title == "Lumivara API"
assert any(route.path == "/healthz" for route in app.routes)
print(f"workflow API route checks: PASS ({len(required)} required routes)")
