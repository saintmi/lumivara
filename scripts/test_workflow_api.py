from api.index import app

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
actual = {(method, route.path) for route in app.routes for method in getattr(route, "methods", set())}
print("registered workflow routes:", sorted(x for x in actual if "purchase-orders" in x[1] or "class-sessions" in x[1]))
missing = sorted(required - actual)
assert not missing, f"Missing workflow routes: {missing}"

from api.workflows import _idempotency

assert callable(_idempotency)
assert any(route.path == "/healthz" for route in app.routes)
print(f"workflow API route checks: PASS ({len(required)} required routes)")
