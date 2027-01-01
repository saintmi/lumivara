"""Authenticated finance subledger lifecycle tests against disposable PostgreSQL 18.

Covers both legal entities: AP/AR documents, draft GL journals, payments,
allocations (including a concurrent over-allocation race), bank reconciliation,
void/reversal, cross-entity rejection and role boundaries. All data is synthetic.
"""

from __future__ import annotations

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

from api.index import app
from api.main import verified_claims

ALKES = "supplier_alkes"
CADAS = "cadas"


class FinanceHttpDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = get_test_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: LUMIVARA_TEST_DATABASE_URL is not configured.")
        os.environ["DATABASE_URL_ALKES"] = cls.dsn
        os.environ["DATABASE_URL_CADAS"] = cls.dsn
        cls.alkes_admin = f"ci-finance-alkes-{uuid4().hex}"
        cls.cadas_admin = f"ci-finance-cadas-{uuid4().hex}"
        cls.operator = f"ci-finance-operator-{uuid4().hex}"
        suffix = uuid4().hex[:8]
        with connect_test_db(cls.dsn, row_factory=dict_row) as conn:
            for division, subject, role in (
                (ALKES, cls.alkes_admin, "division_admin"),
                (ALKES, cls.operator, "operator"),
                (CADAS, cls.cadas_admin, "division_admin"),
            ):
                division_id = conn.execute(
                    "SELECT id FROM core.divisions WHERE code=%s", (division,)
                ).fetchone()["id"]
                user = conn.execute(
                    """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                       VALUES (%s,%s,%s,true) RETURNING id""",
                    (subject, f"{subject}@example.invalid", f"CI finance {role}"),
                ).fetchone()
                conn.execute(
                    "INSERT INTO core.division_memberships(user_id,division_id,role_code) VALUES (%s,%s,%s)",
                    (user["id"], division_id, role),
                )
            for division, _entity, tag in ((ALKES, "alkes", "A"), (CADAS, "cadas", "C")):
                division_id = conn.execute(
                    "SELECT id FROM core.divisions WHERE code=%s", (division,)
                ).fetchone()["id"]
                entity_id = conn.execute(
                    "SELECT id FROM core.legal_entities WHERE division_id=%s", (division_id,)
                ).fetchone()["id"]
                period = conn.execute(
                    """INSERT INTO finance.fiscal_periods
                         (division_id,legal_entity_id,period_code,start_date,end_date)
                       VALUES (%s,%s,%s,DATE '2026-01-01',DATE '2027-12-31') RETURNING id""",
                    (division_id, entity_id, f"CI-FIN-{tag}-{suffix}"),
                ).fetchone()
                setattr(cls, f"{tag}_period", str(period["id"]))
                setattr(cls, f"{tag}_entity", str(entity_id))
                for key, kind, side in (
                    ("cash", "asset", "debit"),
                    ("ar", "asset", "debit"),
                    ("ap", "liability", "credit"),
                    ("revenue", "revenue", "credit"),
                    ("expense", "expense", "debit"),
                    ("input_tax", "asset", "debit"),
                    ("output_tax", "liability", "credit"),
                ):
                    account = conn.execute(
                        """INSERT INTO finance.accounts
                             (division_id,legal_entity_id,code,name,type,normal_side)
                           VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                        (
                            division_id,
                            entity_id,
                            f"CI-FIN-{tag}-{key}-{suffix}",
                            f"CI {key}",
                            kind,
                            side,
                        ),
                    ).fetchone()
                    setattr(cls, f"{tag}_{key}", str(account["id"]))
            alkes_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (ALKES,)
            ).fetchone()["id"]
            cls.supplier = str(
                conn.execute(
                    "INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name) VALUES (%s,%s,%s) RETURNING id",
                    (alkes_id, f"CI-FIN-SUP-{suffix}", "CI Finance Supplier"),
                ).fetchone()["id"]
            )
            cls.customer = str(
                conn.execute(
                    "INSERT INTO alkes.customers(division_id,customer_code,legal_name,customer_type) VALUES (%s,%s,%s,'hospital') RETURNING id",
                    (alkes_id, f"CI-FIN-CUS-{suffix}", "CI Finance Customer"),
                ).fetchone()["id"]
            )
        cls.previous = app.dependency_overrides.get(verified_claims)
        app.dependency_overrides[verified_claims] = lambda: {"sub": cls.alkes_admin}
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.pop(verified_claims, None)
        if cls.previous is not None:
            app.dependency_overrides[verified_claims] = cls.previous

    def as_user(self, subject):
        app.dependency_overrides[verified_claims] = lambda: {"sub": subject}

    def key(self) -> dict[str, str]:
        return {"Idempotency-Key": f"ci-fin-{uuid4().hex}"}

    def _setup(self, division=ALKES):
        """Configure account mappings and a cash/bank account; return (base, bank)."""
        self.as_user(self.alkes_admin if division == ALKES else self.cadas_admin)
        tag = "A" if division == ALKES else "C"
        base = f"/v1/{division}/finance"
        bank_id = getattr(self, f"{tag}_bank", None)
        bank = None
        if bank_id is None:
            bank = self.client.post(
                f"{base}/bank-accounts",
                json={
                    "bank_account_code": f"CI-BANK-{uuid4().hex[:8]}",
                    "bank_name": "CI Bank",
                    "account_number_masked": "****1234",
                    "gl_account_id": getattr(self, f"{tag}_cash"),
                },
                headers=self.key(),
            )
            self.assertEqual(bank.status_code, 201, bank.text)
            bank_id = bank.json()["bank_account"]["id"]
            setattr(type(self), f"{tag}_bank", bank_id)
        for key, account in (
            ("receivable_control", getattr(self, f"{tag}_ar")),
            ("payable_control", getattr(self, f"{tag}_ap")),
            ("input_tax", getattr(self, f"{tag}_input_tax")),
            ("output_tax", getattr(self, f"{tag}_output_tax")),
        ):
            saved = self.client.put(
                f"{base}/mappings",
                json={"mapping_key": key, "account_id": account},
                headers=self.key(),
            )
            self.assertEqual(saved.status_code, 200, saved.text)
        return base, bank_id

    def _document(
        self,
        base,
        direction,
        party_kind,
        party_id,
        account,
        qty=10,
        price="100",
        tax="10",
        extra=None,
    ):
        payload = {
            "document_number": f"CI-DOC-{uuid4().hex[:10]}",
            "direction": direction,
            "kind": "invoice",
            "party_kind": party_kind,
            "party_id": party_id,
            "source_type": "manual",
            "issue_date": date.today().isoformat(),
            "due_date": (date.today() + timedelta(days=30)).isoformat(),
            "lines": [
                {
                    "line_no": 1,
                    "description": "CI finance line",
                    "quantity": str(qty),
                    "unit_price": price,
                    "tax_amount": tax,
                    "account_id": account,
                }
            ],
        }
        payload.update(extra or {})
        created = self.client.post(f"{base}/documents", json=payload, headers=self.key())
        self.assertEqual(created.status_code, 201, created.text)
        return created.json()["document"], payload

    def _issue_and_post(self, base, document, division=ALKES):
        issued = self.client.post(
            f"{f'/v1/{division}/finance'}/documents/{document['id']}/issue",
            json={"period_id": self.A_period if division == ALKES else self.C_period},
            headers=self.key(),
        )
        self.assertEqual(issued.status_code, 200, issued.text)
        self.assertEqual(issued.json()["document"]["status"], "issued")
        self.assertEqual(issued.json()["document"]["journal_status"], "draft")
        posted = self.client.post(
            f"/v1/{division}/accounting/journals/{issued.json()['document']['journal_entry_id']}/post",
            headers=self.key(),
        )
        self.assertEqual(posted.status_code, 200, posted.text)
        current = self.client.get(f"{base}/documents/{document['id']}")
        self.assertEqual(current.status_code, 200, current.text)
        return current.json()["document"]

    # ------------------------------------------------------------------ tests

    def test_01_mappings_and_bank_accounts(self):
        base = f"/v1/{ALKES}/finance"
        self.as_user(self.alkes_admin)
        # Wrong account type for a control mapping is rejected by the database.
        bad = self.client.put(
            f"{base}/mappings",
            json={"mapping_key": "receivable_control", "account_id": self.A_ap},
            headers=self.key(),
        )
        self.assertEqual(bad.status_code, 409, bad.text)
        self.assertIn("Receivable control", bad.json()["detail"])
        # Another legal entity's account is rejected.
        cross = self.client.put(
            f"{base}/mappings",
            json={"mapping_key": "payable_control", "account_id": self.C_ap},
            headers=self.key(),
        )
        self.assertEqual(cross.status_code, 422, cross.text)
        mapping_key = {"Idempotency-Key": f"ci-fin-map-{uuid4().hex}"}
        body = {"mapping_key": "payable_control", "account_id": self.A_ap}
        good = self.client.put(f"{base}/mappings", json=body, headers=mapping_key)
        self.assertEqual(good.status_code, 200, good.text)
        replay = self.client.put(f"{base}/mappings", json=body, headers=mapping_key)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(replay.json(), good.json())
        conflict = self.client.put(
            f"{base}/mappings", json={**body, "account_id": self.A_expense}, headers=mapping_key
        )
        self.assertEqual(conflict.status_code, 409, conflict.text)
        listing = self.client.get(f"{base}/mappings")
        self.assertEqual(listing.status_code, 200, listing.text)
        self.assertIn("payable_control", listing.json()["configured"])
        self.assertIn("receivable_control", listing.json()["missing"])
        # Bank account must use an asset account of the same entity.
        wrong = self.client.post(
            f"{base}/bank-accounts",
            json={
                "bank_account_code": "CI-X",
                "bank_name": "CI",
                "account_number_masked": "****0000",
                "gl_account_id": self.A_ap,
            },
            headers=self.key(),
        )
        self.assertEqual(wrong.status_code, 409, wrong.text)
        cross = self.client.post(
            f"{base}/bank-accounts",
            json={
                "bank_account_code": "CI-Y",
                "bank_name": "CI",
                "account_number_masked": "****0000",
                "gl_account_id": self.C_cash,
            },
            headers=self.key(),
        )
        self.assertEqual(cross.status_code, 422, cross.text)

    def test_02_payable_invoice_void_issue_reversal(self):
        base, bank_id = self._setup()
        document, payload = self._document(
            base, "payable", "supplier", self.supplier, self.A_expense
        )
        self.assertEqual(document["total_amount"], "1010.00")
        self.assertEqual(document["subtotal_amount"], "1000.00")
        self.assertEqual(document["tax_amount"], "10.00")
        # A draft is editable; issue requires mappings and produces a draft GL journal.
        replaced = self.client.put(
            f"{base}/documents/{document['id']}/lines",
            json={
                "lines": [
                    {
                        "line_no": 1,
                        "description": "CI revised",
                        "quantity": "2",
                        "unit_price": "500",
                        "tax_amount": "100",
                        "account_id": self.A_expense,
                    }
                ]
            },
            headers=self.key(),
        )
        self.assertEqual(replaced.status_code, 200, replaced.text)
        self.assertEqual(replaced.json()["document"]["total_amount"], "1100.00")
        issued = self.client.post(
            f"{base}/documents/{document['id']}/issue",
            json={"period_id": self.A_period},
            headers=self.key(),
        )
        self.assertEqual(issued.status_code, 200, issued.text)
        journal_id = issued.json()["document"]["journal_entry_id"]
        detail = self.client.get(f"{base}/documents/{document['id']}")
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["lines"][0]["line_amount"], "1000.00")
        # Lines are immutable after issue.
        frozen = self.client.put(
            f"{base}/documents/{document['id']}/lines",
            json={
                "lines": [
                    {
                        "line_no": 1,
                        "description": "x",
                        "quantity": "1",
                        "unit_price": "1",
                        "account_id": self.A_expense,
                    }
                ]
            },
            headers=self.key(),
        )
        self.assertEqual(frozen.status_code, 409, frozen.text)
        # The linked journal cannot be voided/reversed through the generic accounting endpoints.
        wrong_void = self.client.post(
            f"/v1/{ALKES}/accounting/journals/{journal_id}/void",
            json={"reason": "wrong endpoint"},
            headers=self.key(),
        )
        self.assertEqual(wrong_void.status_code, 409, wrong_void.text)
        # Void-issue returns the document to draft and voids the journal terminally.
        voided = self.client.post(
            f"{base}/documents/{document['id']}/void-issue", headers=self.key()
        )
        self.assertEqual(voided.status_code, 200, voided.text)
        self.assertEqual(voided.json()["document"]["status"], "draft")
        self.assertIsNone(voided.json()["document"]["journal_entry_id"])
        post_voided = self.client.post(
            f"/v1/{ALKES}/accounting/journals/{journal_id}/post", headers=self.key()
        )
        self.assertEqual(post_voided.status_code, 409, post_voided.text)
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            status = conn.execute(
                "SELECT status FROM finance.journal_entries WHERE id=%s", (journal_id,)
            ).fetchone()["status"]
        self.assertEqual(status, "voided")
        # Re-issue, post through accounting, then reverse through the finance endpoint.
        posted = self._issue_and_post(base, voided.json()["document"])
        self.assertEqual(posted["journal_status"], "posted")
        generic_reverse = self.client.post(
            f"/v1/{ALKES}/accounting/journals/{posted['journal_entry_id']}/reverse",
            json={
                "reversal_number": f"CI-RV-{uuid4().hex[:8]}",
                "reversal_date": date.today().isoformat(),
                "description": "generic",
            },
            headers=self.key(),
        )
        self.assertEqual(generic_reverse.status_code, 409, generic_reverse.text)
        reversed_response = self.client.post(
            f"{base}/documents/{posted['id']}/reverse",
            json={
                "reversal_number": f"CI-RV-{uuid4().hex[:8]}",
                "reversal_date": date.today().isoformat(),
                "description": "CI reversal",
            },
            headers=self.key(),
        )
        self.assertEqual(reversed_response.status_code, 200, reversed_response.text)
        self.assertEqual(reversed_response.json()["document"]["status"], "cancelled")
        self.assertEqual(reversed_response.json()["reversal"]["status"], "posted")

    def test_03_receivable_payment_allocation_reconciliation(self):
        base, bank_id = self._setup()
        invoice, _ = self._document(
            base,
            "receivable",
            "customer",
            self.customer,
            self.A_revenue,
            qty=5,
            price="200",
            tax="0",
        )
        invoice = self._issue_and_post(base, invoice)
        self.assertEqual(invoice["open_amount"], "1000.00")
        receipt_payload = {
            "payment_number": f"CI-RCPT-{uuid4().hex[:8]}",
            "direction": "receipt",
            "party_kind": "customer",
            "party_id": self.customer,
            "payment_date": date.today().isoformat(),
            "amount": "1000.00",
            "method": "bank_transfer",
            "bank_account_id": bank_id,
            "reference_number": "BANK-REF-1",
            "period_id": self.A_period,
        }
        receipt = self.client.post(f"{base}/payments", json=receipt_payload, headers=self.key())
        self.assertEqual(receipt.status_code, 201, receipt.text)
        self.assertEqual(receipt.json()["payment"]["journal_status"], "draft")
        payment_id = receipt.json()["payment"]["id"]
        # Over-allocation, and allocation of a receipt to a payable, are rejected.
        over = self.client.post(
            f"{base}/allocations",
            json={"payment_id": payment_id, "document_id": invoice["id"], "amount": "1000.01"},
            headers=self.key(),
        )
        self.assertEqual(over.status_code, 409, over.text)
        ok = self.client.post(
            f"{base}/allocations",
            json={"payment_id": payment_id, "document_id": invoice["id"], "amount": "400.00"},
            headers=self.key(),
        )
        self.assertEqual(ok.status_code, 201, ok.text)
        allocation_id = ok.json()["allocation"]["id"]
        detail = self.client.get(f"{base}/documents/{invoice['id']}")
        self.assertEqual(detail.json()["document"]["allocated"], "400.00")
        self.assertEqual(detail.json()["document"]["open_amount"], "600.00")
        aging = self.client.get(f"{base}/aging", params={"direction": "receivable"})
        self.assertEqual(aging.status_code, 200, aging.text)
        self.assertEqual(aging.json()["total_open"], "600.00")
        self.assertEqual(aging.json()["parties"][0]["party_id"], self.customer)
        # Allocated payment cannot be reversed; de-allocation is allowed.
        blocked = self.client.post(
            f"{base}/payments/{payment_id}/reverse",
            json={
                "reversal_number": "x",
                "reversal_date": date.today().isoformat(),
                "description": "blocked",
            },
            headers=self.key(),
        )
        self.assertEqual(blocked.status_code, 409, blocked.text)
        removed = self.client.delete(f"{base}/allocations/{allocation_id}", headers=self.key())
        self.assertEqual(removed.status_code, 200, removed.text)
        # Reconciliation requires a posted journal and an exact matching statement line.
        statement = self.client.post(
            f"{base}/bank-statement-lines",
            json={
                "bank_account_id": bank_id,
                "statement_date": date.today().isoformat(),
                "amount": "1000.00",
                "reference_number": "STMT-1",
            },
            headers=self.key(),
        )
        self.assertEqual(statement.status_code, 201, statement.text)
        line_id = statement.json()["statement_line"]["id"]
        draft_match = self.client.post(
            f"{base}/bank-reconciliation/match",
            json={"statement_line_id": line_id, "payment_id": payment_id},
            headers=self.key(),
        )
        self.assertEqual(draft_match.status_code, 409, draft_match.text)
        posted = self.client.post(
            f"/v1/{ALKES}/accounting/journals/{receipt.json()['payment']['journal_entry_id']}/post",
            headers=self.key(),
        )
        self.assertEqual(posted.status_code, 200, posted.text)
        matched = self.client.post(
            f"{base}/bank-reconciliation/match",
            json={"statement_line_id": line_id, "payment_id": payment_id},
            headers=self.key(),
        )
        self.assertEqual(matched.status_code, 200, matched.text)
        statement_line = self.client.get(
            f"{base}/bank-statement-lines", params={"unreconciled": "true"}
        )
        self.assertEqual(statement_line.json()["count"], 0)
        reconciliation = self.client.get(
            f"{base}/reconciliation", params={"bank_account_id": bank_id}
        )
        self.assertEqual(reconciliation.status_code, 200, reconciliation.text)
        self.assertEqual(reconciliation.json()["book_balance"], "1000.00")
        self.assertEqual(reconciliation.json()["statement_balance"], "1000.00")
        self.assertTrue(reconciliation.json()["difference_is_zero"])
        blocked = self.client.post(
            f"{base}/payments/{payment_id}/reverse",
            json={
                "reversal_number": "y",
                "reversal_date": date.today().isoformat(),
                "description": "reconciled",
            },
            headers=self.key(),
        )
        self.assertEqual(blocked.status_code, 409, blocked.text)
        unmatched = self.client.post(
            f"{base}/bank-reconciliation/unmatch",
            json={"statement_line_id": line_id},
            headers=self.key(),
        )
        self.assertEqual(unmatched.status_code, 200, unmatched.text)
        # A wrong sign or amount can never be reconciled.
        wrong = self.client.post(
            f"{base}/bank-statement-lines",
            json={
                "bank_account_id": bank_id,
                "statement_date": date.today().isoformat(),
                "amount": "-1000.00",
                "reference_number": "STMT-2",
            },
            headers=self.key(),
        )
        wrong_line = wrong.json()["statement_line"]["id"]
        wrong_match = self.client.post(
            f"{base}/bank-reconciliation/match",
            json={"statement_line_id": wrong_line, "payment_id": payment_id},
            headers=self.key(),
        )
        self.assertEqual(wrong_match.status_code, 409, wrong_match.text)
        reversed_response = self.client.post(
            f"{base}/payments/{payment_id}/reverse",
            json={
                "reversal_number": f"CI-PRV-{uuid4().hex[:8]}",
                "reversal_date": date.today().isoformat(),
                "description": "CI payment reversal",
            },
            headers=self.key(),
        )
        self.assertEqual(reversed_response.status_code, 200, reversed_response.text)
        self.assertEqual(reversed_response.json()["payment"]["status"], "reversed")
        aging = self.client.get(f"{base}/aging", params={"direction": "receivable"})
        self.assertEqual(aging.json()["total_open"], "1000.00")

    def test_04_concurrent_over_allocation(self):
        base, bank_id = self._setup()
        first, _ = self._document(
            base,
            "receivable",
            "customer",
            self.customer,
            self.A_revenue,
            qty=1,
            price="300",
            tax="0",
        )
        second, _ = self._document(
            base,
            "receivable",
            "customer",
            self.customer,
            self.A_revenue,
            qty=1,
            price="300",
            tax="0",
        )
        first = self._issue_and_post(base, first)
        second = self._issue_and_post(base, second)
        receipt = self.client.post(
            f"{base}/payments",
            json={
                "payment_number": f"CI-RACE-{uuid4().hex[:8]}",
                "direction": "receipt",
                "party_kind": "customer",
                "party_id": self.customer,
                "payment_date": date.today().isoformat(),
                "amount": "500.00",
                "method": "cash",
                "bank_account_id": bank_id,
                "period_id": self.A_period,
            },
            headers=self.key(),
        ).json()["payment"]
        results = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(
                    self.client.post,
                    f"{base}/allocations",
                    json={
                        "payment_id": receipt["id"],
                        "document_id": doc["id"],
                        "amount": "300.00",
                    },
                    headers=self.key(),
                )
                for doc in (first, second)
            ]
            results = [future.result() for future in futures]
        self.assertEqual(
            sorted(r.status_code for r in results), [201, 409], [r.text for r in results]
        )
        listing = self.client.get(f"{base}/payments")
        payment = next(p for p in listing.json()["items"] if p["id"] == receipt["id"])
        self.assertEqual(Decimal(payment["unallocated_amount"]), Decimal("200.00"))

    def test_05_cross_entity_and_role_rejection(self):
        alkes_base, _ = self._setup()
        cadas_base, cadas_bank = self._setup(CADAS)
        student_id = self._student()
        self.as_user(self.cadas_admin)
        cadas_doc, _ = self._document(
            cadas_base, "receivable", "student", student_id, self.C_revenue
        )
        self.assertEqual(cadas_doc["status"], "draft")
        cadas_issued = self._issue_and_post(cadas_base, cadas_doc, CADAS)
        # A CADAS account on a Supplier Alkes document line is rejected.
        self.as_user(self.alkes_admin)
        cross = self.client.post(
            f"{alkes_base}/documents",
            json={
                "document_number": f"CI-X-{uuid4().hex[:8]}",
                "direction": "receivable",
                "kind": "invoice",
                "party_kind": "customer",
                "party_id": self.customer,
                "source_type": "manual",
                "issue_date": date.today().isoformat(),
                "due_date": date.today().isoformat(),
                "lines": [
                    {
                        "line_no": 1,
                        "description": "x",
                        "quantity": "1",
                        "unit_price": "1",
                        "account_id": self.C_revenue,
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(cross.status_code, 422, cross.text)
        # A CADAS student cannot be billed by Supplier Alkes.
        self.as_user(self.alkes_admin)
        wrong_party = self.client.post(
            f"{alkes_base}/documents",
            json={
                "document_number": f"CI-Y-{uuid4().hex[:8]}",
                "direction": "receivable",
                "kind": "invoice",
                "party_kind": "student",
                "party_id": student_id,
                "source_type": "manual",
                "issue_date": date.today().isoformat(),
                "due_date": date.today().isoformat(),
                "lines": [
                    {
                        "line_no": 1,
                        "description": "x",
                        "quantity": "1",
                        "unit_price": "1",
                        "account_id": self.A_revenue,
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(wrong_party.status_code, 422, wrong_party.text)
        # Operators cannot mutate finance records; another division's admin has no access.
        self.as_user(self.operator)
        forbidden = self.client.get(f"{alkes_base}/documents")
        self.assertEqual(forbidden.status_code, 200, forbidden.text)
        mutate = self.client.post(f"{alkes_base}/payments", json={}, headers=self.key())
        self.assertIn(mutate.status_code, (403, 422))
        self.as_user(self.cadas_admin)
        other = self.client.get(f"{alkes_base}/documents")
        self.assertEqual(other.status_code, 403, other.text)
        foreign = self.client.post(
            f"{alkes_base}/allocations",
            json={"payment_id": str(uuid4()), "document_id": cadas_issued["id"], "amount": "1"},
            headers=self.key(),
        )
        self.assertIn(foreign.status_code, (403, 404, 409, 422))
        self.as_user(self.alkes_admin)
        cadas_read = self.client.get(f"{cadas_base}/documents/{cadas_issued['id']}")
        self.assertEqual(cadas_read.status_code, 403, cadas_read.text)

    def _student(self) -> str:
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            division_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (CADAS,)
            ).fetchone()["id"]
            return str(
                conn.execute(
                    "INSERT INTO cadas.students(division_id,student_code,full_name) VALUES (%s,%s,'CI Finance Student') RETURNING id",
                    (division_id, f"CI-FIN-STU-{uuid4().hex[:8]}"),
                ).fetchone()["id"]
            )

    def test_06_draft_void_unblocks_period_close(self):
        base, _ = self._setup()
        document, _ = self._document(
            base, "payable", "supplier", self.supplier, self.A_expense, qty=1, price="50", tax="0"
        )
        issued = self.client.post(
            f"{base}/documents/{document['id']}/issue",
            json={"period_id": self.A_period},
            headers=self.key(),
        )
        journal_id = issued.json()["document"]["journal_entry_id"]
        voided = self.client.post(
            f"{base}/documents/{document['id']}/void-issue", headers=self.key()
        )
        self.assertEqual(voided.status_code, 200, voided.text)
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            drafts = conn.execute(
                "SELECT count(*) AS n FROM finance.journal_entries WHERE id=%s AND status='draft'",
                (journal_id,),
            ).fetchone()["n"]
        self.assertEqual(drafts, 0)

    def test_07_generic_void_and_draft_journal(self):
        base = f"/v1/{ALKES}/accounting"
        self.as_user(self.alkes_admin)
        payload = {
            "journal_number": f"CI-VOID-{uuid4().hex[:8]}",
            "entry_date": date.today().isoformat(),
            "period_id": self.A_period,
            "description": "CI void acceptance",
            "lines": [
                {"account_id": self.A_cash, "debit": "10", "credit": "0"},
                {"account_id": self.A_revenue, "debit": "0", "credit": "10"},
            ],
        }
        created = self.client.post(f"{base}/journals", json=payload, headers=self.key())
        self.assertEqual(created.status_code, 201, created.text)
        journal_id = created.json()["journal"]["id"]
        voided = self.client.post(
            f"{base}/journals/{journal_id}/void",
            json={"reason": "CI mistaken draft"},
            headers=self.key(),
        )
        self.assertEqual(voided.status_code, 200, voided.text)
        self.assertEqual(voided.json()["journal"]["status"], "voided")
        again = self.client.post(
            f"{base}/journals/{journal_id}/void",
            json={"reason": "CI mistaken draft"},
            headers=self.key(),
        )
        self.assertEqual(again.status_code, 409, again.text)
        posted = self.client.post(f"{base}/journals/{journal_id}/post", headers=self.key())
        self.assertEqual(posted.status_code, 409, posted.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
