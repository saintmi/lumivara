"""Authenticated accounting lifecycle tests against disposable PostgreSQL 18."""

from __future__ import annotations

import os
import unittest
from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

from api.index import app
from api.main import verified_claims
from api.owner_mfa import owner_sensitive_claims

DIVISION = "supplier_alkes"


class AccountingHttpDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = get_test_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest(
                "BLOCKED_ENV: LUMIVARA_TEST_DATABASE_URL is not configured."
            )

        os.environ["DATABASE_URL_ALKES"] = cls.dsn
        cls.admin_subject = f"ci-accounting-admin-{uuid4().hex}"
        cls.cadas_admin_subject = f"ci-accounting-cadas-admin-{uuid4().hex}"
        cls.owner_subject = f"ci-accounting-owner-{uuid4().hex}"
        with connect_test_db(cls.dsn, row_factory=dict_row) as conn:
            division_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)
            ).fetchone()["id"]
            for subject, role, display_name in (
                (cls.admin_subject, "division_admin", "CI Accounting Admin"),
                (cls.owner_subject, "owner", "CI Accounting Owner"),
            ):
                user = conn.execute(
                    """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                       VALUES (%s,%s,%s,true) RETURNING id""",
                    (subject, f"{subject}@example.invalid", display_name),
                ).fetchone()
                conn.execute(
                    """INSERT INTO core.division_memberships(user_id,division_id,role_code)
                       VALUES (%s,%s,%s)""",
                    (user["id"], division_id, role),
                )

            legal_entity_id = conn.execute(
                "SELECT id FROM core.legal_entities WHERE division_id=%s",
                (division_id,),
            ).fetchone()["id"]
            cls.period_id = str(
                conn.execute(
                    """INSERT INTO finance.fiscal_periods
                         (division_id,legal_entity_id,period_code,start_date,end_date)
                       VALUES (%s,%s,%s,DATE '2026-01-01',DATE '2027-12-31')
                       RETURNING id""",
                    (division_id, legal_entity_id, f"CI-API-{uuid4().hex[:12]}"),
                ).fetchone()["id"]
            )
            cls.cash_account_id = str(
                conn.execute(
                    """INSERT INTO finance.accounts
                         (division_id,legal_entity_id,code,name,type,normal_side)
                       VALUES (%s,%s,%s,'CI cash account','asset','debit')
                       RETURNING id""",
                    (division_id, legal_entity_id, f"CI-CASH-{uuid4().hex[:12]}"),
                ).fetchone()["id"]
            )
            cls.equity_account_id = str(
                conn.execute(
                    """INSERT INTO finance.accounts
                         (division_id,legal_entity_id,code,name,type,normal_side)
                       VALUES (%s,%s,%s,'CI equity account','equity','credit')
                       RETURNING id""",
                    (division_id, legal_entity_id, f"CI-EQUITY-{uuid4().hex[:12]}"),
                ).fetchone()["id"]
            )
            cadas_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code='cadas'"
            ).fetchone()["id"]
            cadas_entity_id = conn.execute(
                "SELECT id FROM core.legal_entities WHERE division_id=%s", (cadas_id,)
            ).fetchone()["id"]
            cadas_user = conn.execute(
                """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                   VALUES (%s,%s,'CI CADAS Accounting Admin',true) RETURNING id""",
                (cls.cadas_admin_subject, f"{cls.cadas_admin_subject}@example.invalid"),
            ).fetchone()
            conn.execute(
                """INSERT INTO core.division_memberships(user_id,division_id,role_code)
                   VALUES (%s,%s,'division_admin')""",
                (cadas_user["id"], cadas_id),
            )
            cls.cadas_period_id = str(
                conn.execute(
                    """INSERT INTO finance.fiscal_periods
                         (division_id,legal_entity_id,period_code,start_date,end_date)
                       VALUES (%s,%s,%s,DATE '2026-01-01',DATE '2027-12-31')
                       RETURNING id""",
                    (cadas_id, cadas_entity_id, f"CI-CADAS-API-{uuid4().hex[:10]}"),
                ).fetchone()["id"]
            )
            cls.cadas_account_id = str(
                conn.execute(
                    """INSERT INTO finance.accounts
                         (division_id,legal_entity_id,code,name,type,normal_side)
                       VALUES (%s,%s,%s,'CI CADAS cash account','asset','debit')
                       RETURNING id""",
                    (cadas_id, cadas_entity_id, f"CI-CADAS-{uuid4().hex[:12]}"),
                ).fetchone()["id"]
            )
            cls.cadas_equity_account_id = str(
                conn.execute(
                    """INSERT INTO finance.accounts
                         (division_id,legal_entity_id,code,name,type,normal_side)
                       VALUES (%s,%s,%s,'CI CADAS equity account','equity','credit')
                       RETURNING id""",
                    (cadas_id, cadas_entity_id, f"CI-CADAS-EQ-{uuid4().hex[:10]}"),
                ).fetchone()["id"]
            )

        cls.previous_verified = app.dependency_overrides.get(verified_claims)
        cls.previous_owner = app.dependency_overrides.get(owner_sensitive_claims)
        app.dependency_overrides[verified_claims] = lambda: {"sub": cls.admin_subject}
        app.dependency_overrides[owner_sensitive_claims] = lambda: {
            "sub": cls.owner_subject
        }
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.pop(verified_claims, None)
        app.dependency_overrides.pop(owner_sensitive_claims, None)
        if cls.previous_verified is not None:
            app.dependency_overrides[verified_claims] = cls.previous_verified
        if cls.previous_owner is not None:
            app.dependency_overrides[owner_sensitive_claims] = cls.previous_owner

    def _journal_payload(
        self,
        number: str,
        account_id: str | None = None,
        period_id: str | None = None,
        equity_account_id: str | None = None,
    ):
        return {
            "journal_number": number,
            "entry_date": date.today().isoformat(),
            "period_id": period_id or self.period_id,
            "description": "Authenticated API lifecycle acceptance",
            "lines": [
                {
                    "account_id": account_id or self.cash_account_id,
                    "debit": "125.00",
                    "credit": "0",
                },
                {
                    "account_id": equity_account_id or self.equity_account_id,
                    "debit": "0",
                    "credit": "125.00",
                },
            ],
        }

    def test_authenticated_journal_opening_balance_reversal_and_period_lifecycle(self):
        base = f"/v1/{DIVISION}/accounting"
        payload = self._journal_payload(f"CI-API-JE-{uuid4().hex[:12]}")
        create_key = f"CI-API-CREATE-{uuid4().hex}"
        created = self.client.post(
            f"{base}/journals", json=payload, headers={"Idempotency-Key": create_key}
        )
        self.assertEqual(created.status_code, 201, created.text)
        replay = self.client.post(
            f"{base}/journals", json=payload, headers={"Idempotency-Key": create_key}
        )
        self.assertEqual(replay.status_code, 201, replay.text)
        journal_id = created.json()["journal"]["id"]
        self.assertEqual(replay.json()["journal"]["id"], journal_id)

        changed_payload = {**payload, "description": "Changed request"}
        conflict = self.client.post(
            f"{base}/journals",
            json=changed_payload,
            headers={"Idempotency-Key": create_key},
        )
        self.assertEqual(conflict.status_code, 409, conflict.text)

        posted = self.client.post(
            f"{base}/journals/{journal_id}/post",
            headers={"Idempotency-Key": f"CI-API-POST-{uuid4().hex}"},
        )
        self.assertEqual(posted.status_code, 200, posted.text)
        self.assertEqual(posted.json()["journal"]["status"], "posted")

        reversed_response = self.client.post(
            f"{base}/journals/{journal_id}/reverse",
            json={
                "reversal_number": f"CI-API-REV-{uuid4().hex[:12]}",
                "reversal_date": date.today().isoformat(),
                "description": "API reversal acceptance",
            },
            headers={"Idempotency-Key": f"CI-API-REVERSAL-{uuid4().hex}"},
        )
        self.assertEqual(reversed_response.status_code, 200, reversed_response.text)
        self.assertEqual(reversed_response.json()["reversal"]["status"], "posted")

        opening_payload = {
            "journal_number": f"CI-API-OPEN-{uuid4().hex[:12]}",
            "period_id": self.period_id,
            "description": "API opening balance acceptance",
            "lines": payload["lines"],
        }
        opening = self.client.post(
            f"{base}/opening-balances",
            json=opening_payload,
            headers={"Idempotency-Key": f"CI-API-OPEN-{uuid4().hex}"},
        )
        self.assertEqual(opening.status_code, 201, opening.text)
        opening_id = opening.json()["opening_balance"]["id"]
        opening_post = self.client.post(
            f"{base}/journals/{opening_id}/post",
            headers={"Idempotency-Key": f"CI-API-OPEN-POST-{uuid4().hex}"},
        )
        self.assertEqual(opening_post.status_code, 200, opening_post.text)

        reconciliation = self.client.get(
            f"{base}/reconciliation", params={"period_id": self.period_id}
        )
        self.assertEqual(reconciliation.status_code, 200, reconciliation.text)
        self.assertTrue(reconciliation.json()["trial_balance"]["balanced"])

        closed = self.client.post(
            f"{base}/periods/{self.period_id}/close",
            headers={"Idempotency-Key": f"CI-API-CLOSE-{uuid4().hex}"},
        )
        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertTrue(closed.json()["period"]["is_closed"])

        reopened = self.client.post(
            f"{base}/periods/{self.period_id}/reopen",
            json={"reason": "CI acceptance verifies controlled period reopening."},
            headers={"Idempotency-Key": f"CI-API-REOPEN-{uuid4().hex}"},
        )
        self.assertEqual(reopened.status_code, 200, reopened.text)
        self.assertFalse(reopened.json()["period"]["is_closed"])

    def test_cross_entity_account_cannot_be_used_in_journal(self):
        payload = self._journal_payload(
            f"CI-API-CROSS-{uuid4().hex[:12]}", account_id=self.cadas_account_id
        )
        response = self.client.post(
            f"/v1/{DIVISION}/accounting/journals",
            json=payload,
            headers={"Idempotency-Key": f"CI-API-CROSS-{uuid4().hex}"},
        )
        self.assertEqual(response.status_code, 422, response.text)

    def test_cadas_accounting_api_and_cross_entity_rejection(self):
        previous = app.dependency_overrides[verified_claims]
        app.dependency_overrides[verified_claims] = lambda: {
            "sub": self.cadas_admin_subject
        }
        try:
            base = "/v1/cadas/accounting"
            payload = self._journal_payload(
                f"CI-CADAS-JE-{uuid4().hex[:12]}",
                account_id=self.cadas_account_id,
                period_id=self.cadas_period_id,
                equity_account_id=self.cadas_equity_account_id,
            )
            created = self.client.post(
                f"{base}/journals",
                json=payload,
                headers={"Idempotency-Key": f"CI-CADAS-CREATE-{uuid4().hex}"},
            )
            self.assertEqual(created.status_code, 201, created.text)
            journal_id = created.json()["journal"]["id"]
            posted = self.client.post(
                f"{base}/journals/{journal_id}/post",
                headers={"Idempotency-Key": f"CI-CADAS-POST-{uuid4().hex}"},
            )
            self.assertEqual(posted.status_code, 200, posted.text)
            reconciliation = self.client.get(
                f"{base}/reconciliation", params={"period_id": self.cadas_period_id}
            )
            self.assertEqual(reconciliation.status_code, 200, reconciliation.text)
            self.assertTrue(reconciliation.json()["trial_balance"]["balanced"])

            cross_payload = self._journal_payload(
                f"CI-CADAS-CROSS-{uuid4().hex[:12]}",
                account_id=self.cash_account_id,
                period_id=self.cadas_period_id,
                equity_account_id=self.cadas_equity_account_id,
            )
            cross = self.client.post(
                f"{base}/journals",
                json=cross_payload,
                headers={"Idempotency-Key": f"CI-CADAS-CROSS-{uuid4().hex}"},
            )
            self.assertEqual(cross.status_code, 422, cross.text)
        finally:
            app.dependency_overrides[verified_claims] = previous


if __name__ == "__main__":
    unittest.main()
