"""Server-side split between content and design changes (D13; Content vs Designer mode).

Content Editors may change words, images and business details. Only people with the `design`
capability may change structure, layout, style, motion, routes or publishing state. This is enforced
in the DocType controllers, so it applies to Desk, the REST API and Studio alike.
"""

import json

import frappe
from frappe import _

from abenext_studio.permissions import has_capability


def guard_active(doc) -> bool:
	if doc.flags.ignore_studio_guard:
		return False
	if frappe.flags.in_install or frappe.flags.in_migrate or frappe.flags.in_patch:
		return False
	return not has_capability("design")


def _norm(value):
	if isinstance(value, str) and value.strip()[:1] in "[{":
		try:
			return json.loads(value)
		except ValueError:
			return value
	if value in (None, ""):
		return None
	if isinstance(value, int | float) and not isinstance(value, bool):
		return float(value)
	return value


def changed_fields(doc, fields) -> list[str]:
	before = doc.get_doc_before_save()
	if not before:
		return []
	return [f for f in fields if _norm(doc.get(f)) != _norm(before.get(f))]


def refuse(fields: list[str], what: str):
	raise frappe.PermissionError(
		_(
			"Changing {0} needs the Website Designer role. You can still edit content such as text and search settings. ({1})"
		).format(what, ", ".join(fields))
	)
