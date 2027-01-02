from pathlib import Path


def test_frontend_is_publishable_and_honest():
    page = Path("public/index.html")
    assert page.is_file()
    html = page.read_text(encoding="utf-8")
    for marker in (
        '<html lang="id">',
        "<title>Lumivara ERP</title>",
        'id="page-overview"',
        'id="page-alkes"',
        'id="page-cadas"',
        'fetch("/healthz"',
        "Neon Auth",
        "Finance &amp; Accounting Lumivara",
        "Database production sudah termigrasi sampai 0026.",
        "Penggunaan transaksi tetap memerlukan konfigurasi awal yang sah",
    ):
        assert marker in html
    assert "Odoo" not in html
    assert "Login belum diaktifkan" not in html
    assert 'id="auth-email" type="email" autocomplete="username" required' in html
    email_line = next(line for line in html.splitlines() if 'id="auth-email"' in line)
    assert "value=" not in email_line
    assert "installPasswordVisibility" in html and "MutationObserver" in html
    assert "DATABASE_URL_" not in html
    assert "JWT_JWKS_URL" not in html
    assert 'Authorization:"Bearer "+token' in html
    assert "Bearer eyJ" not in html
    assert 'id="auth-password" type="password"' in html


test_frontend_is_publishable_and_honest()

html = Path("public/index.html").read_text(encoding="utf-8")
assert 'id="auth-overlay"' in html
assert 'id="page-owner"' in html
assert 'id="page-transactions"' in html
assert 'id="page-imports"' in html
assert "/v1/owner/mfa/status" in html
for marker in (
    'id="owner-mfa-enroll"',
    'id="owner-mfa-confirm"',
    'id="owner-mfa-verify"',
    'id="owner-mfa-enforce"',
    'id="owner-config-save"',
    'id="owner-tax-category-add"',
):
    assert marker in html, marker
for route in (
    "/v1/owner/mfa/enroll",
    "/v1/owner/mfa/confirm",
    "/v1/owner/mfa/verify",
    "/v1/owner/mfa/enforce",
    "/owner/tax-configuration",
):
    assert route in html, route
print("Lumivara Neon Auth Owner workspace shell: PASS")

# Guided transaction forms must replace hand-entered JSON and raw path UUIDs.
for marker in (
    'id="tx-form"',
    'id="tx-path-form"',
    'id="tx-confirm"',
    'id="tx-refresh-lookups"',
    "function renderOperationForm()",
    "function loadLookup(resource)",
    "function isOptionalField(key)",
    'multiple?"multi":"lookup"',
):
    assert marker in html, marker
assert 'id="tx-payload"' not in html
assert 'id="tx-path-params"' not in html
assert "catalog/" in html and "workflows/" in html
print("Lumivara guided transaction form shell and lookup contract: PASS")

# Dedicated division dashboards must be API-backed and keep their own navigation.
for marker in (
    'id="page-alkes"',
    'id="page-cadas"',
    "Dashboard Supplier Alkes",
    "Dashboard CADAS",
    'id="alkes-suppliers-count"',
    'id="alkes-products-count"',
    'id="alkes-warehouses-count"',
    'id="cadas-students-count"',
    'id="cadas-tutors-count"',
    'id="cadas-services-count"',
    'id="cadas-progress-enrollment"',
    'id="cadas-progress-load"',
    'id="cadas-progress-table"',
    'id="cadas-action-progress"',
    "function loadCadasProgressReport()",
    "Catat progress belajar",
    "function loadAlkesDashboard()",
    "function loadCadasDashboard()",
    "function loadAlkesCatalog()",
    "function loadCadasCatalog()",
    "function loadAlkesWorkflow()",
    "function loadCadasWorkflow()",
    "function openDivisionOperation(",
    'wire("alkes-action-po"',
    'wire("cadas-action-enrollment"',
    'wire("cadas-action-progress"',
    'id="page-owner"',
):
    assert marker in html, marker
assert (
    ':division==="supplier_alkes"?["alkes","inventory","purchasing","distribution","equipment"]:["cadas"]'
    in html
)
assert '"/v1/"+activeDivision+"/"+path+encodeURIComponent(resource)+"?limit=100"' in html
assert 'button.disabled=role!=="division_admin"' in html
print("Lumivara dedicated Alkes/CADAS operational dashboards and role-gated quick actions: PASS")
