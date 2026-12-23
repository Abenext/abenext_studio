import frappe
from frappe import _
from frappe.model.document import Document


class StudioLicence(Document):
	def validate(self):
		frappe.throw(_("The licence changes only on Studio's licence page."), frappe.PermissionError)
