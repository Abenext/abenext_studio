import re

import frappe
from frappe import _

from abenext_studio.engine import guard
from abenext_studio.engine.revisions import StudioDraftDocument

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DESIGN_FIELDS = ("theme", "home_page", "primary_domain")


class StudioWebsite(StudioDraftDocument):
	def before_insert(self):
		super().before_insert()
		existing = frappe.get_all("Studio Website", pluck="name", limit=1)
		if existing:
			frappe.throw(
				_(
					"This site already has a Studio website ({0}). Each Frappe site has one website (D6)."
				).format(existing[0]),
				frappe.DuplicateEntryError,
			)

	def validate(self):
		self.slug = (self.slug or "").strip().lower()
		if not SLUG.match(self.slug or ""):
			frappe.throw(_("The slug may only contain lowercase letters, numbers and single hyphens."))
		for field, doctype in (("theme", "Studio Theme"), ("home_page", "Studio Page")):
			value = self.get(field)
			if value and not self.is_new() and frappe.db.get_value(doctype, value, "website") != self.name:
				frappe.throw(_("{0} must belong to this website.").format(self.meta.get_label(field)))
		if self.home_page and frappe.db.get_value("Studio Page", self.home_page, "route") != "/":
			frappe.throw(_("The home page must use the route /."))
		if not self.is_new() and guard.guard_active(self):
			changed = guard.changed_fields(self, DESIGN_FIELDS)
			if changed:
				guard.refuse(changed, _("the theme, home page or domain"))

	def after_insert(self):
		if self.flags.skip_scaffold:
			return
		from abenext_studio.engine.scaffold import scaffold_website

		scaffold_website(self)

	def on_trash(self):
		frappe.flags.studio_deleting_website = True
		for doctype in ("Studio Menu", "Studio Page", "Studio Theme", "Studio Route"):
			for name in frappe.get_all(doctype, filters={"website": self.name}, pluck="name"):
				frappe.delete_doc(doctype, name, ignore_permissions=True, force=True, delete_permanently=True)
		frappe.flags.studio_deleting_website = False
		super().on_trash()

	def on_update(self):
		frappe.cache.delete_value("studio:overview")
