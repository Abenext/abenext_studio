import frappe
from frappe import _

from abenext_studio.licensing.licence import LicensedDocument

# Set only by the upload pipeline (engine/media.py); edits from Desk or the API can't change them.
PIPELINE_FIELDS = ("file", "mime", "width", "height", "bytes", "sha256", "original_name", "kind")
MAX_ALT = 250


class StudioAsset(LicensedDocument):
	def before_insert(self):
		if not self.flags.studio_pipeline:
			frappe.throw(_("Upload images through the Studio media library."))
		self.draft_rev = 1
		self.published_rev = 0
		if not self.website:
			self.website = frappe.db.get_value("Studio Website", {}, "name")

	def validate(self):
		self.title = (self.title or "").strip()[:140] or _("Image")
		self.alt = (self.alt or "").strip() or None
		if self.alt and len(self.alt) > MAX_ALT:
			frappe.throw(_("Alternative text can be at most {0} characters.").format(MAX_ALT))
		for field in ("focus_x", "focus_y"):
			value = self.get(field)
			if value is None or value == "":
				self.set(field, 50)
			elif not 0 <= int(value) <= 100:
				frappe.throw(_("The focus point is a percentage from 0 to 100."))
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if before and not self.flags.studio_pipeline:
			changed = [f for f in PIPELINE_FIELDS if (self.get(f) or None) != (before.get(f) or None)]
			if changed or [d.sha256 for d in self.derivatives] != [d.sha256 for d in before.derivatives]:
				frappe.throw(
					_("The image file can only be changed with Replace in the Studio media library.")
				)
			if self.status != before.status and not self.flags.studio_status_change:
				frappe.throw(_("Use Archive or Restore in the Studio media library to change the status."))

	def before_save(self):
		if not self.is_new():
			current = frappe.db.get_value(self.doctype, self.name, "draft_rev", for_update=True) or 0
			self.draft_rev = int(current) + 1

	def on_trash(self):
		from abenext_studio.engine import media

		if not frappe.flags.studio_deleting_website:
			refs = media.references(self.name)
			uses = []
			if refs["pages"]:
				uses.append(_("{0} page(s)").format(len(refs["pages"])))
			if refs["records"]:
				uses.append(_("{0} collection record(s)").format(len(refs["records"])))
			if refs["publications"]:
				uses.append(_("{0} retained publication(s)").format(len(refs["publications"])))
			if uses:
				frappe.throw(
					_(
						"This image is still used by {0}. Remove it from them first; publications keep it until retention removes them."
					).format(", ".join(uses)),
					title=_("Image in use"),
				)
		self.flags.studio_shas = [d.sha256 for d in self.derivatives]
		if self.file and frappe.db.exists("File", self.file):
			frappe.delete_doc("File", self.file, ignore_permissions=True, force=True)

	def after_delete(self):
		from abenext_studio.engine import media

		media.remove_unused_sizes(self.flags.studio_shas or [])
