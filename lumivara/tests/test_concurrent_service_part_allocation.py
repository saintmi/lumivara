# ruff: noqa: I001

import threading
import time
import unittest

import frappe
from frappe.utils import today


class TestConcurrentServicePartAllocation(unittest.TestCase):
    """Exercise the real allocation validator on two independent MariaDB connections."""

    company = "_Test Company"
    warehouse = "_Test Warehouse - _TC"
    customer = "_Test Customer"

    def setUp(self):
        self.site = frappe.local.site
        suffix = frappe.generate_hash(length=8)
        self.item = (
            frappe.get_doc(
                {
                    "doctype": "Item",
                    "item_code": f"P6-PART-{suffix}",
                    "item_name": f"P6 Part {suffix}",
                    "item_group": "_Test Item Group",
                    "stock_uom": "_Test UOM",
                    "is_stock_item": 1,
                    "valuation_rate": 100,
                }
            )
            .insert(ignore_permissions=True)
            .name
        )

        receipt = frappe.new_doc("Stock Entry")
        receipt.purpose = "Material Receipt"
        receipt.company = self.company
        receipt.append(
            "items",
            {
                "item_code": self.item,
                "t_warehouse": self.warehouse,
                "qty": 5,
                "basic_rate": 100,
                "conversion_factor": 1,
                "transfer_qty": 5,
                "cost_center": frappe.get_value("Company", self.company, "cost_center"),
                "expense_account": frappe.get_value(
                    "Company", self.company, "stock_adjustment_account"
                ),
            },
        )
        receipt.set_stock_entry_type()
        receipt.insert(ignore_permissions=True)
        receipt.submit()

        issue = frappe.new_doc("Stock Entry")
        issue.purpose = "Material Issue"
        issue.company = self.company
        issue.append(
            "items",
            {
                "item_code": self.item,
                "s_warehouse": self.warehouse,
                "qty": 5,
                "basic_rate": 100,
                "conversion_factor": 1,
                "transfer_qty": 5,
                "cost_center": frappe.get_value("Company", self.company, "cost_center"),
                "expense_account": frappe.get_value(
                    "Company", self.company, "stock_adjustment_account"
                ),
            },
        )
        issue.set_stock_entry_type()
        issue.insert(ignore_permissions=True)
        issue.submit()
        self.stock_entry = issue.name
        self.stock_entry_detail = issue.items[0].name

        equipment_item = frappe.get_doc(
            {
                "doctype": "Item",
                "item_code": f"P6-EQUIP-{suffix}",
                "item_name": f"P6 Equipment {suffix}",
                "item_group": "_Test Item Group",
                "stock_uom": "_Test UOM",
                "is_stock_item": 1,
                "has_serial_no": 1,
            }
        ).insert(ignore_permissions=True)
        serial = frappe.get_doc(
            {
                "doctype": "Serial No",
                "serial_no": f"P6-SN-{suffix}",
                "item_code": equipment_item.name,
                "company": self.company,
            }
        ).insert(ignore_permissions=True)
        equipment = frappe.get_doc(
            {
                "doctype": "Lumivara Equipment Registry",
                "serial_no": serial.name,
                "customer": self.customer,
                "installation_site": "P6 concurrency CI fixture",
                "commissioned_on": today(),
                "equipment_status": "In Service",
            }
        ).insert(ignore_permissions=True)
        self.equipment = equipment.name

        self.service_contract = (
            frappe.get_doc(
                {
                    "doctype": "Lumivara Service Contract",
                    "equipment": self.equipment,
                    "contract_reference": f"P6-PM-{suffix}",
                    "start_date": today(),
                    "end_date": frappe.utils.add_days(today(), 365),
                    "sla_response_hours": 24,
                    "coverage": "Parts and Labor",
                    "included_pm_visits": 1,
                    "contract_status": "Active",
                    "terms": "Synthetic P6 included-PM concurrency fixture",
                }
            )
            .insert(ignore_permissions=True)
            .name
        )
        self.pm_schedule = (
            frappe.get_doc(
                {
                    "doctype": "Lumivara PM Schedule",
                    "equipment": self.equipment,
                    "schedule_name": f"P6 PM {suffix}",
                    "frequency_days": 365,
                    "next_due_date": frappe.utils.add_days(today(), 365),
                    "is_active": 1,
                }
            )
            .insert(ignore_permissions=True)
            .name
        )

        self.visits = []
        for _ in range(2):
            visit = frappe.get_doc(
                {
                    "doctype": "Lumivara Equipment Service Visit",
                    "equipment": self.equipment,
                    "service_date": today(),
                    "service_type": "Inspection",
                    "result": "Completed",
                }
            ).insert(ignore_permissions=True)
            self.visits.append(visit.name)

        # Worker connections must see committed fixtures before racing.
        frappe.db.commit()

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()

    def _worker(
        self, visit_name, worker_id, first_locked, second_attempting, release_first, results
    ):
        frappe.init(site=self.site)
        frappe.connect()
        try:
            db = frappe.db
            original_sql = db.sql

            def controlled_sql(query, *args, **kwargs):
                is_lock = (
                    isinstance(query, str) and "tabStock Entry" in query and "FOR UPDATE" in query
                )
                if is_lock and worker_id == "second":
                    second_attempting.set()
                result = original_sql(query, *args, **kwargs)
                if is_lock and worker_id == "first":
                    first_locked.set()
                    if not release_first.wait(15):
                        raise TimeoutError("test did not release the first allocation lock")
                return result

            db.sql = controlled_sql
            doc = frappe.get_doc("Lumivara Equipment Service Visit", visit_name)
            doc.append(
                "service_parts",
                {
                    "stock_entry": self.stock_entry,
                    "stock_entry_detail": self.stock_entry_detail,
                    "item_code": self.item,
                    "warehouse": self.warehouse,
                    "qty": 4,
                },
            )
            try:
                doc.save(ignore_permissions=True)
                frappe.db.commit()
                results[worker_id] = "accepted"
            except Exception as exc:
                is_business_rejection = isinstance(exc, frappe.ValidationError)
                is_transient_deadlock = type(exc).__name__ == "QueryDeadlockError"
                if not (is_business_rejection or is_transient_deadlock):
                    raise
                frappe.db.rollback()
                if worker_id == "second":
                    # MariaDB may abort a contending transaction with either a
                    # deadlock or error 1020. Retry the complete document save in
                    # a fresh transaction; never continue using an aborted snapshot.
                    def retry_save(quantity, expect_rejection=False):
                        for attempt in range(4):
                            retry_doc = frappe.get_doc(
                                "Lumivara Equipment Service Visit", visit_name
                            )
                            retry_doc.append(
                                "service_parts",
                                {
                                    "stock_entry": self.stock_entry,
                                    "stock_entry_detail": self.stock_entry_detail,
                                    "item_code": self.item,
                                    "warehouse": self.warehouse,
                                    "qty": quantity,
                                },
                            )
                            try:
                                retry_doc.save(ignore_permissions=True)
                                frappe.db.commit()
                                if expect_rejection:
                                    raise AssertionError(
                                        "Over-limit allocation was accepted after retry"
                                    )
                                return
                            except frappe.ValidationError:
                                frappe.db.rollback()
                                if expect_rejection:
                                    return
                                raise
                            except Exception as retry_exc:
                                frappe.db.rollback()
                                if type(retry_exc).__name__ != "QueryDeadlockError" or attempt == 3:
                                    raise
                        raise AssertionError("Allocation retry loop exhausted")

                    # The first transaction has committed 4 units. A fresh
                    # over-limit request must be rejected, then 1 remaining unit
                    # must be accepted without exceeding the source quantity.
                    retry_save(4, expect_rejection=True)
                    retry_save(1)
                    results[worker_id] = "rejected-then-retried"
                else:
                    raise
        except Exception as exc:
            results[worker_id] = f"error:{type(exc).__name__}:{exc}"
            frappe.db.rollback()
        finally:
            frappe.destroy()

    def test_two_connections_serialize_allocation_and_allow_safe_retry(self):
        first_locked = threading.Event()
        second_attempting = threading.Event()
        release_first = threading.Event()
        results = {}

        first = threading.Thread(
            target=self._worker,
            args=(self.visits[0], "first", first_locked, second_attempting, release_first, results),
        )
        second = threading.Thread(
            target=self._worker,
            args=(
                self.visits[1],
                "second",
                first_locked,
                second_attempting,
                release_first,
                results,
            ),
        )
        first.start()
        self.assertTrue(
            first_locked.wait(15), "first connection did not acquire the Material Issue lock"
        )
        second.start()
        self.assertTrue(
            second_attempting.wait(15), "second connection did not attempt the same lock"
        )
        time.sleep(0.1)
        release_first.set()
        first.join(30)
        second.join(30)

        self.assertFalse(first.is_alive(), "first allocation worker did not finish")
        self.assertFalse(second.is_alive(), "second allocation worker did not finish")
        self.assertEqual(results.get("first"), "accepted", results)
        self.assertEqual(results.get("second"), "rejected-then-retried", results)

        allocations = frappe.get_all(
            "Lumivara Service Part Consumption",
            filters={"stock_entry_detail": self.stock_entry_detail},
            fields=["qty"],
            limit=0,
        )
        self.assertEqual(sum(row.qty for row in allocations), 5)

    def _pm_worker(
        self, visit_name, worker_id, first_locked, second_attempting, release_first, results
    ):
        frappe.init(site=self.site)
        frappe.connect()
        try:
            db = frappe.db
            original_sql = db.sql

            def controlled_sql(query, *args, **kwargs):
                is_contract_lock = (
                    isinstance(query, str)
                    and "tabLumivara Service Contract" in query
                    and "FOR UPDATE" in query
                )
                if is_contract_lock and worker_id == "second":
                    second_attempting.set()
                result = original_sql(query, *args, **kwargs)
                if is_contract_lock and worker_id == "first":
                    first_locked.set()
                    if not release_first.wait(15):
                        raise TimeoutError("test did not release the first PM allowance lock")
                return result

            db.sql = controlled_sql
            doc = frappe.get_doc("Lumivara Equipment Service Visit", visit_name)
            doc.service_type = "Preventive Maintenance"
            doc.pm_schedule = self.pm_schedule
            doc.service_contract = self.service_contract
            doc.pm_included = 1
            doc.result = "Completed"
            doc.next_due_date = frappe.utils.getdate(frappe.utils.add_days(today(), 365))
            try:
                doc.save(ignore_permissions=True)
                frappe.db.commit()
                results[worker_id] = "accepted"
            except Exception as exc:
                is_business_rejection = isinstance(exc, frappe.ValidationError)
                is_transient_deadlock = type(exc).__name__ == "QueryDeadlockError"
                if is_business_rejection:
                    frappe.db.rollback()
                    results[worker_id] = "rejected"
                elif is_transient_deadlock and worker_id == "second":
                    # MariaDB may abort the contending transaction while the
                    # contract/visit locks are being acquired. Roll back the
                    # entire transaction and retry the full save with a fresh
                    # document and transaction; never reuse an aborted snapshot.
                    frappe.db.rollback()
                    for attempt in range(4):
                        retry_doc = frappe.get_doc(
                            "Lumivara Equipment Service Visit", visit_name
                        )
                        retry_doc.service_type = "Preventive Maintenance"
                        retry_doc.pm_schedule = self.pm_schedule
                        retry_doc.service_contract = self.service_contract
                        retry_doc.pm_included = 1
                        retry_doc.result = "Completed"
                        retry_doc.next_due_date = frappe.utils.getdate(
                            frappe.utils.add_days(today(), 365)
                        )
                        try:
                            retry_doc.save(ignore_permissions=True)
                            frappe.db.commit()
                            raise AssertionError(
                                "Included PM over-allocation was accepted after retry"
                            )
                        except frappe.ValidationError:
                            frappe.db.rollback()
                            results[worker_id] = "rejected-after-retry"
                            break
                        except Exception as retry_exc:
                            frappe.db.rollback()
                            if (
                                type(retry_exc).__name__ != "QueryDeadlockError"
                                or attempt == 3
                            ):
                                raise
                    else:
                        raise AssertionError("Included PM allowance retry loop exhausted")
                else:
                    raise
        except Exception as exc:
            results[worker_id] = f"error:{type(exc).__name__}:{exc}"
            frappe.db.rollback()
        finally:
            frappe.destroy()

    def test_two_connections_cannot_exceed_included_pm_allowance(self):
        first_locked = threading.Event()
        second_attempting = threading.Event()
        release_first = threading.Event()
        results = {}

        first = threading.Thread(
            target=self._pm_worker,
            args=(self.visits[0], "first", first_locked, second_attempting, release_first, results),
        )
        second = threading.Thread(
            target=self._pm_worker,
            args=(
                self.visits[1],
                "second",
                first_locked,
                second_attempting,
                release_first,
                results,
            ),
        )
        first.start()
        self.assertTrue(first_locked.wait(15), "first connection did not lock the service contract")
        second.start()
        self.assertTrue(
            second_attempting.wait(15),
            "second connection did not attempt the same service-contract lock",
        )
        time.sleep(0.1)
        release_first.set()
        first.join(30)
        second.join(30)

        self.assertFalse(first.is_alive(), "first PM worker did not finish")
        self.assertFalse(second.is_alive(), "second PM worker did not finish")
        self.assertEqual(results.get("first"), "accepted", results)
        self.assertEqual(results.get("second"), "rejected-after-retry", results)

        included_visits = frappe.get_all(
            "Lumivara Equipment Service Visit",
            filters={
                "service_contract": self.service_contract,
                "service_type": "Preventive Maintenance",
                "pm_included": 1,
                "result": "Completed",
            },
            fields=["name"],
        )
        self.assertEqual(len(included_visits), 1)

    def test_multiple_source_locks_are_acquired_in_sorted_order(self):
        from unittest.mock import patch

        from lumivara.equipment_service.doctype.lumivara_equipment_service_visit.lumivara_equipment_service_visit import (
            LumivaraEquipmentServiceVisit,
        )

        names = ["MAT-ISSUE-Z", "MAT-ISSUE-A"]
        doc = frappe._dict(
            name="P6-LOCK-ORDER",
            service_parts=[
                frappe._dict(
                    stock_entry=name,
                    stock_entry_detail=f"ROW-{name}",
                    item_code=self.item,
                    warehouse=self.warehouse,
                    qty=1,
                )
                for name in names
            ],
            labor_hours=0,
            labor_rate=0,
            travel_cost=0,
        )
        stock_entry = frappe._dict(
            docstatus=1,
            purpose="Material Issue",
            items=[
                frappe._dict(
                    name=f"ROW-{name}",
                    item_code=self.item,
                    s_warehouse=self.warehouse,
                    qty=5,
                    basic_rate=100,
                )
                for name in names
            ],
        )
        lock_order = []

        def fake_sql(query, values=None, as_dict=False):
            if "tabStock Entry" in query:
                lock_order.append(values[0])
            return []

        with (
            patch("frappe.db.sql", side_effect=fake_sql),
            patch("frappe.get_doc", return_value=stock_entry),
        ):
            LumivaraEquipmentServiceVisit._validate_service_parts(doc)
        self.assertEqual(lock_order, sorted(names))


if __name__ == "__main__":
    unittest.main()
