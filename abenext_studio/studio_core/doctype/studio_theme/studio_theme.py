import json
import re

import frappe
from frappe import _

from abenext_studio.engine.revisions import StudioDraftDocument
from abenext_studio.engine.theme import contrast_report, validate_tokens

_FAMILY = re.compile(r"^[A-Za-z0-9 \-]{1,80}$")


class StudioTheme(StudioDraftDocument):
	def validate(self):
		tokens = self.tokens
		if isinstance(tokens, str):
			try:
				tokens = json.loads(tokens or "null")
			except ValueError:
				frappe.throw(_("Tokens must be valid JSON."))
		validate_tokens(tokens)
		report = contrast_report(tokens)
		self.tokens = json.dumps(tokens, indent=1, sort_keys=True)
		self.contrast_report = json.dumps(report)
		self.contrast_ok = 1 if report["ok"] else 0
		for row in self.fonts:
			if not _FAMILY.match(row.family or ""):
				frappe.throw(
					_("Row {0}: font family names may only use letters, numbers, spaces and hyphens.").format(
						row.idx
					)
				)
			if row.weights and not re.match(r"^\d{3}(,\s*\d{3})*$", row.weights):
				frappe.throw(_("Row {0}: weights must look like 400,600,800.").format(row.idx))
		if not frappe.db.exists("Studio Website", self.website):
			frappe.throw(_("Website {0} doesn't exist.").format(self.website))

	def on_trash(self):
		if (
			not frappe.flags.studio_deleting_website
			and frappe.db.get_value("Studio Website", self.website, "theme") == self.name
		):
			frappe.throw(_("This theme is used by the website. Choose another theme first."))
		super().on_trash()
