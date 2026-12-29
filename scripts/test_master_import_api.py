from __future__ import annotations

import hashlib
import os

import psycopg
from psycopg.rows import dict_row

from api.imports import apply_validated_import, stage_csv_import
from api.index import app

required_import_routes = {
    ("GET", "/v1/{division}/imports"),
    ("GET", "/v1/{division}/imports/{batch_id}"),
    ("POST", "/v1/{division}/imports/preview"),
    ("POST", "/v1/{division}/imports/{batch_id}/apply"),
}
actual_import_routes = {
    (method, route.path) for route in app.routes for method in getattr(route, "methods", set())
}
assert required_import_routes <= actual_import_routes, (
    f"Missing master-import routes: {sorted(required_import_routes - actual_import_routes)}"
)


def import_csv(conn, division: str, entity: str, source: str) -> dict:
    content = source.encode("utf-8")
    staged = stage_csv_import(
        conn,
        division,
        "ci-division-admin",
        entity,
        f"{entity}.csv",
        content,
    )
    assert staged["status"] == "validated"
    assert staged["idempotent_replay"] is False
    assert staged["source_sha256"] == hashlib.sha256(content).hexdigest()
    replay = stage_csv_import(
        conn,
        division,
        "ci-division-admin",
        entity,
        f"{entity}.csv",
        content,
    )
    assert replay["idempotent_replay"] is True
    assert replay["batch_id"] == staged["batch_id"]
    return apply_validated_import(conn, division, "ci-division-admin", staged["batch_id"])


def main() -> None:
    with psycopg.connect(
        host=os.environ.get("PGHOST", "127.0.0.1"),
        port=int(os.environ.get("PGPORT", "5432")),
        dbname=os.environ.get("PGDATABASE", "lumivara_ci"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD", ""),
        row_factory=dict_row,
    ) as conn:
        try:
            conn.execute("SET ROLE lumivara_supplier_alkes_runtime")
            supplier = import_csv(
                conn,
                "supplier_alkes",
                "supplier",
                "supplier_code,legal_name\nSUP-CI,CI Supplier\nSUP-CI,\n,Missing code\n",
            )
            assert supplier["status"] == "completed_with_rejections"
            assert supplier["applied_rows"] == 1
            assert supplier["duplicate_rows"] == 1
            assert supplier["rejected_rows"] == 1

            customer = import_csv(
                conn,
                "supplier_alkes",
                "customer",
                "customer_code,legal_name,customer_type\nCUST-CI,CI Hospital,hospital\n",
            )
            assert customer["applied_rows"] == 1

            import_csv(
                conn,
                "supplier_alkes",
                "unit_of_measure",
                "code,name,precision\nEA-CI,Each,0\n",
            )
            import_csv(
                conn,
                "supplier_alkes",
                "product_category",
                "code,name\nCAT-CI,Consumables\n",
            )
            product = import_csv(
                conn,
                "supplier_alkes",
                "product",
                "sku,name,base_uom_code,category_code,requires_batch,requires_serial\n"
                "SKU-CI,Medical Mask,EA-CI,CAT-CI,true,false\n",
            )
            assert product["applied_rows"] == 1
            import_csv(
                conn,
                "supplier_alkes",
                "warehouse",
                "code,name,is_quarantine\nWH-CI,Main Warehouse,false\n",
            )
            assert (
                conn.execute("SELECT count(*) FROM integration.odoo_outbox").fetchone()["count"]
                == 0
            )
            # Odoo integration is retired: no outbox events are produced by master data import.
            assert (
                conn.execute("SELECT count(*) FROM alkes.inventory_ledger").fetchone()["count"] == 0
            )

            conn.execute("RESET ROLE")
            conn.execute("SET ROLE lumivara_cadas_runtime")
            import_csv(
                conn,
                "cadas",
                "student",
                "student_code,full_name,grade_level\nSTU-CI,CI Student,9\n",
            )
            import_csv(
                conn,
                "cadas",
                "tutor",
                "tutor_code,full_name,expertise,compensation_basis\n"
                "TUT-CI,CI Tutor,Mathematics;Science,per_session\n",
            )
            import_csv(
                conn,
                "cadas",
                "service",
                "service_code,name,subject_name,grade_level,default_price,billing_unit\n"
                "SRV-CI,Grade 9 Tutoring,Mathematics,9,500000,month\n",
            )
            group = import_csv(
                conn,
                "cadas",
                "class_group",
                "group_code,name,service_code,tutor_code,meeting_days,start_time,end_time,"
                "delivery_mode,capacity\n"
                'GRP-CI,Grade 9 Group,SRV-CI,TUT-CI,"1,3",17:00,18:00,hybrid,12\n',
            )
            assert group["applied_rows"] == 1
            assert (
                conn.execute("SELECT count(*) FROM cadas.student_enrollments").fetchone()["count"]
                == 0
            )
            assert (
                conn.execute("SELECT count(*) FROM cadas.session_attendance").fetchone()["count"]
                == 0
            )
            conn.rollback()
        except Exception:
            conn.rollback()
            raise
    print("Master-data API import integration: PASS (Alkes, CADAS, replay, dedupe, Odoo outbox)")


if __name__ == "__main__":
    main()
