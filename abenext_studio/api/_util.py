import html
import json

import frappe
from frappe import _


def plain(value):
	"""Text a visitor wrote, as they typed it. Frappe stores "<" and ">" as entities; Studio's screens always show
	text as text, so there it can be undone."""
	return html.unescape(value) if isinstance(value, str) else value


def get_website_name(required: bool = True) -> str | None:
	name = frappe.db.get_value("Studio Website", {}, "name")
	if not name and required:
		# frappe.throw, so the message reaches Studio's screens, not only the exception's type.
		frappe.throw(_("No Studio website exists on this site yet."), frappe.DoesNotExistError, title=_("No website yet"))
	return name


def parse(value, default=None):
	if value is None:
		return default
	if isinstance(value, str):
		try:
			return json.loads(value)
		except ValueError:
			frappe.throw(_("Invalid JSON in request."))
	return value


def only_keys(changes: dict, allowed: tuple, what: str) -> dict:
	if not isinstance(changes, dict):
		frappe.throw(_("Changes must be an object."))
	unknown = [k for k in changes if k not in allowed]
	if unknown:
		frappe.throw(_("{0} can't change: {1}.").format(what, ", ".join(unknown)))
	return changes


def get_readable(doctype: str, name: str):
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	return doc
