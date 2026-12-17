import frappe


def ensure_external_identifier_unique_constraint():
    """Enforce exact source-system/external-ID uniqueness at the database boundary."""
    if frappe.db.table_exists("Lumivara External Identifier"):
        frappe.db.add_unique(
            "Lumivara External Identifier",
            ["external_key"],
            "uniq_lumivara_external_identifier_key",
        )


def ensure_odoo_ledger_reference_unique_constraint():
    """Enforce source-scoped Odoo document reference uniqueness."""
    if frappe.db.table_exists("Lumivara Odoo Ledger Reference"):
        frappe.db.add_unique(
            "Lumivara Odoo Ledger Reference",
            ["reference_key"],
            "uniq_lumivara_odoo_ledger_reference_key",
        )


def ensure_all_constraints():
    ensure_external_identifier_unique_constraint()
    ensure_odoo_ledger_reference_unique_constraint()
