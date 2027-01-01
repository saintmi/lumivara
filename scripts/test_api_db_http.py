"""Real HTTP-to-PostgreSQL transaction tests against disposable PostgreSQL 18."""

from __future__ import annotations

import os
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

from api.index import app
from api.main import verified_claims

DIVISION = "supplier_alkes"


class SalesOrderHttpDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = get_test_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: LUMIVARA_TEST_DATABASE_URL is not configured.")
        os.environ["DATABASE_URL_ALKES"] = cls.dsn
        cls.subject = f"ci-http-admin-{uuid4().hex}"
        cls.operator_subject = f"ci-http-operator-{uuid4().hex}"
        cls.cadas_operator_subject = f"ci-http-cadas-operator-{uuid4().hex}"
        os.environ["DATABASE_URL_CADAS"] = cls.dsn
        with connect_test_db(cls.dsn, row_factory=dict_row) as conn:
            did = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)
            ).fetchone()["id"]
            cls.division_id = str(did)
            user = conn.execute(
                """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                   VALUES (%s,%s,'CI HTTP Division Admin',true) RETURNING id""",
                (cls.subject, f"{cls.subject}@example.invalid"),
            ).fetchone()
            conn.execute(
                """INSERT INTO core.division_memberships(user_id,division_id,role_code)
                   VALUES (%s,%s,'division_admin')""",
                (user["id"], did),
            )
            operator = conn.execute(
                """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                   VALUES (%s,%s,'CI HTTP Operator',true) RETURNING id""",
                (cls.operator_subject, f"{cls.operator_subject}@example.invalid"),
            ).fetchone()
            conn.execute(
                """INSERT INTO core.division_memberships(user_id,division_id,role_code)
                   VALUES (%s,%s,'operator')""",
                (operator["id"], did),
            )
            cadas_id = conn.execute("SELECT id FROM core.divisions WHERE code='cadas'").fetchone()[
                "id"
            ]
            cadas_operator = conn.execute(
                """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                   VALUES (%s,%s,'CI HTTP CADAS Operator',true) RETURNING id""",
                (
                    cls.cadas_operator_subject,
                    f"{cls.cadas_operator_subject}@example.invalid",
                ),
            ).fetchone()
            conn.execute(
                """INSERT INTO core.division_memberships(user_id,division_id,role_code)
                   VALUES (%s,%s,'operator')""",
                (cadas_operator["id"], cadas_id),
            )
            unit = conn.execute(
                """INSERT INTO alkes.units_of_measure(division_id,code,name,precision)
                   VALUES (%s,%s,'HTTP unit',0) RETURNING id""",
                (did, f"HTTP-UT-{uuid4().hex}"),
            ).fetchone()
            product = conn.execute(
                """INSERT INTO alkes.products(division_id,sku,name,base_uom_id)
                   VALUES (%s,%s,'HTTP product',%s) RETURNING id""",
                (did, f"HTTP-SKU-{uuid4().hex}", unit["id"]),
            ).fetchone()
            cls.product_id = str(product["id"])
            cls.unit_id = str(unit["id"])
        cls.previous_override = app.dependency_overrides.get(verified_claims)
        app.dependency_overrides[verified_claims] = lambda: {"sub": cls.subject}
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.pop(verified_claims, None)
        if cls.previous_override is not None:
            app.dependency_overrides[verified_claims] = cls.previous_override

    def test_operator_can_read_but_cannot_mutate(self):
        app.dependency_overrides[verified_claims] = lambda: {"sub": self.operator_subject}
        try:
            read_response = self.client.get(f"/v1/{DIVISION}/workflows/sales-orders?limit=10")
            self.assertEqual(read_response.status_code, 200, read_response.text)
            mutation_response = self.client.post(
                f"/v1/{DIVISION}/sales-orders",
                json=self._payload(f"OPERATOR-SO-{uuid4().hex}"),
                headers={"Idempotency-Key": f"OPERATOR-IDEM-{uuid4().hex}"},
            )
            self.assertEqual(mutation_response.status_code, 403, mutation_response.text)
        finally:
            app.dependency_overrides[verified_claims] = lambda: {"sub": self.subject}

    def test_cadas_operator_cannot_mutate_attendance(self):
        app.dependency_overrides[verified_claims] = lambda: {"sub": self.cadas_operator_subject}
        try:
            enrollment_read = self.client.get("/v1/cadas/workflows/enrollments?limit=10")
            self.assertEqual(enrollment_read.status_code, 200, enrollment_read.text)
            response = self.client.put(
                f"/v1/cadas/class-sessions/{uuid4()}/attendance",
                json={
                    "records": [
                        {
                            "student_id": str(uuid4()),
                            "attendance_status": "present",
                            "notes": "operator denial test",
                        }
                    ]
                },
                headers={"Idempotency-Key": f"CADAS-OP-IDEM-{uuid4().hex}"},
            )
            self.assertEqual(response.status_code, 403, response.text)
        finally:
            app.dependency_overrides[verified_claims] = lambda: {"sub": self.subject}

    def test_supplier_route_rejects_cross_division_path(self):
        response = self.client.post(
            "/v1/cadas/purchase-orders",
            json={
                "po_number": f"CROSS-{uuid4().hex}",
                "supplier_id": str(uuid4()),
                "order_date": "2026-12-28",
                "lines": [
                    {
                        "product_id": self.product_id,
                        "uom_id": self.unit_id,
                        "ordered_qty": 1,
                        "unit_price": 0,
                    }
                ],
            },
            headers={"Idempotency-Key": f"CROSS-DIV-IDEM-{uuid4().hex}"},
        )
        self.assertEqual(response.status_code, 404, response.text)

    def _payload(self, order_number, product_id=None):
        return {
            "order_number": order_number,
            "customer_name": "CI transaction customer",
            "currency_code": "IDR",
            "lines": [
                {
                    "line_no": 1,
                    "product_id": product_id or self.product_id,
                    "ordered_qty": 2,
                    "unit_price": 125000,
                }
            ],
        }

    def test_http_commit_and_idempotent_replay(self):
        number, key = f"HTTP-SO-{uuid4().hex}", f"HTTP-IDEM-{uuid4().hex}"
        payload = self._payload(number)
        first = self.client.post(
            f"/v1/{DIVISION}/sales-orders", json=payload, headers={"Idempotency-Key": key}
        )
        replay = self.client.post(
            f"/v1/{DIVISION}/sales-orders", json=payload, headers={"Idempotency-Key": key}
        )
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(replay.status_code, 201, replay.text)
        self.assertEqual(first.json()["id"], replay.json()["id"])
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            count = conn.execute(
                "SELECT count(*) AS n FROM alkes.sales_orders WHERE order_number=%s", (number,)
            ).fetchone()["n"]
            self.assertEqual(count, 1)

    def test_quarantine_recall_and_equipment_service_lifecycle(self):
        suffix = uuid4().hex
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            batch_product = conn.execute(
                """
                INSERT INTO alkes.products
                  (division_id,sku,name,base_uom_id,requires_batch,requires_serial)
                VALUES (%s,%s,%s,%s,true,false) RETURNING id
                """,
                (
                    self.division_id,
                    f"CI-BATCH-SKU-{suffix}",
                    "CI batch tracked product",
                    self.unit_id,
                ),
            ).fetchone()
            equipment_product = conn.execute(
                """
                INSERT INTO alkes.products
                  (division_id,sku,name,base_uom_id,requires_batch,requires_serial)
                VALUES (%s,%s,%s,%s,false,true) RETURNING id
                """,
                (
                    self.division_id,
                    f"CI-SERIAL-SKU-{suffix}",
                    "CI serial tracked product",
                    self.unit_id,
                ),
            ).fetchone()
            supplier = conn.execute(
                """
                INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
                VALUES (%s,%s,'CI lifecycle supplier') RETURNING id
                """,
                (self.division_id, f"CI-SUP-{suffix}"),
            ).fetchone()
            purchase_order = conn.execute(
                """
                INSERT INTO alkes.purchase_orders(division_id,po_number,supplier_id)
                VALUES (%s,%s,%s) RETURNING id
                """,
                (self.division_id, f"CI-PO-{suffix}", supplier["id"]),
            ).fetchone()
            po_line = conn.execute(
                """
                INSERT INTO alkes.purchase_order_lines
                  (division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty,unit_price)
                VALUES (%s,%s,1,%s,%s,1,0) RETURNING id
                """,
                (
                    self.division_id,
                    purchase_order["id"],
                    batch_product["id"],
                    self.unit_id,
                ),
            ).fetchone()
            serial_po_line = conn.execute(
                """
                INSERT INTO alkes.purchase_order_lines
                  (division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty,unit_price)
                VALUES (%s,%s,2,%s,%s,1,0) RETURNING id
                """,
                (
                    self.division_id,
                    purchase_order["id"],
                    equipment_product["id"],
                    self.unit_id,
                ),
            ).fetchone()
            grn = conn.execute(
                """
                INSERT INTO alkes.grn_staging
                  (division_id,grn_number,purchase_order_id,received_by_subject)
                VALUES (%s,%s,%s,%s) RETURNING id
                """,
                (self.division_id, f"CI-GRN-{suffix}", purchase_order["id"], self.subject),
            ).fetchone()
            grn_line = conn.execute(
                """
                INSERT INTO alkes.grn_staging_lines
                  (division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,
                   received_qty,supplier_batch_no,expiry_date)
                VALUES (%s,%s,%s,%s,1,%s,CURRENT_DATE + INTERVAL '365 days')
                RETURNING id
                """,
                (
                    self.division_id,
                    grn["id"],
                    purchase_order["id"],
                    po_line["id"],
                    f"CI-BATCH-{suffix}",
                ),
            ).fetchone()
            serial_grn_line = conn.execute(
                """
                INSERT INTO alkes.grn_staging_lines
                  (division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,
                   received_qty,supplier_batch_no,expiry_date,serial_numbers)
                VALUES (%s,%s,%s,%s,1,%s,CURRENT_DATE + INTERVAL '365 days',ARRAY[%s])
                RETURNING id
                """,
                (
                    self.division_id,
                    grn["id"],
                    purchase_order["id"],
                    serial_po_line["id"],
                    f"CI-SERIAL-BATCH-{suffix}",
                    f"CI-SERIAL-{suffix}",
                ),
            ).fetchone()
            warehouse = conn.execute(
                """
                INSERT INTO alkes.warehouses(division_id,code,name)
                VALUES (%s,%s,'CI lifecycle warehouse') RETURNING id
                """,
                (self.division_id, f"CI-WH-{suffix}"),
            ).fetchone()
            batch = conn.execute(
                """
                INSERT INTO alkes.inventory_batches
                  (division_id,product_id,warehouse_id,batch_number,expiry_date)
                VALUES (%s,%s,%s,%s,CURRENT_DATE + INTERVAL '365 days')
                RETURNING id
                """,
                (self.division_id, batch_product["id"], warehouse["id"], f"CI-BATCH-{suffix}"),
            ).fetchone()
        # Quality control applies to a submitted receipt: submit the fixture
        # purchase order and GRN before the API inspects its lines.
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            conn.execute(
                "UPDATE alkes.purchase_orders SET status='submitted',submitted_at=now() WHERE id=%s",
                (purchase_order["id"],),
            )
            conn.execute(
                """
                UPDATE alkes.grn_staging
                SET status='submitted',submitted_at=now(),
                    delivery_note_object_key=%s,delivery_note_sha256=%s
                WHERE id=%s
                """,
                (f"ci/evidence/{suffix}.pdf", "a" * 64, grn["id"]),
            )
        initial_qc = self.client.post(
            f"/v1/{DIVISION}/inventory/qc-inspections",
            json={
                "grn_line_id": str(grn_line["id"]),
                "batch_id": str(batch["id"]),
                "serial_unit_id": None,
                "inspection_number": f"CI-QC-INITIAL-{suffix}",
                "result": "accepted",
                "notes": "Initial accepted QC releases new batch",
            },
            headers={"Idempotency-Key": f"CI-QC-INITIAL-{suffix}"},
        )
        self.assertEqual(initial_qc.status_code, 201, initial_qc.text)
        opened = self.client.post(
            f"/v1/{DIVISION}/inventory/quarantine-events",
            json={
                "batch_id": str(batch["id"]),
                "serial_unit_id": None,
                "reason_code": "CI_QC_HOLD",
                "reason_detail": "PostgreSQL lifecycle integration test",
            },
            headers={"Idempotency-Key": f"CI-QUARANTINE-{suffix}"},
        )
        self.assertEqual(opened.status_code, 201, opened.text)
        event_id = opened.json()["id"]
        premature = self.client.post(
            f"/v1/{DIVISION}/inventory/quarantine-events/{event_id}/release",
            json={"release_notes": "Should be blocked before accepted QC"},
            headers={"Idempotency-Key": f"CI-QUARANTINE-EARLY-{suffix}"},
        )
        self.assertEqual(premature.status_code, 409, premature.text)
        qc = self.client.post(
            f"/v1/{DIVISION}/inventory/qc-inspections",
            json={
                "grn_line_id": str(grn_line["id"]),
                "batch_id": str(batch["id"]),
                "serial_unit_id": None,
                "inspection_number": f"CI-QC-{suffix}",
                "result": "accepted",
                "notes": "Accepted after quarantine opened",
            },
            headers={"Idempotency-Key": f"CI-QC-{suffix}"},
        )
        self.assertEqual(qc.status_code, 201, qc.text)
        released = self.client.post(
            f"/v1/{DIVISION}/inventory/quarantine-events/{event_id}/release",
            json={"release_notes": "Accepted QC confirms release"},
            headers={"Idempotency-Key": f"CI-QUARANTINE-RELEASE-{suffix}"},
        )
        self.assertEqual(released.status_code, 200, released.text)
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            quality_state = conn.execute(
                "SELECT quality_state FROM alkes.inventory_batches WHERE id=%s",
                (batch["id"],),
            ).fetchone()["quality_state"]
            self.assertEqual(quality_state, "released")

        recall = self.client.post(
            f"/v1/{DIVISION}/recalls",
            json={
                "recall_number": f"CI-RECALL-{suffix}",
                "source_type": "manufacturer",
                "source_reference": f"CI-{suffix}",
                "reason": "PostgreSQL lifecycle integration test",
            },
            headers={"Idempotency-Key": f"CI-RECALL-CREATE-{suffix}"},
        )
        self.assertEqual(recall.status_code, 201, recall.text)
        recall_id = recall.json()["id"]
        target = self.client.post(
            f"/v1/{DIVISION}/recalls/{recall_id}/targets",
            json={
                "batch_id": str(batch["id"]),
                "serial_unit_id": None,
                "customer_name": "CI customer",
                "affected_quantity": 1,
            },
            headers={"Idempotency-Key": f"CI-RECALL-TARGET-CREATE-{suffix}"},
        )
        self.assertEqual(target.status_code, 201, target.text)
        target_id = target.json()["id"]
        updated_target = self.client.patch(
            f"/v1/{DIVISION}/recalls/{recall_id}/targets/{target_id}",
            json={"containment_state": "customer_notified", "notes": "Customer notified"},
            headers={"Idempotency-Key": f"CI-RECALL-TARGET-{suffix}"},
        )
        self.assertEqual(updated_target.status_code, 200, updated_target.text)
        closed = self.client.post(
            f"/v1/{DIVISION}/recalls/{recall_id}/close",
            json={"closure_notes": "All targets contained and customer notified"},
            headers={"Idempotency-Key": f"CI-RECALL-CLOSE-{suffix}"},
        )
        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertEqual(closed.json()["status"], "closed")

        serial = self.client.post(
            f"/v1/{DIVISION}/inventory/serials",
            json={
                "product_id": str(equipment_product["id"]),
                "batch_id": None,
                "serial_number": f"CI-SERIAL-{suffix}",
            },
            headers={"Idempotency-Key": f"CI-SERIAL-CREATE-{suffix}"},
        )
        self.assertEqual(serial.status_code, 201, serial.text)
        serial_qc = self.client.post(
            f"/v1/{DIVISION}/inventory/qc-inspections",
            json={
                "grn_line_id": str(serial_grn_line["id"]),
                "batch_id": None,
                "serial_unit_id": serial.json()["id"],
                "inspection_number": f"CI-QC-SERIAL-{suffix}",
                "result": "accepted",
                "notes": "Serial accepted before equipment registration",
            },
            headers={"Idempotency-Key": f"CI-QC-SERIAL-{suffix}"},
        )
        self.assertEqual(serial_qc.status_code, 201, serial_qc.text)
        asset = self.client.post(
            f"/v1/{DIVISION}/equipment/assets",
            json={
                "product_id": str(equipment_product["id"]),
                "serial_unit_id": serial.json()["id"],
                "asset_tag": f"CI-ASSET-{suffix}",
                "customer_name": "CI customer",
                "customer_site": "CI site",
            },
            headers={"Idempotency-Key": f"CI-ASSET-CREATE-{suffix}"},
        )
        self.assertEqual(asset.status_code, 201, asset.text)
        service = self.client.post(
            f"/v1/{DIVISION}/equipment/service-orders",
            json={
                "asset_id": asset.json()["id"],
                "service_number": f"CI-SERVICE-{suffix}",
                "service_type": "preventive",
                "scheduled_at": "2026-12-28T09:00:00Z",
            },
            headers={"Idempotency-Key": f"CI-SERVICE-CREATE-{suffix}"},
        )
        self.assertEqual(service.status_code, 201, service.text)
        service_id = service.json()["id"]
        for status in ("scheduled", "in_progress"):
            changed = self.client.patch(
                f"/v1/{DIVISION}/equipment/service-orders/{service_id}/status",
                json={"status": status},
                headers={"Idempotency-Key": f"CI-SERVICE-{status}-{suffix}"},
            )
            self.assertEqual(changed.status_code, 200, changed.text)
        completed = self.client.patch(
            f"/v1/{DIVISION}/equipment/service-orders/{service_id}/status",
            json={
                "status": "completed",
                "findings": "No abnormality",
                "actions_taken": "Preventive maintenance completed",
            },
            headers={"Idempotency-Key": f"CI-SERVICE-COMPLETE-{suffix}"},
        )
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertEqual(completed.json()["status"], "completed")

    def test_purchase_order_and_grn_evidence_lifecycle(self):
        suffix = uuid4().hex
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            conn.execute("SET ROLE lumivara_supplier_alkes_runtime")
            supplier = conn.execute(
                """INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
                   VALUES (%s,%s,'HTTP lifecycle supplier') RETURNING id""",
                (self.division_id, f"HTTP-LIFE-SUP-{suffix}"),
            ).fetchone()
            ledger_before = conn.execute(
                "SELECT count(*) AS n FROM alkes.inventory_ledger WHERE division_id=%s",
                (self.division_id,),
            ).fetchone()["n"]

        created_po = self.client.post(
            f"/v1/{DIVISION}/purchase-orders",
            json={
                "po_number": f"HTTP-LIFE-PO-{suffix}",
                "supplier_id": str(supplier["id"]),
                "order_date": "2026-12-28",
                "currency_code": "IDR",
                "lines": [
                    {
                        "product_id": self.product_id,
                        "uom_id": self.unit_id,
                        "ordered_qty": 2,
                        "unit_price": 0,
                    }
                ],
            },
            headers={"Idempotency-Key": f"HTTP-LIFE-PO-CREATE-{suffix}"},
        )
        self.assertEqual(created_po.status_code, 201, created_po.text)
        po_id = created_po.json()["id"]

        submitted_po = self.client.post(
            f"/v1/{DIVISION}/purchase-orders/{po_id}/submit",
            headers={"Idempotency-Key": f"HTTP-LIFE-PO-SUBMIT-{suffix}"},
        )
        self.assertEqual(submitted_po.status_code, 200, submitted_po.text)
        duplicate_submit = self.client.post(
            f"/v1/{DIVISION}/purchase-orders/{po_id}/submit",
            headers={"Idempotency-Key": f"HTTP-LIFE-PO-RESUBMIT-{suffix}"},
        )
        self.assertEqual(duplicate_submit.status_code, 409, duplicate_submit.text)

        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            conn.execute("SET ROLE lumivara_supplier_alkes_runtime")
            po_line = conn.execute(
                """SELECT id FROM alkes.purchase_order_lines
                   WHERE division_id=%s AND purchase_order_id=%s""",
                (self.division_id, po_id),
            ).fetchone()
            self.assertIsNotNone(po_line)

        staged_without_evidence = self.client.post(
            f"/v1/{DIVISION}/grn-staging",
            json={
                "grn_number": f"HTTP-LIFE-GRN-NO-EVIDENCE-{suffix}",
                "purchase_order_id": po_id,
                "lines": [
                    {
                        "purchase_order_line_id": str(po_line["id"]),
                        "received_qty": 2,
                        "serial_numbers": [],
                    }
                ],
            },
            headers={"Idempotency-Key": f"HTTP-LIFE-GRN-STAGE-{suffix}"},
        )
        self.assertEqual(staged_without_evidence.status_code, 201, staged_without_evidence.text)
        self.assertEqual(staged_without_evidence.json()["posting"], "none")
        rejected_submit = self.client.post(
            f"/v1/{DIVISION}/grn-staging/{staged_without_evidence.json()['id']}/submit",
            headers={"Idempotency-Key": f"HTTP-LIFE-GRN-REJECT-{suffix}"},
        )
        self.assertEqual(rejected_submit.status_code, 409, rejected_submit.text)

        # Receiving above the open ordered quantity is rejected, so the
        # rejected draft is withdrawn through its cancellation route first.
        over_receipt = self.client.post(
            f"/v1/{DIVISION}/grn-staging",
            json={
                "grn_number": f"HTTP-LIFE-GRN-OVER-{suffix}",
                "purchase_order_id": po_id,
                "lines": [
                    {
                        "purchase_order_line_id": str(po_line["id"]),
                        "received_qty": 2,
                        "serial_numbers": [],
                    }
                ],
            },
            headers={"Idempotency-Key": f"HTTP-LIFE-GRN-OVER-{suffix}"},
        )
        self.assertEqual(over_receipt.status_code, 422, over_receipt.text)
        cancelled_grn = self.client.post(
            f"/v1/{DIVISION}/grn-staging/{staged_without_evidence.json()['id']}/cancel",
            headers={"Idempotency-Key": f"HTTP-LIFE-GRN-CANCEL-{suffix}"},
        )
        self.assertEqual(cancelled_grn.status_code, 200, cancelled_grn.text)
        self.assertEqual(cancelled_grn.json()["status"], "cancelled")

        staged_with_evidence = self.client.post(
            f"/v1/{DIVISION}/grn-staging",
            json={
                "grn_number": f"HTTP-LIFE-GRN-WITH-EVIDENCE-{suffix}",
                "purchase_order_id": po_id,
                "delivery_note_object_key": f"test-evidence/{suffix}.pdf",
                "delivery_note_sha256": "a" * 64,
                "lines": [
                    {
                        "purchase_order_line_id": str(po_line["id"]),
                        "received_qty": 2,
                        "serial_numbers": [],
                    }
                ],
            },
            headers={"Idempotency-Key": f"HTTP-LIFE-GRN-STAGE-VALID-{suffix}"},
        )
        self.assertEqual(staged_with_evidence.status_code, 201, staged_with_evidence.text)
        submitted_grn = self.client.post(
            f"/v1/{DIVISION}/grn-staging/{staged_with_evidence.json()['id']}/submit",
            headers={"Idempotency-Key": f"HTTP-LIFE-GRN-SUBMIT-{suffix}"},
        )
        self.assertEqual(submitted_grn.status_code, 200, submitted_grn.text)
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            conn.execute("SET ROLE lumivara_supplier_alkes_runtime")
            statuses = conn.execute(
                """SELECT status FROM alkes.grn_staging
                   WHERE division_id=%s AND id = ANY(%s::uuid[]) ORDER BY grn_number""",
                (
                    self.division_id,
                    [
                        staged_without_evidence.json()["id"],
                        staged_with_evidence.json()["id"],
                    ],
                ),
            ).fetchall()
            ledger_after = conn.execute(
                "SELECT count(*) AS n FROM alkes.inventory_ledger WHERE division_id=%s",
                (self.division_id,),
            ).fetchone()["n"]
        self.assertEqual([row["status"] for row in statuses], ["cancelled", "submitted"])
        self.assertEqual(
            ledger_after, ledger_before, "GRN staging/submission must not post inventory"
        )

    def test_http_line_failure_rolls_back_order_and_idempotency(self):
        number, key = f"HTTP-ROLLBACK-{uuid4().hex}", f"HTTP-ROLLBACK-IDEM-{uuid4().hex}"
        response = self.client.post(
            f"/v1/{DIVISION}/sales-orders",
            json=self._payload(number, str(uuid4())),
            headers={"Idempotency-Key": key},
        )
        self.assertEqual(response.status_code, 409, response.text)
        with connect_test_db(self.dsn, row_factory=dict_row) as conn:
            order_count = conn.execute(
                "SELECT count(*) AS n FROM alkes.sales_orders WHERE order_number=%s", (number,)
            ).fetchone()["n"]
            idem_count = conn.execute(
                """SELECT count(*) AS n FROM core.api_idempotency
                   WHERE idempotency_key=%s AND operation='sales-order:create'""",
                (key,),
            ).fetchone()["n"]
            self.assertEqual(order_count, 0)
            self.assertEqual(idem_count, 0)


if __name__ == "__main__":
    unittest.main()
