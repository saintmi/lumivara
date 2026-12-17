frappe.query_reports["Lumivara Recall Impact"] = {
	filters: [
		{
			fieldname: "batch_no",
			label: __("Batch"),
			fieldtype: "Link",
			options: "Batch",
		},
		{
			fieldname: "recall_case",
			label: __("Recall Case"),
			fieldtype: "Link",
			options: "Lumivara Recall Case",
		},
	],
};
