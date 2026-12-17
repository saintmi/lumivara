import frappe


@frappe.whitelist()
def get_app_status():
    """Return a non-sensitive status payload for authenticated users."""
    if frappe.session.user == "Guest":
        frappe.throw("Authentication required", frappe.PermissionError)

    return {
        "app": "lumivara",
        "version": frappe.get_attr("lumivara.__version__"),
        "site": frappe.local.site,
    }
