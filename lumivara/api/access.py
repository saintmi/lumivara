"""Authenticated, permission-filtered actor context for Lumivara API clients.

The actor identity is always derived from the active Frappe session. Callers
may request a company context, but cannot supply or override an actor identity.
Company visibility is delegated to Frappe's permission engine and User
Permissions, so this API does not create a second authorization source.
"""

import frappe


@frappe.whitelist()
def get_actor_context(company=None):
    """Return the active actor and only companies visible to that actor."""
    actor = frappe.session.user
    if not actor or actor == "Guest":
        frappe.throw("Authentication required", frappe.PermissionError)

    # get_list applies the current user's read permissions and User Permissions.
    companies = frappe.get_list("Company", pluck="name")
    if company and company not in companies:
        frappe.throw("Company access denied", frappe.PermissionError)

    return {
        "actor": actor,
        "companies": companies,
        "selected_company": company or None,
    }
