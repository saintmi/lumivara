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
        "autentikasi",
        "belum diaktifkan",
        "Odoo",
        "Neon PostgreSQL 18",
    ):
        assert marker in html
    assert "DATABASE_URL_" not in html
    assert "JWT_JWKS_URL" not in html
    assert "Bearer " not in html
    assert "password" not in html.lower() or "kata sandi" in html.lower()


html = Path("public/index.html").read_text(encoding="utf-8")
assert 'id="auth-overlay"' in html
assert 'id="page-owner"' in html
assert 'id="page-transactions"' in html
assert 'id="page-imports"' in html
assert "/v1/owner/mfa/status" in html
for obsolete_route in (
    "/v1/owner/mfa/enroll",
    "/v1/owner/mfa/confirm",
    "/v1/owner/mfa/verify",
):
    assert obsolete_route not in html, obsolete_route
print("Lumivara Neon Auth Owner workspace shell: PASS")
