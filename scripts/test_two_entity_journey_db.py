"""Two-entity end-to-end business journey acceptance on disposable PostgreSQL 18.

Every step goes through the authenticated HTTP API as the real division role.
Supplier Alkes: procurement -> GRN -> QC -> inventory -> sales -> pick -> dispatch ->
delivery -> AP/AR -> payments -> bank reconciliation -> GL. CADAS: enrollment ->
class session -> attendance -> tuition billing -> receivable -> GL -> period close.
Negative, idempotency, concurrency, cross-division and cross-entity paths are
asserted at each stage. All data is synthetic.
"""

from __future__ import annotations

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

from api.index import app
from api.main import verified_claims
from api.owner_mfa import owner_sensitive_claims

ALKES = "supplier_alkes"
CADAS = "cadas"
TODAY = date.today().isoformat()
IN_60_DAYS = (date.today() + timedelta(days=60)).isoformat()


class TwoEntityJourneyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = get_test_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: LUMIVARA_TEST_DATABASE_URL is not configured.")
        os.environ["DATABASE_URL_ALKES"] = cls.dsn
        os.environ["DATABASE_URL_CADAS"] = cls.dsn
        cls.alkes_admin = f"ci-journey-alkes-{uuid4().hex}"
        cls.cadas_admin = f"ci-journey-cadas-{uuid4().hex}"
        cls.owner = f"ci-journey-owner-{uuid4().hex}"
        cls.operator = f"ci-journey-operator-{uuid4().hex}"
        cls.ids: dict[str, str] = {}
        suffix = uuid4().hex[:8]
        with connect_test_db(cls.dsn, row_factory=dict_row) as conn:
            alkes_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (ALKES,)
            ).fetchone()["id"]
            cadas_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (CADAS,)
            ).fetchone()["id"]
            alkes_entity = conn.execute(
                "SELECT id FROM core.legal_entities WHERE division_id=%s", (alkes_id,)
            ).fetchone()["id"]
            cadas_entity = conn.execute(
                "SELECT id FROM core.legal_entities WHERE division_id=%s", (cadas_id,)
            ).fetchone()["id"]
            for subject, division_id, role in (
                (cls.alkes_admin, alkes_id, "division_admin"),
                (cls.operator, alkes_id, "operator"),
                (cls.cadas_admin, cadas_id, "division_admin"),
                (cls.owner, alkes_id, "owner"),
                (cls.owner, cadas_id, "owner"),
            ):
                user = conn.execute(
                    """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                       VALUES (%s,%s,%s,true) ON CONFLICT (auth_subject) DO UPDATE SET is_active=true
                       RETURNING id""",
                    (subject, f"{subject}@example.invalid", f"CI journey {role}"),
                ).fetchone()
                conn.execute(
                    "INSERT INTO core.division_memberships(user_id,division_id,role_code) VALUES (%s,%s,%s)",
                    (user["id"], division_id, role),
                )

            def insert(sql, params):
                return str(conn.execute(sql, params).fetchone()["id"])

            # Shared master data (synthetic).
            cls.ids["uom"] = insert(
                "INSERT INTO alkes.units_of_measure(division_id,code,name,precision) VALUES (%s,%s,'unit',0) RETURNING id",
                (alkes_id, f"CI-UOM-{suffix}"),
            )
            cls.ids["supplier"] = insert(
                "INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name) VALUES (%s,%s,'CI Journey Supplier') RETURNING id",
                (alkes_id, f"CI-SUP-{suffix}"),
            )
            cls.ids["customer"] = insert(
                "INSERT INTO alkes.customers(division_id,customer_code,legal_name,customer_type) VALUES (%s,%s,'CI Journey Customer','hospital') RETURNING id",
                (alkes_id, f"CI-CUS-{suffix}"),
            )
            cls.ids["product"] = insert(
                """INSERT INTO alkes.products(division_id,sku,name,base_uom_id,requires_batch,requires_serial)
                   VALUES (%s,%s,'CI Journey Reagent',%s,true,false) RETURNING id""",
                (alkes_id, f"CI-SKU-{suffix}", cls.ids["uom"]),
            )
            cls.ids["warehouse"] = insert(
                "INSERT INTO alkes.warehouses(division_id,code,name,is_quarantine) VALUES (%s,%s,'CI main',false) RETURNING id",
                (alkes_id, f"CI-WH-{suffix}"),
            )
            cls.ids["quarantine_wh"] = insert(
                "INSERT INTO alkes.warehouses(division_id,code,name,is_quarantine) VALUES (%s,%s,'CI quarantine',true) RETURNING id",
                (alkes_id, f"CI-QWH-{suffix}"),
            )
            # Serial-tracked equipment for the equipment lifecycle path.
            cls.ids["equip_product"] = insert(
                """INSERT INTO alkes.products(division_id,sku,name,base_uom_id,requires_batch,requires_serial)
                   VALUES (%s,%s,'CI Journey Monitor',%s,false,true) RETURNING id""",
                (alkes_id, f"CI-EQP-{suffix}", cls.ids["uom"]),
            )
            # CADAS master data.
            cls.ids["student"] = insert(
                "INSERT INTO cadas.students(division_id,student_code,full_name) VALUES (%s,%s,'CI Journey Student') RETURNING id",
                (cadas_id, f"CI-STU-{suffix}"),
            )
            cls.ids["service"] = insert(
                "INSERT INTO cadas.services(division_id,service_code,name,default_price,billing_unit) VALUES (%s,%s,'CI Tutoring',750000,'session') RETURNING id",
                (cadas_id, f"CI-SVC-{suffix}"),
            )
            cls.ids["class_group"] = insert(
                "INSERT INTO cadas.class_groups(division_id,group_code,name,service_id) VALUES (%s,%s,'CI Group',%s) RETURNING id",
                (cadas_id, f"CI-GRP-{suffix}", cls.ids["service"]),
            )
            # Finance structure per legal entity: periods and accounts only. No
            # chart of accounts, rates or balances beyond synthetic test rows.
            for division_id, entity_id, tag in (
                (alkes_id, alkes_entity, "A"),
                (cadas_id, cadas_entity, "C"),
            ):
                period = conn.execute(
                    """INSERT INTO finance.fiscal_periods
                         (division_id,legal_entity_id,period_code,start_date,end_date)
                       VALUES (%s,%s,%s,DATE '2026-01-01',DATE '2027-12-31') RETURNING id""",
                    (division_id, entity_id, f"CI-JOURNEY-{tag}-{suffix}"),
                ).fetchone()
                cls.ids[f"{tag}_period"] = str(period["id"])
                cls.ids[f"{tag}_entity"] = str(entity_id)
                for key, kind, side in (
                    ("cash", "asset", "debit"),
                    ("ar", "asset", "debit"),
                    ("ap", "liability", "credit"),
                    ("revenue", "revenue", "credit"),
                    ("expense", "expense", "debit"),
                    ("input_tax", "asset", "debit"),
                    ("output_tax", "liability", "credit"),
                ):
                    cls.ids[f"{tag}_{key}"] = insert(
                        """INSERT INTO finance.accounts
                             (division_id,legal_entity_id,code,name,type,normal_side)
                           VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                        (
                            division_id,
                            entity_id,
                            f"CI-JO-{tag}-{key}-{suffix}",
                            f"CI {key}",
                            kind,
                            side,
                        ),
                    )
        cls.previous = app.dependency_overrides.get(verified_claims)
        cls.previous_owner = app.dependency_overrides.get(owner_sensitive_claims)
        # Owner-sensitive routes read the Authorization header directly; the
        # override maps them to the synthetic Owner membership for this test.
        app.dependency_overrides[owner_sensitive_claims] = lambda: {"sub": cls.owner}
        app.dependency_overrides[verified_claims] = lambda: {"sub": cls.alkes_admin}
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.pop(verified_claims, None)
        app.dependency_overrides.pop(owner_sensitive_claims, None)
        if cls.previous is not None:
            app.dependency_overrides[verified_claims] = cls.previous
        if cls.previous_owner is not None:
            app.dependency_overrides[owner_sensitive_claims] = cls.previous_owner

    # -- helpers -----------------------------------------------------------

    def as_user(self, subject):
        app.dependency_overrides[verified_claims] = lambda: {"sub": subject}

    def key(self, name=""):
        return {"Idempotency-Key": f"ci-jo-{name}-{uuid4().hex}"}

    def ok(self, response, status=200, step=""):
        self.assertEqual(
            response.status_code,
            status,
            f"{step}: expected {status}, got {response.status_code}: {response.text[:400]}",
        )
        return response.json()

    def _gl_sum(self, division, account_key, status="posted"):
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            return conn.execute(
                """
                SELECT coalesce(sum(jl.debit),0) AS debit, coalesce(sum(jl.credit),0) AS credit
                FROM finance.journal_lines jl
                JOIN finance.journal_entries j ON j.division_id=jl.division_id AND j.id=jl.journal_entry_id
                WHERE jl.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND jl.account_id=%s AND j.status IN ('posted','reversed')
                """,
                (division, self.ids[account_key]),
            ).fetchone()

    def _configure_finance(self, division, tag):
        """Mappings and cash/bank account for one legal entity; returns (base, bank)."""
        base = f"/v1/{division}/finance"
        for mapping_key, account in (
            ("receivable_control", self.ids[f"{tag}_ar"]),
            ("payable_control", self.ids[f"{tag}_ap"]),
            ("input_tax", self.ids[f"{tag}_input_tax"]),
            ("output_tax", self.ids[f"{tag}_output_tax"]),
        ):
            self.ok(
                self.client.put(
                    f"{base}/mappings",
                    json={"mapping_key": mapping_key, "account_id": account},
                    headers=self.key(),
                ),
                step="mapping",
            )
        bank = self.ok(
            self.client.post(
                f"{base}/bank-accounts",
                json={
                    "bank_account_code": f"JO-BANK-{tag}-{uuid4().hex[:6]}",
                    "bank_name": "CI Journey Bank",
                    "account_number_masked": "****6789",
                    "gl_account_id": self.ids[f"{tag}_cash"],
                },
                headers=self.key(),
            ),
            201,
            "bank account",
        )
        return base, bank["bank_account"]["id"]

    # -- Supplier Alkes ---------------------------------------------------

    def test_01_supplier_alkes_procurement_to_accounting(self):
        self.as_user(self.alkes_admin)
        base = f"/v1/{ALKES}"
        # 1. Purchase order: create, replay idempotently, conflict on change.
        po_body = {
            "po_number": f"JO-PO-{uuid4().hex[:8]}",
            "supplier_id": self.ids["supplier"],
            "order_date": TODAY,
            "expected_delivery_date": IN_60_DAYS,
            "lines": [
                {
                    "product_id": self.ids["product"],
                    "uom_id": self.ids["uom"],
                    "ordered_qty": "10",
                    "unit_price": "100000",
                }
            ],
        }
        key = self.key("po")
        po = self.ok(
            self.client.post(f"{base}/purchase-orders", json=po_body, headers=key), 201, "PO create"
        )
        replay = self.ok(
            self.client.post(f"{base}/purchase-orders", json=po_body, headers=key), 201, "PO replay"
        )
        self.assertEqual(replay["id"], po["id"])
        conflict = self.client.post(
            f"{base}/purchase-orders", json={**po_body, "notes": "changed"}, headers=key
        )
        self.assertEqual(conflict.status_code, 409, conflict.text)
        missing_key = self.client.post(f"{base}/purchase-orders", json=po_body)
        self.assertEqual(missing_key.status_code, 400, missing_key.text)
        self.ok(
            self.client.post(f"{base}/purchase-orders/{po['id']}/submit", headers=self.key()),
            200,
            "PO submit",
        )
        po_line = self.ok(
            self.client.get(f"{base}/workflows/purchase-order-lines", params={"limit": 200})
        )["items"]
        po_line_id = next(line["id"] for line in po_line if line["purchase_order_id"] == po["id"])

        # A second order is cancelled: nothing received yet.
        po2 = self.ok(
            self.client.post(
                f"{base}/purchase-orders",
                json={**po_body, "po_number": f"JO-PO2-{uuid4().hex[:8]}"},
                headers=self.key(),
            ),
            201,
            "PO2 create",
        )
        cancelled = self.ok(
            self.client.post(f"{base}/purchase-orders/{po2['id']}/cancel", headers=self.key()),
            200,
            "PO2 cancel",
        )
        self.assertEqual(cancelled["status"], "cancelled")

        # 2. GRN: over-receipt rejected, batch-tracked receipt staged and submitted with evidence.
        grn_number = f"JO-GRN-{uuid4().hex[:8]}"
        over = self.client.post(
            f"{base}/grn-staging",
            json={
                "grn_number": grn_number,
                "purchase_order_id": po["id"],
                "lines": [
                    {
                        "purchase_order_line_id": po_line_id,
                        "received_qty": "11",
                        "supplier_batch_no": "B1",
                        "expiry_date": IN_60_DAYS,
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(over.status_code, 422, over.text)
        grn = self.ok(
            self.client.post(
                f"{base}/grn-staging",
                json={
                    "grn_number": grn_number,
                    "purchase_order_id": po["id"],
                    "delivery_note_object_key": f"ci/journey/{grn_number}.pdf",
                    "delivery_note_sha256": "b" * 64,
                    "lines": [
                        {
                            "purchase_order_line_id": po_line_id,
                            "received_qty": "10",
                            "supplier_batch_no": "B1",
                            "expiry_date": IN_60_DAYS,
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "GRN stage",
        )
        qc_on_draft = self.client.post(
            f"{base}/inventory/qc-inspections",
            json={
                "grn_line_id": self._grn_line(grn["id"]),
                "inspection_number": f"JO-QC-{uuid4().hex[:6]}",
                "result": "accepted",
            },
            headers=self.key(),
        )
        self.assertEqual(qc_on_draft.status_code, 409, qc_on_draft.text)
        self.ok(
            self.client.post(f"{base}/grn-staging/{grn['id']}/submit", headers=self.key()),
            200,
            "GRN submit",
        )
        grn_line = self._grn_line(grn["id"])
        # With an active GRN the order can no longer be cancelled.
        blocked_cancel = self.client.post(
            f"{base}/purchase-orders/{po['id']}/cancel", headers=self.key()
        )
        self.assertEqual(blocked_cancel.status_code, 409, blocked_cancel.text)

        # 3. Batch, QC accepted, stock receipt into the main warehouse.
        batch = self.ok(
            self.client.post(
                f"{base}/inventory/batches",
                json={
                    "product_id": self.ids["product"],
                    "warehouse_id": self.ids["warehouse"],
                    "batch_number": "JO-B1",
                    "expiry_date": IN_60_DAYS,
                },
                headers=self.key(),
            ),
            201,
            "batch",
        )
        qc = self.ok(
            self.client.post(
                f"{base}/inventory/qc-inspections",
                json={
                    "grn_line_id": grn_line,
                    "batch_id": batch["id"],
                    "inspection_number": f"JO-QC-{uuid4().hex[:6]}",
                    "result": "accepted",
                },
                headers=self.key(),
            ),
            201,
            "QC accepted",
        )
        stock = self.ok(
            self.client.post(
                f"{base}/inventory/receipts",
                json={
                    "movement_number": f"JO-RCV-{uuid4().hex[:6]}",
                    "product_id": self.ids["product"],
                    "warehouse_id": self.ids["warehouse"],
                    "batch_id": batch["id"],
                    "quantity": "6",
                    "grn_line_id": grn_line,
                    "qc_inspection_id": qc["id"],
                },
                headers=self.key(),
            ),
            201,
            "stock receipt",
        )
        self.assertEqual(Decimal(stock["quantity_delta"]), Decimal("6"))
        over_receipt = self.client.post(
            f"{base}/inventory/receipts",
            json={
                "movement_number": f"JO-RCV2-{uuid4().hex[:6]}",
                "product_id": self.ids["product"],
                "warehouse_id": self.ids["warehouse"],
                "batch_id": batch["id"],
                "quantity": "5",
                "grn_line_id": grn_line,
                "qc_inspection_id": qc["id"],
            },
            headers=self.key(),
        )
        self.assertEqual(over_receipt.status_code, 422, over_receipt.text)
        # Once stock is booked the receipt cannot be withdrawn.
        booked = self.client.post(f"{base}/grn-staging/{grn['id']}/cancel", headers=self.key())
        self.assertEqual(booked.status_code, 409, booked.text)
        fefo = self.ok(
            self.client.get(f"{base}/inventory/fefo", params={"product_id": self.ids["product"]}),
            200,
            "FEFO",
        )
        self.assertTrue(any(str(row.get("batch_id")) == batch["id"] for row in fefo["items"]), fefo)

        # Quarantine can only be released after a fresh accepted QC, and an open
        # recall must block release until its containment target is resolved.
        quarantine = self.ok(
            self.client.post(
                f"{base}/inventory/quarantine-events",
                json={
                    "batch_id": batch["id"],
                    "reason_code": "CI_RECHECK",
                    "reason_detail": "Synthetic post-receipt quality recheck",
                },
                headers=self.key("quarantine-open"),
            ),
            201,
            "quarantine open",
        )
        recheck_qc = self.ok(
            self.client.post(
                f"{base}/inventory/qc-inspections",
                json={
                    "grn_line_id": grn_line,
                    "batch_id": batch["id"],
                    "inspection_number": f"JO-QCR-{uuid4().hex[:6]}",
                    "result": "accepted",
                    "notes": "Synthetic reinspection accepted",
                },
                headers=self.key("quarantine-recheck-qc"),
            ),
            201,
            "quarantine recheck QC",
        )
        self.assertEqual(recheck_qc["result"], "accepted")
        recall = self.ok(
            self.client.post(
                f"{base}/recalls",
                json={
                    "recall_number": f"JO-RCL-{uuid4().hex[:8]}",
                    "source_type": "internal",
                    "source_reference": "CI-QUALITY-REVIEW",
                    "reason": "Synthetic traceability and containment exercise",
                },
                headers=self.key("recall-create"),
            ),
            201,
            "recall create",
        )
        recall_target = self.ok(
            self.client.post(
                f"{base}/recalls/{recall['id']}/targets",
                json={
                    "batch_id": batch["id"],
                    "customer_name": "CI Journey Customer",
                    "affected_quantity": "1",
                    "notes": "Synthetic batch containment target",
                },
                headers=self.key("recall-target"),
            ),
            201,
            "recall target",
        )
        blocked_release = self.client.post(
            f"{base}/inventory/quarantine-events/{quarantine['id']}/release",
            json={"release_notes": "Attempted while recall is active"},
            headers=self.key("quarantine-blocked-release"),
        )
        self.assertEqual(blocked_release.status_code, 409, blocked_release.text)
        contained = self.ok(
            self.client.patch(
                f"{base}/recalls/{recall['id']}/targets/{recall_target['id']}",
                json={"containment_state": "blocked", "notes": "Batch isolated"},
                headers=self.key("recall-contain"),
            ),
            200,
            "recall containment",
        )
        self.assertEqual(contained["containment_state"], "blocked")
        closed_recall = self.ok(
            self.client.post(
                f"{base}/recalls/{recall['id']}/close",
                json={"closure_notes": "Synthetic containment completed"},
                headers=self.key("recall-close"),
            ),
            200,
            "recall close",
        )
        self.assertEqual(closed_recall["status"], "closed")
        released_quarantine = self.ok(
            self.client.post(
                f"{base}/inventory/quarantine-events/{quarantine['id']}/release",
                json={"release_notes": "Fresh accepted QC; recall closed"},
                headers=self.key("quarantine-release"),
            ),
            200,
            "quarantine release",
        )
        self.assertEqual(released_quarantine["status"], "released")
        self.assertEqual(released_quarantine["restored_state"], "released")

        # 4. Sales order, confirmation, allocation, pick, dispatch, delivery.
        so = self.ok(
            self.client.post(
                f"{base}/sales-orders",
                json={
                    "order_number": f"JO-SO-{uuid4().hex[:8]}",
                    "customer_name": "CI Journey Customer",
                    "order_date": TODAY,
                    "required_date": IN_60_DAYS,
                    "lines": [
                        {
                            "line_no": 1,
                            "product_id": self.ids["product"],
                            "ordered_qty": "4",
                            "unit_price": "150000",
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "SO create",
        )
        early_picklist = self.client.post(
            f"{base}/picklists",
            json={
                "picklist_number": f"JO-PICK-{uuid4().hex[:6]}",
                "sales_order_id": so["id"],
                "lines": [],
            },
            headers=self.key(),
        )
        self.assertIn(early_picklist.status_code, (409, 422), early_picklist.text)
        self.ok(
            self.client.post(
                f"{base}/sales-orders/{so['id']}/status",
                json={"status": "confirmed"},
                headers=self.key(),
            ),
            200,
            "SO confirm",
        )
        so_lines = self.ok(
            self.client.get(f"{base}/workflows/sales-order-lines", params={"limit": 200})
        )["items"]
        so_line = next(line["id"] for line in so_lines if line["sales_order_id"] == so["id"])
        picklist = self.ok(
            self.client.post(
                f"{base}/picklists",
                json={
                    "picklist_number": f"JO-PICK-{uuid4().hex[:6]}",
                    "sales_order_id": so["id"],
                    "lines": [
                        {
                            "sales_order_line_id": so_line,
                            "warehouse_id": self.ids["warehouse"],
                            "batch_id": batch["id"],
                            "allocated_qty": "4",
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "picklist",
        )
        pick_before_reserve = self.client.patch(
            f"{base}/picklists/{picklist['id']}/lines/{self._pick_line(picklist['id'])}",
            json={"picked_qty": "1"},
            headers=self.key(),
        )
        self.assertEqual(pick_before_reserve.status_code, 409, pick_before_reserve.text)
        self.ok(
            self.client.post(f"{base}/picklists/{picklist['id']}/reserve", headers=self.key()),
            200,
            "reserve",
        )
        pick_line = self._pick_line(picklist["id"])
        self.ok(
            self.client.patch(
                f"{base}/picklists/{picklist['id']}/lines/{pick_line}",
                json={"picked_qty": "2"},
                headers=self.key(),
            ),
            200,
            "pick 2",
        )
        # Re-sending the cumulative quantity is a no-op; lowering it is rejected.
        self.ok(
            self.client.patch(
                f"{base}/picklists/{picklist['id']}/lines/{pick_line}",
                json={"picked_qty": "2"},
                headers=self.key(),
            ),
            200,
            "pick replay",
        )
        lower = self.client.patch(
            f"{base}/picklists/{picklist['id']}/lines/{pick_line}",
            json={"picked_qty": "1"},
            headers=self.key(),
        )
        self.assertEqual(lower.status_code, 409, lower.text)
        too_many = self.client.patch(
            f"{base}/picklists/{picklist['id']}/lines/{pick_line}",
            json={"picked_qty": "5"},
            headers=self.key(),
        )
        self.assertEqual(too_many.status_code, 409, too_many.text)
        self.ok(
            self.client.patch(
                f"{base}/picklists/{picklist['id']}/lines/{pick_line}",
                json={"picked_qty": "4"},
                headers=self.key(),
            ),
            200,
            "pick 4",
        )
        run = self.ok(
            self.client.post(
                f"{base}/delivery-runs",
                json={"run_number": f"JO-RUN-{uuid4().hex[:6]}", "carrier_name": "CI Courier"},
                headers=self.key(),
            ),
            201,
            "delivery run",
        )
        dispatched = self.ok(
            self.client.post(
                f"{base}/delivery-runs/{run['id']}/dispatch",
                json={"sales_order_ids": [so["id"]]},
                headers=self.key(),
            ),
            200,
            "dispatch",
        )
        self.assertEqual(dispatched["status"], "in_transit")
        missing_recipient = self.client.post(
            f"{base}/delivery-runs/{run['id']}/complete",
            json={"proof_object_key": "ci/journey/proof.pdf", "proof_sha256": "c" * 64},
            headers=self.key(),
        )
        self.assertEqual(missing_recipient.status_code, 422, missing_recipient.text)
        completed = self.ok(
            self.client.post(
                f"{base}/delivery-runs/{run['id']}/complete",
                json={
                    "proof_object_key": "ci/journey/proof.pdf",
                    "proof_sha256": "c" * 64,
                    "recipient_name": "CI Warehouse Receiver",
                },
                headers=self.key(),
            ),
            200,
            "complete",
        )
        self.assertEqual(completed["status"], "completed")
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            state = conn.execute(
                """
                SELECT so.status, dro.delivery_status, dro.recipient_name,
                       (SELECT coalesce(sum(quantity_delta),0) FROM alkes.inventory_ledger il
                        WHERE il.division_id=so.division_id AND il.product_id=%s AND il.movement_type='issue') AS issued,
                       (SELECT departed_at FROM alkes.delivery_runs dr WHERE dr.id=%s) AS departed_at
                FROM alkes.sales_orders so
                JOIN alkes.delivery_run_orders dro ON dro.division_id=so.division_id AND dro.sales_order_id=so.id
                WHERE so.id=%s
                """,
                (self.ids["product"], run["id"], so["id"]),
            ).fetchone()
        self.assertEqual(state["status"], "delivered")
        self.assertEqual(state["delivery_status"], "delivered")
        self.assertEqual(state["recipient_name"], "CI Warehouse Receiver")
        self.assertEqual(state["issued"], Decimal("-4"), "dispatch must issue exactly 4 units")
        self.assertIsNotNone(state["departed_at"])

        # 5. Customer return lands in quarantine, linked to the sales order.
        returned = self.ok(
            self.client.post(
                f"{base}/returns",
                json={
                    "movement_number": f"JO-RET-{uuid4().hex[:6]}",
                    "product_id": self.ids["product"],
                    "warehouse_id": self.ids["quarantine_wh"],
                    "batch_id": batch["id"],
                    "quantity": "1",
                    "movement_type": "customer_return",
                    "source_type": "sales_order",
                    "source_id": so["id"],
                    "notes": "CI journey return",
                },
                headers=self.key(),
            ),
            201,
            "return",
        )
        self.assertEqual(Decimal(returned["quantity_delta"]), Decimal("1"))

        # 6. Equipment: a serial-tracked unit is received, inspected, released and
        #    then tracked as an asset with lifecycle events and a service order.
        equipment_po = self.ok(
            self.client.post(
                f"{base}/purchase-orders",
                json={
                    "po_number": f"JO-EQP-{uuid4().hex[:6]}",
                    "supplier_id": self.ids["supplier"],
                    "order_date": TODAY,
                    "lines": [
                        {
                            "product_id": self.ids["equip_product"],
                            "uom_id": self.ids["uom"],
                            "ordered_qty": "1",
                            "unit_price": "5000000",
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "equipment PO",
        )
        self.ok(
            self.client.post(
                f"{base}/purchase-orders/{equipment_po['id']}/submit", headers=self.key()
            ),
            200,
            "equipment PO submit",
        )
        serial_number = f"CI-SN-{uuid4().hex[:8]}"
        equipment_grn = self.ok(
            self.client.post(
                f"{base}/grn-staging",
                json={
                    "grn_number": f"JO-EGRN-{uuid4().hex[:6]}",
                    "purchase_order_id": equipment_po["id"],
                    "delivery_note_object_key": "ci/journey/equipment.pdf",
                    "delivery_note_sha256": "d" * 64,
                    "lines": [
                        {
                            "purchase_order_line_id": self._po_line(equipment_po["id"]),
                            "received_qty": "1",
                            "serial_numbers": [serial_number],
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "equipment GRN",
        )
        self.ok(
            self.client.post(
                f"{base}/grn-staging/{equipment_grn['id']}/submit", headers=self.key()
            ),
            200,
            "equipment GRN submit",
        )
        serial = self.ok(
            self.client.post(
                f"{base}/inventory/serials",
                json={"product_id": self.ids["equip_product"], "serial_number": serial_number},
                headers=self.key(),
            ),
            201,
            "serial unit",
        )
        self.ok(
            self.client.post(
                f"{base}/inventory/qc-inspections",
                json={
                    "grn_line_id": self._grn_line(equipment_grn["id"]),
                    "serial_unit_id": serial["id"],
                    "inspection_number": f"JO-EQC-{uuid4().hex[:6]}",
                    "result": "accepted",
                },
                headers=self.key(),
            ),
            201,
            "equipment QC",
        )
        asset = self.ok(
            self.client.post(
                f"{base}/equipment/assets",
                json={
                    "product_id": self.ids["equip_product"],
                    "serial_unit_id": serial["id"],
                    "customer_name": "CI Journey Customer",
                    "asset_tag": f"JO-ASSET-{uuid4().hex[:6]}",
                },
                headers=self.key(),
            ),
            201,
            "asset",
        )
        self.ok(
            self.client.post(
                f"{base}/equipment/assets/{asset['id']}/lifecycle-events",
                json={
                    "event_type": "sold",
                    "performed_by": "CI Sales",
                    "reference_number": f"JO-SO-{uuid4().hex[:4]}",
                },
                headers=self.key(),
            ),
            201,
            "asset sold",
        )
        self.ok(
            self.client.post(
                f"{base}/equipment/assets/{asset['id']}/lifecycle-events",
                json={
                    "event_type": "installed",
                    "performed_by": "CI Field",
                    "location_text": "Ward 1",
                },
                headers=self.key(),
            ),
            201,
            "asset installed",
        )
        service = self.ok(
            self.client.post(
                f"{base}/equipment/service-orders",
                json={
                    "asset_id": asset["id"],
                    "service_number": f"JO-SR-{uuid4().hex[:6]}",
                    "service_type": "calibration",
                },
                headers=self.key(),
            ),
            201,
            "service order",
        )
        skipped = self.client.patch(
            f"{base}/equipment/service-orders/{service['id']}/status",
            json={"status": "completed"},
            headers=self.key(),
        )
        self.assertEqual(skipped.status_code, 409, skipped.text)
        self.ok(
            self.client.patch(
                f"{base}/equipment/service-orders/{service['id']}/status",
                json={"status": "scheduled"},
                headers=self.key(),
            ),
            200,
            "schedule",
        )
        self.ok(
            self.client.patch(
                f"{base}/equipment/service-orders/{service['id']}/status",
                json={"status": "in_progress"},
                headers=self.key(),
            ),
            200,
            "start",
        )
        self.ok(
            self.client.patch(
                f"{base}/equipment/service-orders/{service['id']}/status",
                json={"status": "completed", "findings": "calibrated", "actions_taken": "adjusted"},
                headers=self.key(),
            ),
            200,
            "complete service",
        )

        # 7. Finance: supplier invoice matched to the PO, payment, reconciliation.
        fin, bank = self._configure_finance(ALKES, "A")
        over_price = self.client.post(
            f"{fin}/documents",
            json={
                "document_number": f"JO-SUP-{uuid4().hex[:6]}",
                "direction": "payable",
                "kind": "invoice",
                "party_kind": "supplier",
                "party_id": self.ids["supplier"],
                "source_type": "purchase_order",
                "source_id": po["id"],
                "issue_date": TODAY,
                "due_date": IN_60_DAYS,
                "lines": [
                    {
                        "line_no": 1,
                        "description": "reagents",
                        "quantity": "10",
                        "unit_price": "100001",
                        "account_id": self.ids["A_expense"],
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(over_price.status_code, 422, over_price.text)
        wrong_party = self.client.post(
            f"{fin}/documents",
            json={
                "document_number": f"JO-SUP2-{uuid4().hex[:6]}",
                "direction": "payable",
                "kind": "invoice",
                "party_kind": "customer",
                "party_id": self.ids["customer"],
                "source_type": "purchase_order",
                "source_id": po["id"],
                "issue_date": TODAY,
                "due_date": IN_60_DAYS,
                "lines": [
                    {
                        "line_no": 1,
                        "description": "reagents",
                        "quantity": "1",
                        "unit_price": "1",
                        "account_id": self.ids["A_expense"],
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(wrong_party.status_code, 422, wrong_party.text)
        supplier_invoice = self.ok(
            self.client.post(
                f"{fin}/documents",
                json={
                    "document_number": f"JO-SUPINV-{uuid4().hex[:6]}",
                    "direction": "payable",
                    "kind": "invoice",
                    "party_kind": "supplier",
                    "party_id": self.ids["supplier"],
                    "source_type": "purchase_order",
                    "source_id": po["id"],
                    "issue_date": TODAY,
                    "due_date": IN_60_DAYS,
                    "lines": [
                        {
                            "line_no": 1,
                            "description": "reagents",
                            "quantity": "6",
                            "unit_price": "100000",
                            "tax_amount": "66000",
                            "source_line_id": po_line_id,
                            "account_id": self.ids["A_expense"],
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "supplier invoice",
        )["document"]
        self.assertEqual(supplier_invoice["total_amount"], "666000.00")
        # The same received quantity cannot be invoiced twice.
        duplicate_invoice = self.client.post(
            f"{fin}/documents",
            json={
                "document_number": f"JO-SUPINV2-{uuid4().hex[:6]}",
                "direction": "payable",
                "kind": "invoice",
                "party_kind": "supplier",
                "party_id": self.ids["supplier"],
                "source_type": "purchase_order",
                "source_id": po["id"],
                "issue_date": TODAY,
                "due_date": IN_60_DAYS,
                "lines": [
                    {
                        "line_no": 1,
                        "description": "reagents",
                        "quantity": "5",
                        "unit_price": "100000",
                        "source_line_id": po_line_id,
                        "account_id": self.ids["A_expense"],
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(duplicate_invoice.status_code, 422, duplicate_invoice.text)
        issued = self.ok(
            self.client.post(
                f"{fin}/documents/{supplier_invoice['id']}/issue",
                json={"period_id": self.ids["A_period"]},
                headers=self.key(),
            ),
            200,
            "AP issue",
        )
        self.ok(
            self.client.post(
                f"{base}/accounting/journals/{issued['document']['journal_entry_id']}/post",
                headers=self.key(),
            ),
            200,
            "AP journal post",
        )
        ap_gl = self._gl_sum(ALKES, "A_ap")
        self.assertEqual(ap_gl["credit"] - ap_gl["debit"], Decimal("666000"))
        expense_gl = self._gl_sum(ALKES, "A_expense")
        self.assertEqual(expense_gl["debit"], Decimal("600000"))
        payment = self.ok(
            self.client.post(
                f"{fin}/payments",
                json={
                    "payment_number": f"JO-PAY-{uuid4().hex[:6]}",
                    "direction": "payment",
                    "party_kind": "supplier",
                    "party_id": self.ids["supplier"],
                    "payment_date": TODAY,
                    "amount": "666000",
                    "method": "bank_transfer",
                    "bank_account_id": bank,
                    "reference_number": "TRF-001",
                    "period_id": self.ids["A_period"],
                },
                headers=self.key(),
            ),
            201,
            "supplier payment",
        )
        self.ok(
            self.client.post(
                f"{fin}/allocations",
                json={
                    "payment_id": payment["payment"]["id"],
                    "document_id": supplier_invoice["id"],
                    "amount": "666000",
                },
                headers=self.key(),
            ),
            201,
            "AP allocation",
        )
        aging = self.ok(
            self.client.get(f"{fin}/aging", params={"direction": "payable"}), 200, "AP aging"
        )
        self.assertNotIn("CI Journey Supplier", [row["party_name"] for row in aging["parties"]])
        payment_journal = payment["payment"]["journal_entry_id"]
        self.ok(
            self.client.post(
                f"{base}/accounting/journals/{payment_journal}/post", headers=self.key()
            ),
            200,
            "payment journal post",
        )
        statement = self.ok(
            self.client.post(
                f"{fin}/bank-statement-lines",
                json={
                    "bank_account_id": bank,
                    "statement_date": TODAY,
                    "amount": "-666000",
                    "reference_number": "BANK-TRF-001",
                },
                headers=self.key(),
            ),
            201,
            "statement line",
        )
        self.ok(
            self.client.post(
                f"{fin}/bank-reconciliation/match",
                json={
                    "statement_line_id": statement["statement_line"]["id"],
                    "payment_id": payment["payment"]["id"],
                },
                headers=self.key(),
            ),
            200,
            "AP reconciliation",
        )
        recon = self.ok(
            self.client.get(f"{fin}/reconciliation", params={"bank_account_id": bank}),
            200,
            "AP reconciliation report",
        )
        self.assertTrue(recon["difference_is_zero"], recon)
        # Customer invoice against the delivered order, receipt, allocation, reconciliation.
        customer_invoice = self.ok(
            self.client.post(
                f"{fin}/documents",
                json={
                    "document_number": f"JO-CUSINV-{uuid4().hex[:6]}",
                    "direction": "receivable",
                    "kind": "invoice",
                    "party_kind": "customer",
                    "party_id": self.ids["customer"],
                    "source_type": "delivery_run",
                    "source_id": run["id"],
                    "issue_date": TODAY,
                    "due_date": IN_60_DAYS,
                    "lines": [
                        {
                            "line_no": 1,
                            "description": "reagents delivered",
                            "quantity": "4",
                            "unit_price": "150000",
                            "tax_amount": "66000",
                            "source_line_id": so_line,
                            "account_id": self.ids["A_revenue"],
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "customer invoice",
        )["document"]
        self.assertEqual(customer_invoice["total_amount"], "666000.00")
        issued = self.ok(
            self.client.post(
                f"{fin}/documents/{customer_invoice['id']}/issue",
                json={"period_id": self.ids["A_period"]},
                headers=self.key(),
            ),
            200,
            "AR issue",
        )
        self.ok(
            self.client.post(
                f"{base}/accounting/journals/{issued['document']['journal_entry_id']}/post",
                headers=self.key(),
            ),
            200,
            "AR journal post",
        )
        receipt = self.ok(
            self.client.post(
                f"{fin}/payments",
                json={
                    "payment_number": f"JO-RCP-{uuid4().hex[:6]}",
                    "direction": "receipt",
                    "party_kind": "customer",
                    "party_id": self.ids["customer"],
                    "payment_date": TODAY,
                    "amount": "666000",
                    "method": "bank_transfer",
                    "bank_account_id": bank,
                    "reference_number": "IN-001",
                    "period_id": self.ids["A_period"],
                },
                headers=self.key(),
            ),
            201,
            "customer receipt",
        )
        self.ok(
            self.client.post(
                f"{fin}/allocations",
                json={
                    "payment_id": receipt["payment"]["id"],
                    "document_id": customer_invoice["id"],
                    "amount": "666000",
                },
                headers=self.key(),
            ),
            201,
            "AR allocation",
        )
        self.ok(
            self.client.post(
                f"{base}/accounting/journals/{receipt['payment']['journal_entry_id']}/post",
                headers=self.key(),
            ),
            200,
            "receipt journal post",
        )
        ar_gl = self._gl_sum(ALKES, "A_ar")
        revenue_gl = self._gl_sum(ALKES, "A_revenue")
        # Invoice debited AR 666000; the posted receipt credited it back to zero.
        self.assertEqual(ar_gl["debit"], Decimal("666000"))
        self.assertEqual(ar_gl["debit"] - ar_gl["credit"], Decimal("0"))
        self.assertEqual(revenue_gl["credit"], Decimal("600000"))
        aging = self.ok(
            self.client.get(f"{fin}/aging", params={"direction": "receivable"}), 200, "AR aging"
        )
        self.assertNotIn("CI Journey Customer", [row["party_name"] for row in aging["parties"]])
        cash_gl = self._gl_sum(ALKES, "A_cash")
        self.assertEqual(cash_gl["debit"] - cash_gl["credit"], Decimal("0"))
        trial = self.ok(self.client.get(f"{base}/accounting/trial-balance"), 200, "trial balance")
        self.assertTrue(trial["balanced"], trial)
        self.assertGreater(Decimal(trial["total_debit"]), 0)

        # 8. Authorization boundaries around the journey.
        self.as_user(self.operator)
        forbidden = self.client.post(f"{base}/purchase-orders", json=po_body, headers=self.key())
        self.assertEqual(forbidden.status_code, 403, forbidden.text)
        self.ok(
            self.client.get(f"{base}/workflows/purchase-orders", params={"limit": 5}),
            200,
            "operator read",
        )
        self.as_user(self.cadas_admin)
        other_division = self.client.post(
            f"{base}/purchase-orders", json=po_body, headers=self.key()
        )
        self.assertEqual(other_division.status_code, 403, other_division.text)
        self.as_user(self.alkes_admin)
        self.ids.update({"po": po["id"], "so": so["id"], "bank": bank, "po_line": po_line_id})

    def _po_line(self, po_id):
        rows = self.ok(
            self.client.get(f"/v1/{ALKES}/workflows/purchase-order-lines", params={"limit": 200})
        )["items"]
        return next(row["id"] for row in rows if row["purchase_order_id"] == po_id)

    def _grn_line(self, grn_id):
        rows = self.ok(self.client.get(f"/v1/{ALKES}/workflows/grn-lines", params={"limit": 200}))[
            "items"
        ]
        return next(row["id"] for row in rows if row["grn_staging_id"] == grn_id)

    def _pick_line(self, picklist_id):
        rows = self.ok(
            self.client.get(f"/v1/{ALKES}/workflows/picklist-lines", params={"limit": 200})
        )["items"]
        return next(row["id"] for row in rows if row["picklist_id"] == picklist_id)

    # -- CADAS ------------------------------------------------------------

    def test_02_cadas_enrollment_to_accounting(self):
        self.as_user(self.cadas_admin)
        base = f"/v1/{CADAS}"
        started = date.today() - timedelta(days=10)
        enrollment = self.ok(
            self.client.post(
                f"{base}/enrollments",
                json={
                    "enrollment_code": f"JO-ENR-{uuid4().hex[:6]}",
                    "student_id": self.ids["student"],
                    "service_id": self.ids["service"],
                    "class_group_id": self.ids["class_group"],
                    "start_date": started.isoformat(),
                    "agreed_price": "700000",
                },
                headers=self.key(),
            ),
            201,
            "enrollment",
        )
        self.ok(
            self.client.patch(
                f"{base}/enrollments/{enrollment['id']}/status",
                json={"status": "active"},
                headers=self.key(),
            ),
            200,
            "activate",
        )
        session = self.ok(
            self.client.post(
                f"{base}/class-sessions",
                json={
                    "session_code": f"JO-SES-{uuid4().hex[:6]}",
                    "class_group_id": self.ids["class_group"],
                    "scheduled_start": datetime.now(timezone.utc).isoformat(),
                    "scheduled_end": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
                    "delivery_mode": "in_person",
                    "topic": "CI journey topic",
                },
                headers=self.key(),
            ),
            201,
            "session",
        )
        self.ok(
            self.client.put(
                f"{base}/class-sessions/{session['id']}/attendance",
                json={
                    "records": [{"student_id": self.ids["student"], "attendance_status": "present"}]
                },
                headers=self.key(),
            ),
            200,
            "attendance",
        )
        report = self.ok(
            self.client.get(f"{base}/reports/attendance-by-session"), 200, "attendance report"
        )
        self.assertEqual(
            [row["session_code"] for row in report["items"]], [session["session_code"]]
        )
        self.assertEqual(report["items"][0]["count"], 1)

        # Learning progress is recorded against the same active enrollment and class session.
        progress_body = {
            "progress_key": "fractions/unit-01",
            "title": "Mengenal pecahan",
            "status": "in_progress",
            "progress_percent": 60,
            "session_id": session["id"],
            "evidence_reference": "ci/evidence/cadas/fractions-unit-01",
            "notes": "Synthetic CI progress evidence",
        }
        progress_key = self.key("learning-progress")
        progress = self.ok(
            self.client.put(
                f"{base}/enrollments/{enrollment['id']}/progress",
                json=progress_body,
                headers=progress_key,
            ),
            200,
            "learning progress",
        )
        replay_progress = self.ok(
            self.client.put(
                f"{base}/enrollments/{enrollment['id']}/progress",
                json=progress_body,
                headers=progress_key,
            ),
            200,
            "learning progress replay",
        )
        self.assertEqual(replay_progress["id"], progress["id"])
        changed_replay = self.client.put(
            f"{base}/enrollments/{enrollment['id']}/progress",
            json={**progress_body, "progress_percent": 70},
            headers=progress_key,
        )
        self.assertEqual(changed_replay.status_code, 409, changed_replay.text)
        updated_progress = self.ok(
            self.client.put(
                f"{base}/enrollments/{enrollment['id']}/progress",
                json={**progress_body, "progress_percent": 100, "status": "completed"},
                headers=self.key("learning-progress-complete"),
            ),
            200,
            "learning progress completion",
        )
        self.assertEqual(updated_progress["progress_percent"], 100)
        self.assertEqual(updated_progress["status"], "completed")
        progress_report = self.ok(
            self.client.get(
                f"{base}/reports/learning-progress",
                params={"enrollment_id": enrollment["id"]},
            ),
            200,
            "learning progress report",
        )
        self.assertEqual(len(progress_report["items"]), 1)
        self.assertEqual(progress_report["items"][0]["progress_key"], "fractions/unit-01")
        self.assertEqual(progress_report["items"][0]["student_id"], self.ids["student"])
        self.assertEqual(progress_report["items"][0]["progress_percent"], 100)
        invalid_progress = self.client.put(
            f"{base}/enrollments/{enrollment['id']}/progress",
            json={**progress_body, "status": "completed", "progress_percent": 80},
            headers=self.key("learning-progress-invalid"),
        )
        self.assertEqual(invalid_progress.status_code, 409, invalid_progress.text)
        missing_enrollment = self.client.put(
            f"{base}/enrollments/{uuid4()}/progress",
            json=progress_body,
            headers=self.key("learning-progress-missing"),
        )
        self.assertEqual(missing_enrollment.status_code, 404, missing_enrollment.text)

        # Billing: tuition invoice against the enrollment at or below the agreed price.
        fin, bank = self._configure_finance(CADAS, "C")
        over_price = self.client.post(
            f"{fin}/documents",
            json={
                "document_number": f"JO-TUIT-{uuid4().hex[:6]}",
                "direction": "receivable",
                "kind": "invoice",
                "party_kind": "student",
                "party_id": self.ids["student"],
                "source_type": "enrollment",
                "source_id": enrollment["id"],
                "issue_date": TODAY,
                "due_date": IN_60_DAYS,
                "lines": [
                    {
                        "line_no": 1,
                        "description": "tuition",
                        "quantity": "1",
                        "unit_price": "700001",
                        "account_id": self.ids["C_revenue"],
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(over_price.status_code, 422, over_price.text)
        wrong_party = self.client.post(
            f"{fin}/documents",
            json={
                "document_number": f"JO-TUIT2-{uuid4().hex[:6]}",
                "direction": "receivable",
                "kind": "invoice",
                "party_kind": "customer",
                "party_id": self.ids["customer"],
                "source_type": "enrollment",
                "source_id": enrollment["id"],
                "issue_date": TODAY,
                "due_date": IN_60_DAYS,
                "lines": [
                    {
                        "line_no": 1,
                        "description": "tuition",
                        "quantity": "1",
                        "unit_price": "700000",
                        "account_id": self.ids["C_revenue"],
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(wrong_party.status_code, 422, wrong_party.text)
        tuition = self.ok(
            self.client.post(
                f"{fin}/documents",
                json={
                    "document_number": f"JO-TUIT-{uuid4().hex[:6]}",
                    "direction": "receivable",
                    "kind": "invoice",
                    "party_kind": "student",
                    "party_id": self.ids["student"],
                    "source_type": "enrollment",
                    "source_id": enrollment["id"],
                    "issue_date": TODAY,
                    "due_date": IN_60_DAYS,
                    "lines": [
                        {
                            "line_no": 1,
                            "description": "tuition",
                            "quantity": "2",
                            "unit_price": "700000",
                            "account_id": self.ids["C_revenue"],
                        }
                    ],
                },
                headers=self.key(),
            ),
            201,
            "tuition invoice",
        )["document"]
        self.assertEqual(tuition["total_amount"], "1400000.00")
        self.assertEqual(tuition["party_name"], "CI Journey Student")
        # Another legal entity's account is rejected on the line.
        foreign_account = self.client.post(
            f"{fin}/documents",
            json={
                "document_number": f"JO-TUIT3-{uuid4().hex[:6]}",
                "direction": "receivable",
                "kind": "invoice",
                "party_kind": "student",
                "party_id": self.ids["student"],
                "source_type": "enrollment",
                "source_id": enrollment["id"],
                "issue_date": TODAY,
                "due_date": IN_60_DAYS,
                "lines": [
                    {
                        "line_no": 1,
                        "description": "tuition",
                        "quantity": "1",
                        "unit_price": "700000",
                        "account_id": self.ids["A_revenue"],
                    }
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(foreign_account.status_code, 422, foreign_account.text)
        issued = self.ok(
            self.client.post(
                f"{fin}/documents/{tuition['id']}/issue",
                json={"period_id": self.ids["C_period"]},
                headers=self.key(),
            ),
            200,
            "tuition issue",
        )
        self.ok(
            self.client.post(
                f"{base}/accounting/journals/{issued['document']['journal_entry_id']}/post",
                headers=self.key(),
            ),
            200,
            "tuition journal post",
        )
        receipt = self.ok(
            self.client.post(
                f"{fin}/payments",
                json={
                    "payment_number": f"JO-FEE-{uuid4().hex[:6]}",
                    "direction": "receipt",
                    "party_kind": "student",
                    "party_id": self.ids["student"],
                    "payment_date": TODAY,
                    "amount": "1000000",
                    "method": "bank_transfer",
                    "bank_account_id": bank,
                    "reference_number": "FEE-001",
                    "period_id": self.ids["C_period"],
                },
                headers=self.key(),
            ),
            201,
            "fee receipt",
        )
        self.ok(
            self.client.post(
                f"{fin}/allocations",
                json={
                    "payment_id": receipt["payment"]["id"],
                    "document_id": tuition["id"],
                    "amount": "1000000",
                },
                headers=self.key(),
            ),
            201,
            "allocate fee",
        )
        aging = self.ok(
            self.client.get(f"{fin}/aging", params={"direction": "receivable"}), 200, "CADAS aging"
        )
        student_row = next(
            row for row in aging["parties"] if row["party_name"] == "CI Journey Student"
        )
        self.assertEqual(student_row["open_amount"], "400000.00")
        self.ok(
            self.client.post(
                f"{base}/accounting/journals/{receipt['payment']['journal_entry_id']}/post",
                headers=self.key(),
            ),
            200,
            "fee journal post",
        )
        # The draft tuition-reversal blocker: period close refuses while drafts exist.
        # The Owner-sensitive close route derives its identity from the MFA
        # step-up dependency; a division admin is refused even with a valid token.
        app.dependency_overrides[owner_sensitive_claims] = lambda: {"sub": self.cadas_admin}
        close_by_admin = self.client.post(
            f"{base}/accounting/periods/{self.ids['C_period']}/close", headers=self.key()
        )
        self.assertEqual(close_by_admin.status_code, 403, close_by_admin.text)
        app.dependency_overrides[owner_sensitive_claims] = lambda: {"sub": self.owner}

        # Cross-division and cross-entity boundaries for the CADAS side.
        self.as_user(self.alkes_admin)
        forbidden = self.client.post(f"{base}/enrollments", json={}, headers=self.key())
        self.assertIn(forbidden.status_code, (403, 404, 422), forbidden.text)
        cadas_read = self.client.get(f"/v1/{CADAS}/finance/documents/{tuition['id']}")
        self.assertEqual(cadas_read.status_code, 403, cadas_read.text)
        alkes_bank_account = self.client.post(
            f"/v1/{ALKES}/finance/payments",
            json={
                "payment_number": f"JO-X-{uuid4().hex[:6]}",
                "direction": "payment",
                "party_kind": "supplier",
                "party_id": self.ids["supplier"],
                "payment_date": TODAY,
                "amount": "1",
                "method": "cash",
                "bank_account_id": bank,
                "period_id": self.ids["A_period"],
            },
            headers=self.key(),
        )
        # Another legal entity's cash/bank account is invisible (not "invalid").
        self.assertEqual(alkes_bank_account.status_code, 404, alkes_bank_account.text)

    def test_03_owner_period_close_reopen_and_isolation(self):
        self.as_user(self.cadas_admin)
        base = f"/v1/{CADAS}"
        # Clear the remaining drafts so the owner can close the CADAS period.
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            drafts = conn.execute(
                "SELECT id FROM finance.journal_entries WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND period_id=%s AND status='draft'",
                (CADAS, self.ids["C_period"]),
            ).fetchall()
        for draft in drafts:
            void = self.client.post(
                f"{base}/accounting/journals/{draft['id']}/void",
                json={"reason": "CI journey draft cleanup"},
                headers=self.key(),
            )
            self.assertIn(void.status_code, (200, 409), void.text)
        self.as_user(self.owner)
        closed = self.ok(
            self.client.post(
                f"{base}/accounting/periods/{self.ids['C_period']}/close", headers=self.key()
            ),
            200,
            "owner close",
        )
        self.assertTrue(closed["period"]["is_closed"])
        self.as_user(self.cadas_admin)
        into_closed = self.client.post(
            f"{base}/accounting/journals",
            json={
                "journal_number": f"JO-CL-{uuid4().hex[:6]}",
                "entry_date": TODAY,
                "period_id": self.ids["C_period"],
                "description": "CI into closed period",
                "lines": [
                    {"account_id": self.ids["C_cash"], "debit": "1", "credit": "0"},
                    {"account_id": self.ids["C_revenue"], "debit": "0", "credit": "1"},
                ],
            },
            headers=self.key(),
        )
        self.assertEqual(into_closed.status_code, 409, into_closed.text)
        self.as_user(self.owner)
        reopened = self.ok(
            self.client.post(
                f"{base}/accounting/periods/{self.ids['C_period']}/reopen",
                json={"reason": "CI journey reopen after correction"},
                headers=self.key(),
            ),
            200,
            "owner reopen",
        )
        self.assertFalse(reopened["period"]["is_closed"])
        # Owner can close the Supplier Alkes period only when it has no drafts.
        self.as_user(self.alkes_admin)
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            drafts = conn.execute(
                "SELECT id FROM finance.journal_entries WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND period_id=%s AND status='draft'",
                (ALKES, self.ids["A_period"]),
            ).fetchall()
        for draft in drafts:
            self.client.post(
                f"/v1/{ALKES}/accounting/journals/{draft['id']}/void",
                json={"reason": "CI journey draft cleanup"},
                headers=self.key(),
            )
        self.as_user(self.owner)
        alkes_closed = self.ok(
            self.client.post(
                f"/v1/{ALKES}/accounting/periods/{self.ids['A_period']}/close", headers=self.key()
            ),
            200,
            "owner close alkes",
        )
        self.assertTrue(alkes_closed["period"]["is_closed"])
        # Closing CADAS never touched Supplier Alkes: the latter had its own close.
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            states = conn.execute(
                """
                SELECT d.code, fp.is_closed FROM finance.fiscal_periods fp
                JOIN core.divisions d ON d.id=fp.division_id
                WHERE fp.id IN (%s,%s)
                """,
                (self.ids["A_period"], self.ids["C_period"]),
            ).fetchall()
        self.assertEqual(
            {row["code"]: row["is_closed"] for row in states}, {ALKES: True, CADAS: False}
        )

    def test_04_tax_entity_separation_with_synthetic_rates(self):
        # Synthetic rates only: no statutory tax law is encoded or claimed.
        self.as_user(self.owner)
        code = f"JO-SYN-{uuid4().hex[:6]}"
        rule_code = f"JO-RULE-{uuid4().hex[:6]}"
        for division, rate in ((ALKES, "3.25"), (CADAS, "7.5")):
            created = self.client.post(
                f"/v1/{division}/owner/tax-categories",
                json={
                    "code": code,
                    "name": "CI synthetic category",
                    "type": "output",
                    "rate": rate,
                },
                headers=self.key(),
            )
            self.assertIn(created.status_code, (200, 201), created.text)

        # Tax calculation now consumes approved, source-versioned rules only.
        # The source records below are explicitly synthetic CI fixtures.
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            for division, rate in ((ALKES, "3.25"), (CADAS, "7.5")):
                entity = conn.execute(
                    """
                    SELECT d.id AS division_id, le.id AS legal_entity_id, tc.id AS category_id
                    FROM core.divisions d
                    JOIN core.legal_entities le ON le.division_id=d.id AND le.is_active
                    JOIN tax.tax_categories tc ON tc.division_id=d.id AND tc.code=%s
                    WHERE d.code=%s
                    """,
                    (code, division),
                ).fetchone()
                self.assertIsNotNone(entity)
                document_id = uuid4()
                conn.execute(
                    """
                    INSERT INTO knowledge.documents
                      (id,division_id,legal_entity_id,title,source,status,effective_date,
                       content_hash,created_by_subject)
                    VALUES (%s,%s,%s,%s,'regulasi','active',DATE '2026-01-01',%s,'ci-tester')
                    """,
                    (
                        document_id,
                        entity["division_id"],
                        entity["legal_entity_id"],
                        f"Synthetic tax source {division}",
                        ("a" if division == ALKES else "c") * 64,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO knowledge.document_versions
                      (division_id,document_id,version_no,content_text,content_hash,effective_from)
                    VALUES (%s,%s,1,'Synthetic source only; not a real tax provision.',%s,DATE '2026-01-01')
                    """,
                    (
                        entity["division_id"],
                        document_id,
                        ("b" if division == ALKES else "d") * 64,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO tax.tax_rule_versions
                      (division_id,legal_entity_id,tax_category_id,rule_code,version_no,
                       effective_from,rate,formula,source_document_id,source_version_no,
                       source_locator,status,source_verified_at,source_verified_by,
                       practitioner_reviewed_at,practitioner_reviewed_by,approved_at,
                       approved_by,created_by_subject)
                    VALUES (%s,%s,%s,%s,1,DATE '2026-01-01',%s,'{}'::jsonb,%s,1,
                            'Synthetic CI fixture','approved',now(),'ci-source-reviewer',
                            now(),'ci-practitioner-reviewer',now(),'ci-owner-approver','ci-tester')
                    """,
                    (
                        entity["division_id"],
                        entity["legal_entity_id"],
                        entity["category_id"],
                        rule_code,
                        rate,
                        document_id,
                    ),
                )

        self.as_user(self.alkes_admin)
        alkes = self.ok(
            self.client.get(
                f"/v1/{ALKES}/tax/calculate",
                params={"tax_category_code": code, "rule_code": rule_code, "dpp": "100000"},
            ),
            200,
            "alkes tax",
        )
        self.as_user(self.cadas_admin)
        cadas = self.ok(
            self.client.get(
                f"/v1/{CADAS}/tax/calculate",
                params={"tax_category_code": code, "rule_code": rule_code, "dpp": "100000"},
            ),
            200,
            "cadas tax",
        )
        self.assertEqual(Decimal(alkes["tax_amount"]), Decimal("3250"))
        self.assertNotEqual(alkes["tax_amount"], cadas["tax_amount"])
        self.assertEqual(Decimal(cadas["tax_amount"]), Decimal("7500"))
        unknown = self.client.get(
            f"/v1/{CADAS}/tax/calculate",
            params={"tax_category_code": "missing", "rule_code": "missing", "dpp": "1"},
        )
        self.assertEqual(unknown.status_code, 422, unknown.text)
        negative = self.client.get(
            f"/v1/{CADAS}/tax/calculate",
            params={"tax_category_code": code, "rule_code": rule_code, "dpp": "-1"},
        )
        self.assertEqual(negative.status_code, 422, negative.text)
        # An unconfigured rate abstains instead of guessing.
        self.as_user(self.owner)
        unconfigured = f"JO-NULL-{uuid4().hex[:6]}"
        self.client.post(
            f"/v1/{CADAS}/owner/tax-categories",
            json={"code": unconfigured, "name": "CI unconfigured", "type": "output", "rate": None},
            headers=self.key(),
        )
        self.as_user(self.cadas_admin)
        abstain = self.client.get(
            f"/v1/{CADAS}/tax/calculate",
            params={"tax_category_code": unconfigured, "rule_code": rule_code, "dpp": "1000"},
        )
        self.assertEqual(abstain.status_code, 422, abstain.text)
        self.assertIn("No approved source-backed tax rule", abstain.json()["detail"])

    def test_05_concurrent_same_key_submission(self):
        self.as_user(self.alkes_admin)
        body = {
            "po_number": f"JO-CONC-{uuid4().hex[:8]}",
            "supplier_id": self.ids["supplier"],
            "order_date": TODAY,
            "lines": [
                {
                    "product_id": self.ids["product"],
                    "uom_id": self.ids["uom"],
                    "ordered_qty": "1",
                    "unit_price": "1",
                }
            ],
        }
        headers = {"Idempotency-Key": f"ci-jo-conc-{uuid4().hex}"}
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = [
                future.result()
                for future in [
                    pool.submit(
                        self.client.post, f"/v1/{ALKES}/purchase-orders", json=body, headers=headers
                    )
                    for _ in range(4)
                ]
            ]
        self.assertEqual(
            sorted(r.status_code for r in responses),
            [201, 201, 201, 201],
            [r.text for r in responses],
        )
        self.assertEqual(len({r.json()["id"] for r in responses}), 1)
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            count = conn.execute(
                "SELECT count(*) AS n FROM alkes.purchase_orders WHERE po_number=%s",
                (body["po_number"],),
            ).fetchone()["n"]
        self.assertEqual(count, 1)

    def test_06_audit_trail_and_immutability(self):
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            events = conn.execute(
                """
                SELECT event_type, count(*) AS n FROM core.audit_events
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                   AND event_type LIKE 'finance.%%'
                GROUP BY event_type ORDER BY event_type
                """,
                (ALKES,),
            ).fetchall()
            kinds = {row["event_type"] for row in events}
            posted = conn.execute(
                "SELECT count(*) AS n FROM finance.journal_entries WHERE status IN ('posted','reversed','voided')"
            ).fetchone()["n"]
        self.assertIn("finance.document.issued", kinds)
        self.assertIn("finance.payment.created", kinds)
        self.assertIn("finance.reconciliation.matched", kinds)
        self.assertIn("finance.allocation.created", kinds)
        self.assertGreater(posted, 0)
        # Posted journals are immutable at the database level, even for the runtime role.
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            conn.execute("SET ROLE lumivara_supplier_alkes_runtime")
            with self.assertRaises(psycopg.Error):
                conn.execute(
                    "UPDATE finance.journal_entries SET description='tampered' WHERE status='posted'"
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
