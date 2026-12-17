app_name = "lumivara"
app_title = "Lumivara"
app_publisher = "Lumivara"
app_description = (
    "Distribution, inventory traceability and equipment lifecycle extensions for ERPNext."
)
app_email = "support@example.invalid"
app_license = "gpl-3.0-or-later"

after_migrate = "lumivara.patches.ensure_external_identifier_unique_constraint"
