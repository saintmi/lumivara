"""Shared test environment guard for Lumivara integration tests.

All integration tests must call validate_test_env() before connecting to any database.

Guard rules (per REVISED PROMPT Section 3):
1. Fail closed if LUMIVARA_TEST_MODE is not explicitly enabled.
2. Allow only loopback hostnames: 127.0.0.1, localhost, ::1.
3. Reject public/remote hostnames, NeonDB, and unverifiable hosts.
4. Require database name to start with lumivara_test_.
5. Verify server address after connection via inet_server_addr().
6. Reject connections if server address is not loopback.
7. Reject connections if database is not an expected test database.
8. No fallback to production DSN if test DSN is missing.
"""

from __future__ import annotations

import ipaddress
import os
from urllib.parse import urlparse

LOOPBACK_HOSTNAMES = {"127.0.0.1", "localhost", "::1"}
TEST_DATABASE_PREFIX = "lumivara_test_"


def _parse_dsn_host(dsn: str) -> str | None:
    """Extract host from a PostgreSQL DSN, handling IPv6 loopback."""
    # Handle IPv6 bracket syntax: [::1]
    if dsn.startswith("postgresql://[") or dsn.startswith("postgresql://["):
        start = dsn.index("[") + 1
        end = dsn.index("]", start)
        candidate = dsn[start:end]
        if candidate in LOOPBACK_HOSTNAMES:
            return candidate
    try:
        parsed = urlparse(dsn)
        return parsed.hostname
    except Exception:
        return None


def _parse_dsn_database(dsn: str) -> str | None:
    """Extract database name from a PostgreSQL DSN."""
    try:
        parsed = urlparse(dsn)
        return parsed.path.lstrip("/") if parsed.path else None
    except Exception:
        return None


def validate_test_env(dsn: str | None) -> None:
    """Fail closed unless all guard conditions pass.

    Raises RuntimeError if the DSN cannot be safely used for integration testing.
    """
    if dsn is None:
        # No DSN configured: tests will be skipped with BLOCKED_ENV by callers.
        return

    test_mode = os.environ.get("LUMIVARA_TEST_MODE", "").lower() in ("1", "true", "yes")
    if not test_mode:
        raise RuntimeError("BLOCKED_ENV: LUMIVARA_TEST_MODE=1 is required to run integration tests")

    host = _parse_dsn_host(dsn)
    if host is None:
        raise RuntimeError("BLOCKED_ENV: Invalid DSN (cannot extract hostname)")

    if host.lower() not in LOOPBACK_HOSTNAMES:
        raise RuntimeError(f"BLOCKED_ENV: Refusing non-loopback test host '{host}'")

    database = _parse_dsn_database(dsn)
    if database is None:
        raise RuntimeError("BLOCKED_ENV: Invalid DSN (cannot extract database)")

    if not database.startswith(TEST_DATABASE_PREFIX):
        raise RuntimeError(
            f"BLOCKED_ENV: Refusing database '{database}' "
            f"(must start with '{TEST_DATABASE_PREFIX}')"
        )

    if any(part in database for part in ("prod", "production", "live")):
        raise RuntimeError("BLOCKED_ENV: Refusing database name that looks like production")


def get_test_dsn(env_name: str = "LUMIVARA_TEST_DATABASE_URL") -> str | None:
    """Return the test DSN after passing the guard, or None if not configured."""
    dsn = os.environ.get(env_name)
    if dsn is None:
        return None
    validate_test_env(dsn)
    return dsn


def is_allowed_test_server_address(address: str | None) -> bool:
    """Allow loopback, plus private Docker bridge IPs only inside GitHub Actions.

    The DSN itself must still use a loopback hostname. GitHub Actions service
    containers are reached through a host loopback port mapping, while
    inet_server_addr() reports the container's private bridge address.
    """
    if address is None:
        return False
    try:
        parsed = ipaddress.ip_address(str(address))
    except ValueError:
        return False
    if parsed.is_loopback:
        return True
    github_actions = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
    ci = os.environ.get("CI", "").lower() == "true"
    return (
        github_actions
        and ci
        and parsed.is_private
        and not parsed.is_link_local
        and not parsed.is_multicast
        and not parsed.is_reserved
    )


def verify_server_is_loopback(conn) -> bool:
    """Verify loopback server, or an isolated private GitHub Actions service IP."""
    try:
        row = conn.execute("SELECT inet_server_addr() AS addr").fetchone()
        if row is None:
            return False
        return is_allowed_test_server_address(row["addr"])
    except Exception:
        return False


def verify_test_database(conn, expected_prefix: str = TEST_DATABASE_PREFIX) -> str:
    """Verify current_database() starts with the test prefix. Returns database name."""
    try:
        row = conn.execute("SELECT current_database() AS db").fetchone()
        if row is None:
            raise RuntimeError("BLOCKED_ENV: Cannot determine current_database()")
        db = row["db"]
        if not db.startswith(expected_prefix):
            raise RuntimeError(f"BLOCKED_ENV: Database '{db}' must start with '{expected_prefix}'")
        return db
    except Exception:
        raise


def connect_test_db(dsn: str, row_factory=None):
    """Open a guarded disposable test connection and verify the actual server."""
    import psycopg

    validate_test_env(dsn)
    kwargs = {"row_factory": row_factory} if row_factory is not None else {}
    conn = psycopg.connect(dsn, **kwargs)
    if not verify_server_is_loopback(conn):
        conn.close()
        raise RuntimeError("BLOCKED_ENV: inet_server_addr() is not loopback")
    verify_test_database(conn)
    return conn
