from api.main import CATALOGS, app

expected = {
    "supplier_alkes": {"suppliers", "products", "warehouses", "units", "categories"},
    "cadas": {"students", "tutors", "services", "class_groups"},
}
assert {division: set(resources) for division, resources in CATALOGS.items()} == expected

routes = {
    (tuple(sorted(route.methods or [])), route.path)
    for route in app.routes
    if hasattr(route, "methods")
}
assert (("GET",), "/v1/{division}/catalog/{resource}") in routes
assert (("GET",), "/healthz") in routes
assert (("GET",), "/readyz") in routes
assert (("GET",), "/v1/{division}/me") in routes

for resources in CATALOGS.values():
    for table, columns in resources.values():
        assert table.count(".") == 1
        assert all(column.replace("_", "").isalnum() for column in columns)
        assert columns[0] == "id"
print("catalog API route and server-side allowlist checks: PASS")
