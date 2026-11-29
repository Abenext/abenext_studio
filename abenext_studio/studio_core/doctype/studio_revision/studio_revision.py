import frappe
from frappe import _
from frappe.model.document import Document


class StudioRevision(Document):
	def validate(self):
		if not self.is_new():
			frappe.throw(_("Revisions can't be changed."))
