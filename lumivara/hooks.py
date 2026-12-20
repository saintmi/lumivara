app_name = "lumivara"
app_title = "Lumivara"
app_publisher = "Lumivara"
app_description = (
    "Distribution, inventory traceability and equipment lifecycle extensions for ERPNext."
)
app_email = "support@example.invalid"
app_license = "gpl-3.0-or-later"

override_doctype_class = {"File": "lumivara.equipment_service.file_permissions.LumivaraFile"}

after_migrate = "lumivara.patches.ensure_all_constraints"

scheduler_events = {
    "daily": [
        "lumivara.inventory_control.expiry_alert.generate_expiry_alerts",
        "lumivara.equipment_service.equipment_due_alert.generate_equipment_due_alerts",
    ],
}

doc_events = {
    "Delivery Note": {
        "before_submit": "lumivara.inventory_control.outbound_quality_guard.validate_outbound_batch_quality"
    },
    "Sales Invoice": {
        "before_submit": "lumivara.inventory_control.outbound_quality_guard.validate_outbound_batch_quality"
    },
    "Stock Entry": {
        "before_submit": "lumivara.inventory_control.outbound_quality_guard.validate_outbound_batch_quality"
    },
    "Stock Reconciliation": {
        "before_submit": "lumivara.inventory_control.reconciliation_quality_guard.validate_reconciliation_batch_quality"
    },
}
