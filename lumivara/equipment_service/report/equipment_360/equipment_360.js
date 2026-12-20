frappe.query_reports["Equipment 360"] = {
    filters: [
        { fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
        { fieldname: "equipment_status", label: __("Equipment Status"), fieldtype: "Select", options: "\nPlanned\nInstalled\nIn Service\nUnder Repair\nRetired" },
        { fieldname: "installation_site", label: __("Installation Site"), fieldtype: "Data" },
        { fieldname: "due_only", label: __("Show Due / Overdue Only"), fieldtype: "Check", default: 0 },
    ],
};
