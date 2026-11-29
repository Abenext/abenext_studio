import frappe
from frappe import _
from frappe.model.document import Document


class StudioRoute(Document):
	def validate(self):
		clash = frappe.db.get_value(
			"Studio Route",
			{"website": self.website, "route": self.route, "name": ["!=", self.name or ""]},
			"name",
		)
		if clash:
			frappe.throw(
				_("The route {0} is already registered on this website.").format(self.route),
				frappe.DuplicateEntryError,
			)
