"""Menus API."""

import frappe
from frappe import _

from abenext_studio.api._util import get_readable, get_website_name, only_keys, parse
from abenext_studio.engine.revisions import cas_save
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import require_capability

ITEM_FIELDS = (
	"item_id",
	"label",
	"link_type",
	"page",
	"anchor",
	"url",
	"parent_item_id",
	"description",
	"badge_text",
	"icon",
	"opens_new_tab",
)


def menu_payload(doc) -> dict:
	return {
		"name": doc.name,
		"menu_name": doc.menu_name,
		"location": doc.location,
		"draft_rev": doc.draft_rev,
		"items": [{f: item.get(f) for f in ITEM_FIELDS} for item in doc.items],
	}


@frappe.whitelist(methods=["GET"])
def list_menus() -> list[dict]:
	require_capability("open_studio")
	website = get_website_name(required=False)
	if not website:
		return []
	names = frappe.get_list(
		"Studio Menu", filters={"website": website}, pluck="name", order_by="location asc, menu_name asc"
	)
	return [menu_payload(frappe.get_doc("Studio Menu", n)) for n in names]


@frappe.whitelist(methods=["GET"])
def menu_choices() -> dict:
	"""What a menu item can point to and show: pages with their link names, and icons."""
	from abenext_studio.api.pages import list_pages
	from abenext_studio.engine import canvas

	require_capability("open_studio")
	website = get_website_name(required=False)
	anchors = canvas.anchors_by_page(website) if website else {}
	return {
		"pages": [
			{**{k: p[k] for k in ("name", "title", "route", "status", "is_home")}, "anchors": anchors.get(p["name"], [])}
			for p in list_pages()
		],
		"icons": canvas.icon_shapes(),
	}


@frappe.whitelist(methods=["POST"])
@licensed
def save_menu(name: str, base_rev: int | None, items) -> dict:
	require_capability("design")
	items = parse(items, [])
	if not isinstance(items, list):
		frappe.throw(_("items must be a list."))

	def apply(doc):
		doc.set("items", [])
		for raw in items:
			doc.append("items", only_keys(raw, ITEM_FIELDS, _("A menu item")))

	return menu_payload(cas_save("Studio Menu", name, base_rev, apply))
