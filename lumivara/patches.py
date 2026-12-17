import frappe


def ensure_external_identifier_unique_constraint():
    """Enforce exact source-system/external-ID uniqueness at the database boundary."""
    if frappe.db.table_exists("Lumivara External Identifier"):
        frappe.db.add_unique(
            "Lumivara External Identifier",
            ["external_key"],
            "uniq_lumivara_external_identifier_key",
        )
