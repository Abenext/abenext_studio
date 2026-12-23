import ipaddress

import frappe
from frappe import _

from abenext_studio.licensing.licence import LicensedDocument

# Allowed values. An empty value means the default.
LIMITS = {
	"max_revisions_per_document": {"min": 10, "max": 500, "default": 50},
	"revision_checkpoint_minutes": {"min": 1, "max": 240, "default": 10},
	"preview_token_ttl_minutes": {"min": 5, "max": 1440, "default": 15},
	"media_max_upload_mb": {"min": 1, "max": 50, "default": 15},
	"media_quota_mb": {"min": 0, "max": 1_000_000, "default": 2048},
}
MAX_RECIPIENTS = 5


class StudioSettings(LicensedDocument):
	def validate(self):
		for field, limit in LIMITS.items():
			label = _(self.meta.get_label(field))
			value = self.get(field)
			if value in (None, ""):
				self.set(field, limit["default"])
				continue
			try:
				value = int(str(value).strip())
			except ValueError:
				frappe.throw(_("{0} must be a whole number.").format(label))
			if not limit["min"] <= value <= limit["max"]:
				frappe.throw(_("{0} must be between {1} and {2}.").format(label, limit["min"], limit["max"]))
			self.set(field, value)
		self.server_addresses = "\n".join(self.clean_addresses()) or None
		self.enquiry_recipients = ", ".join(self.clean_recipients()) or None

	def clean_addresses(self) -> list[str]:
		out = []
		for line in (self.server_addresses or "").replace(",", "\n").split("\n"):
			if not line.strip():
				continue
			try:
				address = str(ipaddress.ip_address(line.strip()))
			except ValueError:
				frappe.throw(_("{0} isn't an IP address.").format(frappe.utils.escape_html(line.strip())))
			if address not in out:
				out.append(address)
		return out

	def clean_recipients(self) -> list[str]:
		out = []
		for part in (self.enquiry_recipients or "").replace("\n", ",").replace(";", ",").split(","):
			email = part.strip().lower()
			if not email:
				continue
			if frappe.utils.validate_email_address(email) != email:
				frappe.throw(_("{0} isn't an email address.").format(frappe.utils.escape_html(part.strip())))
			if email not in out:
				out.append(email)
		if len(out) > MAX_RECIPIENTS:
			frappe.throw(_("Send enquiries to at most {0} addresses.").format(MAX_RECIPIENTS))
		return out
