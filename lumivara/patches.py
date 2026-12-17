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


def ensure_odoo_handoff_unique_constraint():
    """Enforce operational-event handoff idempotency at the database boundary."""
    if frappe.db.table_exists("Lumivara Odoo Handoff"):
        frappe.db.add_unique(
            "Lumivara Odoo Handoff",
            ["handoff_key"],
            "uniq_lumivara_odoo_handoff_key",
        )


def ensure_company_scope_is_complete():
    """Fail closed when legacy accounting records need explicit company assignment."""
    scoped_doctypes = (
        "Lumivara Odoo Ledger Reference",
        "Lumivara Odoo Handoff",
        "Lumivara Collection Followup",
        "Lumivara Tax Artifact Queue",
    )
    for doctype in scoped_doctypes:
        if not frappe.db.table_exists(doctype):
            continue
        unassigned = frappe.get_all(
            doctype,
            filters={"company": ["is", "not set"]},
            pluck="name",
            limit=20,
        )
        if unassigned:
            frappe.throw(
                frappe._(
                    "Migration blocked: assign a Company to existing {0} records before "
                    "continuing. First unassigned records: {1}"
                ).format(doctype, ", ".join(unassigned))
            )


def ensure_all_constraints():
    ensure_external_identifier_unique_constraint()
    ensure_odoo_ledger_reference_unique_constraint()
    ensure_odoo_handoff_unique_constraint()
    ensure_company_scope_is_complete()
