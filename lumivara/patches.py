import frappe


def ensure_external_identifier_unique_constraint():
    """Enforce source-system/external-ID uniqueness at the database boundary."""
    if frappe.db.table_exists("Lumivara External Identifier"):
        frappe.db.add_unique(
            "Lumivara External Identifier",
            ["source_system", "external_id"],
            "uniq_lumivara_external_identifier_source",
        )
