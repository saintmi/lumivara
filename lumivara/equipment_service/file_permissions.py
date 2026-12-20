# ruff: noqa: I001

import frappe
from frappe.core.doctype.file.file import File


class LumivaraFile(File):
    """Respect attachment-field permlevels when serving private files.

    Frappe's default File permission check verifies read access to the attached
    document, but does not account for the attached field's permlevel. That
    allows a user who can read a service record to download a private
    certificate or evidence attachment even when the field itself is hidden.
    """

    def is_downloadable(self):
        if not super().is_downloadable():
            return False

        if not self.is_private or not self.attached_to_field:
            return True

        if not self.attached_to_doctype or not self.attached_to_name:
            return True

        parent = frappe.get_lazy_doc(self.attached_to_doctype, self.attached_to_name)
        field = parent.meta.get_field(self.attached_to_field)
        if not field or not field.permlevel:
            return True

        accessible_levels = parent.meta.get_permlevel_access(
            permission_type="read",
            user=frappe.session.user,
        )
        return int(field.permlevel) in accessible_levels
