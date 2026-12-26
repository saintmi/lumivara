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
