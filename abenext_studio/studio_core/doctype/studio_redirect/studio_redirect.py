import frappe
from frappe import _

from abenext_studio.engine import redirects, routing
from abenext_studio.engine.revisions import StudioDraftDocument


class StudioRedirect(StudioDraftDocument):
	def validate(self):
		if not frappe.db.exists("Studio Website", self.website):
			frappe.throw(_("Website {0} doesn't exist.").format(self.website))
		self.status_code = str(self.status_code or "301")
		if self.status_code not in redirects.STATUS_CODES:
			frappe.throw(_("Choose 301 (permanent) or 302 (temporary)."))
		domain = frappe.db.get_value("Studio Website", self.website, "primary_domain")
		try:
			self.from_path = redirects.check_source(self.from_path)
			self.to_path = redirects.check_target(self.to_path, domain)
		except routing.RouteError as e:
			frappe.throw(str(e), routing.RouteError, title=_("Redirect not saved"))
		if redirects.target_key(self.to_path) == self.from_path:
			frappe.throw(
				_("Both addresses are the same. Capitals, a trailing slash and .html don't make a difference."),
				title=_("Redirect not saved"),
			)
		if self.enabled:
			self.validate_address_free()
			self.validate_no_loop()

	def validate_address_free(self):
		owner = routing.registered_owner(self.website, self.from_path, self.doctype, self.name)
		if owner:
			frappe.throw(
				_("The address {0} is already used by {1}.").format(self.from_path, owner),
				frappe.DuplicateEntryError,
				title=_("Address already in use"),
			)

	def validate_no_loop(self):
		rows = [r for r in redirects.active_rows(self.website) if r["name"] != self.name]
		rows.append({"from_path": self.from_path, "to_path": self.to_path, "status_code": self.status_code})
		_map, loops = redirects.resolve(rows)
		if self.from_path in loops:
			frappe.throw(
				_("This redirect would lead back to {0} through another redirect.").format(self.from_path),
				title=_("Redirect not saved"),
			)

	def on_update(self):
		# A redirect that's switched off gives its address back, so a page can use it.
		if self.enabled:
			routing.register(self, self.from_path, "Redirect")
		else:
			routing.unregister(self)

	def on_trash(self):
		routing.unregister(self)
		super().on_trash()
