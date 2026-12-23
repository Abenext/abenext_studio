import frappe
from frappe import _

from abenext_studio.licensing.licence import LicensedDocument


class StudioFont(LicensedDocument):
	def validate(self):
		if not self.flags.studio_pipeline:
			frappe.throw(_("Add fonts on the Branding screen of Abenext Studio."))

	def on_trash(self):
		from abenext_studio.engine import own_fonts

		if not frappe.flags.studio_deleting_website and own_fonts.in_use(self.family):
			frappe.throw(_("The website uses {0}. Choose another font first and save the branding.").format(self.family))
		self.flags.studio_shas = [f.sha256 for f in self.files]

	def after_delete(self):
		from abenext_studio.engine import own_fonts

		own_fonts.remove_files(self.flags.studio_shas or [])
