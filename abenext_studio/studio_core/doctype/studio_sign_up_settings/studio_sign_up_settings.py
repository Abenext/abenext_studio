import re

import frappe
from frappe import _
from frappe.model.document import Document

from abenext_studio.engine import signup
from abenext_studio.licensing.licence import DOMAIN


class StudioSignupSettings(Document):
	def onload(self):
		self.set_onload("desk", signup.is_desk())
		self.set_onload("problems", signup.problems(self))
		self.set_onload("spares", len(signup.spares()) if signup.is_desk() else 0)

	def validate(self):
		self.base_domain = (self.base_domain or "").strip().lower().strip(".")
		if self.base_domain and not DOMAIN.match(self.base_domain):
			frappe.throw(_("Write the domain only, for example sites.example.com."))
		for field in ("privacy_url", "terms_url"):
			if self.get(field) and not re.match(r"^https?://[^\s\"'<>]+$", self.get(field)):
				frappe.throw(_("{0} must start with https://").format(self.meta.get_label(field)))
		if (self.daily_limit or 0) < 1 or (self.per_person or 0) < 1:
			frappe.throw(_("The limits must be at least 1."))
