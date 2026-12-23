"""Who else is editing the same page, record, menu or branding. Nothing here is saved in the database."""

import frappe
from frappe import _

from abenext_studio.engine import presence
from abenext_studio.licensing import licence
from abenext_studio.permissions import has_capability, require_capability


@frappe.whitelist(methods=["POST"])
def beat(place: str, tab: str, spot: str | None = None, block: str | None = None) -> dict:
	"""Say where this screen is, and learn who else is there and whether a newer version was saved.

	People who can only look aren't shown to others: they can't get in anyone's way."""
	require_capability("open_studio")
	found = presence.resolve(place)
	if not found:
		raise frappe.DoesNotExistError(_("This was deleted."))
	doctype, name = found
	frappe.has_permission(doctype, "read", name, throw=True)
	if has_capability("edit_content") and not licence.is_read_only():
		presence.report(place, tab, spot, block)
	return {"people": presence.others(place, tab), **presence.revision(doctype, name)}


@frappe.whitelist(methods=["POST"])
def leave(tab: str) -> None:
	require_capability("open_studio")
	presence.leave(tab)


@frappe.whitelist(methods=["GET"])
def pages() -> dict:
	require_capability("open_studio")
	return presence.pages()
