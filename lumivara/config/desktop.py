import frappe


def get_data():
    return [
        {
            "module_name": "Distribution",
            "type": "module",
            "label": frappe._("Distribution"),
            "icon": "octicon octicon-package",
        },
        {
            "module_name": "Procurement",
            "type": "module",
            "label": frappe._("Procurement"),
            "icon": "octicon octicon-inbox",
        },
        {
            "module_name": "Sales Operations",
            "type": "module",
            "label": frappe._("Sales Operations"),
            "icon": "octicon octicon-briefcase",
        },
        {
            "module_name": "Inventory Control",
            "type": "module",
            "label": frappe._("Inventory Control"),
            "icon": "octicon octicon-archive",
        },
        {
            "module_name": "Collections",
            "type": "module",
            "label": frappe._("Collections"),
            "icon": "octicon octicon-credit-card",
        },
        {
            "module_name": "Tax Operations",
            "type": "module",
            "label": frappe._("Tax Operations"),
            "icon": "octicon octicon-file",
        },
        {
            "module_name": "Equipment Service",
            "type": "module",
            "label": frappe._("Equipment Service"),
            "icon": "octicon octicon-tools",
        },
    ]
