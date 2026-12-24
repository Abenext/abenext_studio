import os
import re

import frappe
from frappe import _

from abenext_studio.engine import guard
from abenext_studio.engine.revisions import StudioDraftDocument

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DESIGN_FIELDS = ("theme", "home_page", "primary_domain", "organization_logo", "logo_on_dark", "favicon")
ANALYTICS_FIELDS = ("analytics_provider", "analytics_domain", "analytics_host", "analytics_id", "consent_text", "consent_page")
# Changed only by the publishing engine (SQL) or the Studio Administrator API, never by a document save.
SYSTEM_FIELDS = (
	"live_publication",
	"live_seq",
	"publish_fence",
	"publication_seq",
	"public_routing",
	"published_rev",
)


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
		if frappe.conf.get("studio_signup"):
			# a site made for one customer has nothing else to show: their address opens their website
			self.public_routing = "Studio pages and home page"

	def validate(self):
		self.slug = (self.slug or "").strip().lower()
		if not SLUG.match(self.slug or ""):
			frappe.throw(_("The slug may only contain lowercase letters, numbers and single hyphens."))
		for field, doctype in (("theme", "Studio Theme"), ("home_page", "Studio Page"), ("consent_page", "Studio Page")):
			value = self.get(field)
			if value and not self.is_new() and frappe.db.get_value(doctype, value, "website") != self.name:
				frappe.throw(_("{0} must belong to this website.").format(self.meta.get_label(field)))
		if self.home_page and frappe.db.get_value("Studio Page", self.home_page, "route") != "/":
			frappe.throw(_("The home page must use the route /."))
		if not self.is_new():
			before = self.get_doc_before_save()
			for field in SYSTEM_FIELDS:
				if before and guard._norm(self.get(field)) != guard._norm(before.get(field)):
					self.set(
						field, before.get(field)
					)  # silently keep: these come from publishing, not from forms
		self.validate_analytics()
		self.validate_robots()
		if not self.is_new() and guard.guard_active(self):
			changed = guard.changed_fields(self, DESIGN_FIELDS)
			if changed:
				guard.refuse(changed, _("the theme, logo, home page or domain"))

	def validate_analytics(self):
		"""Only a Studio Administrator turns analytics on or changes it (C6), and only valid settings are kept."""
		from abenext_studio.engine import analytics
		from abenext_studio.permissions import has_capability

		self.analytics_provider = self.analytics_provider or analytics.NONE
		before = None if self.is_new() else self.get_doc_before_save()
		changed = [
			f for f in ANALYTICS_FIELDS if guard._norm(self.get(f)) != guard._norm(before.get(f) if before else None)
		]
		if before is None:
			changed = [f for f in changed if self.get(f) and self.get(f) != analytics.NONE]
		if changed and not has_capability("administer"):
			frappe.throw(_("Only a Studio Administrator can change the analytics settings."), frappe.PermissionError)
		errors = analytics.validate(analytics.settings_of(self))
		if errors:
			frappe.throw("<br>".join(errors), title=_("Analytics settings"))

	def validate_robots(self):
		"""Only a Studio Administrator changes robots.txt: one line there can hide the website from search engines."""
		from abenext_studio.engine import robots
		from abenext_studio.permissions import has_capability

		self.robots_txt = robots.normalise(self.robots_txt) or None
		before = None if self.is_new() else self.get_doc_before_save()
		if guard._norm(self.robots_txt) == guard._norm(before.get("robots_txt") if before else None):
			return
		if not has_capability("administer"):
			frappe.throw(_("Only a Studio Administrator can change robots.txt."), frappe.PermissionError)
		errors = robots.validate(self.robots_txt or "")
		if errors:
			frappe.throw("<br>".join(frappe.utils.escape_html(e) for e in errors), title=_("robots.txt"))

	def after_insert(self):
		if self.flags.skip_scaffold:
			return
		from abenext_studio.engine.scaffold import scaffold_website

		scaffold_website(self)

	def on_trash(self):
		frappe.flags.studio_deleting_website = True
		pubs = frappe.get_all("Studio Publication", filters={"website": self.name}, pluck="name")
		if pubs:
			frappe.db.delete("Studio Publication Asset", {"publication": ["in", pubs]})
		frappe.db.delete("Studio Publication", {"website": self.name})
		frappe.db.delete("Studio Publish Log", {"website": self.name})
		links = frappe.get_all("Studio Review Link", filters={"website": self.name}, pluck="name")
		if links:
			frappe.db.delete("Studio Review Comment", {"review_link": ["in", links]})
			frappe.db.delete("Studio Review Link", {"website": self.name})
		from abenext_studio.engine.publish import publications_root
		from abenext_studio.engine.retention import _rmtree

		_rmtree(os.path.join(publications_root(), self.name))
		frappe.db.set_value("Studio Website", self.name, "live_publication", None, update_modified=False)
		for doctype in ("Studio Menu", "Studio Page", "Studio Block", "Studio Theme", "Studio Redirect", "Studio Route"):
			for name in frappe.get_all(doctype, filters={"website": self.name}, pluck="name"):
				frappe.delete_doc(doctype, name, ignore_permissions=True, force=True, delete_permanently=True)
		from abenext_studio.engine import content as collections

		for ct in collections.installed():
			frappe.db.delete(ct["doctype"], {"website": self.name})
		from abenext_studio.engine import erp_products

		erp_products.forget()
		for name in frappe.get_all("Studio Asset", filters={"website": self.name}, pluck="name"):
			frappe.delete_doc(
				"Studio Asset", name, ignore_permissions=True, force=True, delete_permanently=True
			)
		for name in frappe.get_all("Studio Font", pluck="name"):
			frappe.delete_doc("Studio Font", name, ignore_permissions=True, force=True, delete_permanently=True)
		frappe.flags.studio_deleting_website = False
		super().on_trash()

	def on_update(self):
		frappe.cache.delete_value("studio:overview")
