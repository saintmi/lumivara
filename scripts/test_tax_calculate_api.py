from datetime import date
from decimal import Decimal
from unittest.mock import patch

from fastapi import HTTPException

from api.workflows import tax_calculate


class FakeCursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self, row):
        self.row = row
        self.sql = None
        self.params = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, sql, params=None):
        self.sql = sql
        self.params = params
        return FakeCursor(self.row)


def test_tax_calculate_uses_approved_effective_dated_rule():
    row = {
        "code": "PPN-CI",
        "rule_code": "CI-PPN-GENERAL",
        "version_no": 3,
        "effective_from": date(2026, 1, 1),
        "effective_thru": date(2026, 12, 31),
        "rate": Decimal("11.0000"),
    }
    conn = FakeConnection(row)
    with (
        patch("api.workflows.current_user"),
        patch("api.workflows._division_connection", return_value=("dsn", "role", None)),
        patch("api.workflows.psycopg.connect", return_value=conn),
    ):
        result = tax_calculate(
            "supplier_alkes",
            "PPN-CI",
            "CI-PPN-GENERAL",
            Decimal("100000"),
            date(2026, 7, 1),
            {"sub": "synthetic-user"},
        )
    assert Decimal(result["tax_amount"]) == Decimal("11000")
    assert result["rule_code"] == "CI-PPN-GENERAL"
    assert result["version_no"] == 3
    assert "tr.status='approved'" in conn.sql
    assert "tr.effective_from <= %s" in conn.sql
    assert "tr.effective_thru >= %s" in conn.sql
    assert conn.params[-2:] == (date(2026, 7, 1), date(2026, 7, 1))


def test_tax_calculate_fails_closed_when_no_approved_rule_applies():
    conn = FakeConnection(None)
    with (
        patch("api.workflows.current_user"),
        patch("api.workflows._division_connection", return_value=("dsn", "role", None)),
        patch("api.workflows.psycopg.connect", return_value=conn),
    ):
        try:
            tax_calculate(
                "cadas",
                "PPN-CI",
                "CI-PPN-GENERAL",
                Decimal("100000"),
                date(2025, 12, 31),
                {"sub": "synthetic-user"},
            )
        except HTTPException as exc:
            assert exc.status_code == 422
        else:
            raise AssertionError("calculation without applicable approved rule must fail closed")


def test_tax_calculate_does_not_guess_when_rule_has_no_rate():
    row = {
        "code": "PPN-CI",
        "rule_code": "CI-FORMULA-ONLY",
        "version_no": 1,
        "effective_from": date(2026, 1, 1),
        "effective_thru": None,
        "rate": None,
    }
    conn = FakeConnection(row)
    with (
        patch("api.workflows.current_user"),
        patch("api.workflows._division_connection", return_value=("dsn", "role", None)),
        patch("api.workflows.psycopg.connect", return_value=conn),
    ):
        try:
            tax_calculate(
                "supplier_alkes",
                "PPN-CI",
                "CI-FORMULA-ONLY",
                Decimal("100000"),
                date(2026, 7, 1),
                {"sub": "synthetic-user"},
            )
        except HTTPException as exc:
            assert exc.status_code == 422
        else:
            raise AssertionError("rate-less rule must not produce an invented calculation")


def test_tax_calculate_rejects_negative_dpp_before_database_access():
    with (
        patch("api.workflows.current_user"),
        patch("api.workflows.psycopg.connect") as connect,
    ):
        try:
            tax_calculate(
                "supplier_alkes",
                "PPN-CI",
                "CI-PPN-GENERAL",
                Decimal("-1"),
                date(2026, 7, 1),
                {"sub": "synthetic-user"},
            )
        except HTTPException as exc:
            assert exc.status_code == 422
        else:
            raise AssertionError("negative DPP must be rejected")
        connect.assert_not_called()


if __name__ == "__main__":
    test_tax_calculate_uses_approved_effective_dated_rule()
    test_tax_calculate_fails_closed_when_no_approved_rule_applies()
    test_tax_calculate_does_not_guess_when_rule_has_no_rate()
    test_tax_calculate_rejects_negative_dpp_before_database_access()
    print("tax calculation API: PASS (effective-dated approved rules; fail-closed cases)")
