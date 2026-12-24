import frappe
from frappe import _
from frappe.model.document import Document

from abenext_studio.engine import signup


class StudioSignup(Document):
	@frappe.whitelist()
	def approve(self):
		self._only_owner()
		signup.approve(self)

	@frappe.whitelist()
	def decline(self):
		self._only_owner()
		signup.decline(self)

	def _only_owner(self):
		frappe.only_for("System Manager")
		signup.require_desk()
		if self.status != "Waiting for approval":
			frappe.throw(_("This request isn't waiting for approval."))
