frappe.query_reports["Lumivara FEFO Pick List"] = {
	filters: [
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
			reqd: 1,
		},
		{
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
			reqd: 1,
		},
		{
			fieldname: "required_qty",
			label: __("Required Qty"),
			fieldtype: "Float",
		},
	],
};
