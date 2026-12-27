import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    metadata = (ROOT / "pyproject.toml").read_text()
    assert 'name = "lumivara"' in metadata
    assert 'requires-python = ">=3.14,<3.15"' in metadata

    runtime = (ROOT / "requirements-runtime.txt").read_text()
    for dependency in ("fastapi", "psycopg", "PyJWT", "uvicorn"):
        assert dependency.lower() in runtime.lower(), f"Missing runtime dependency: {dependency}"

    api_entrypoint = ROOT / "api" / "main.py"
    vercel_entrypoint = ROOT / "api" / "index.py"
    odoo_adapter = ROOT / "api" / "odoo.py"
    outbox_worker = ROOT / "scripts" / "dispatch_odoo_outbox.py"
    assert api_entrypoint.is_file(), "Standalone API entrypoint is missing"
    assert vercel_entrypoint.is_file(), "Vercel Python entrypoint is missing"
    assert odoo_adapter.is_file(), "Odoo adapter is missing"
    assert outbox_worker.is_file(), "Odoo outbox worker is missing"

    migrations = sorted((ROOT / "db" / "migrations").glob("*.sql"))
    assert len(migrations) == 13, f"Expected 13 ordered migrations, found {len(migrations)}"
    for index, path in enumerate(migrations, start=1):
        assert re.match(rf"^{index:04d}_[a-z0-9_]+\.sql$", path.name), (
            f"Migration sequence is not contiguous: {path.name}"
        )

    tests = sorted((ROOT / "db" / "tests").glob("*.sql"))
    assert len(tests) == 10, f"Expected 10 database acceptance tests, found {len(tests)}"

    python_files = (
        list((ROOT / "api").rglob("*.py"))
        + list((ROOT / "scripts").rglob("*.py"))
        + list((ROOT / "odoo_addons").rglob("*.py"))
    )
    for path in python_files:
        compile(path.read_text(), str(path), "exec")

    print(
        "Standalone bootstrap checks: PASS "
        f"({len(migrations)} migrations, {len(tests)} SQL tests, "
        f"{len(python_files)} Python files compiled)"
    )


if __name__ == "__main__":
    main()
