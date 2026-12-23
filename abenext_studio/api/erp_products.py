"""Products from ERPNext: settings, choosing items, and keeping their texts up to date (engine/erp_products.py)."""

import frappe
from frappe import _
from frappe.utils import cint

from abenext_studio.api._util import only_keys, parse
from abenext_studio.engine import content
from abenext_studio.engine import erp_products as erp
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

SETTING_FIELDS = ("enabled", "company", "price_list", "warehouse", "show_price", "show_unit", "show_stock")
MAX_AT_ONCE = 20  # items; the screen sends more in several requests


@frappe.whitelist(methods=["GET"])
def get_state() -> dict:
	"""What the Content and Integrations screens need to know."""
	require_capability("open_studio")
	links = erp.links()
	return {
		"available": erp.available(),
		"settings": erp.settings(),
		"products": links,
		"collection": bool(content.get(erp.KEY)),
		"can_choose": has_capability("edit_content") and erp.available() and bool(frappe.has_permission("Item", "read")),
		"can_set": has_capability("manage_integrations"),
	}


@frappe.whitelist(methods=["GET"])
def get_choices() -> dict:
	"""Companies, selling price lists and warehouses for the settings."""
	require_capability("manage_integrations")
	erp.require_items_access()
	return {
		"companies": frappe.get_all("Company", pluck="name", order_by="name asc"),
		"price_lists": frappe.get_all("Price List", filters={"enabled": 1, "selling": 1}, fields=["name", "currency"], order_by="name asc"),
		"warehouses": frappe.get_all("Warehouse", filters={"disabled": 0}, fields=["name", "company", "is_group"], order_by="lft asc"),
	}


@frappe.whitelist(methods=["POST"])
@licensed
def save_settings(changes) -> dict:
	require_capability("manage_integrations")
	erp.require_items_access()
	changes = only_keys(parse(changes, {}), SETTING_FIELDS, _("ERPNext products"))
	doc = frappe.get_doc(erp.SETTINGS)
	doc.update({k: cint(v) if k == "enabled" or k.startswith("show_") else (v or None) for k, v in changes.items()})
	doc.save(ignore_permissions=True)
	return get_state()


@frappe.whitelist(methods=["GET"])
def search_items(term: str = "", group: str = "", start: int = 0) -> dict:
	require_capability("edit_content")
	erp.require_items_access()
	return {
		**erp.search(term or "", group or "", cint(start)),
		"groups": frappe.get_all("Item Group", pluck="name", order_by="lft asc") if not cint(start) else [],
	}


def _each(names, work) -> dict:
	"""Do one item after the other; one that fails doesn't stop the rest."""
	names = parse(names, [])
	if not isinstance(names, list) or not names:
		frappe.throw(_("Choose at least one."))
	if len(names) > MAX_AT_ONCE:
		frappe.throw(_("At most {0} at a time.").format(MAX_AT_ONCE))
	done, failed = [], []
	for name in names:
		frappe.db.savepoint("studio_erp_item")
		try:
			done.append((str(name), work(str(name))))
		except (frappe.ValidationError, frappe.PermissionError) as e:
			frappe.db.rollback(save_point="studio_erp_item")
			frappe.clear_last_message()
			failed.append({"name": str(name)[:140], "message": str(e)})
	frappe.message_log = []
	return {"done": done, "failed": failed}


@frappe.whitelist(methods=["POST"])
@licensed
def add_items(codes, approve: int | bool = 0) -> dict:
	"""Make products from items. Items that are already there are skipped."""
	require_capability("edit_content")
	erp.require_items_access()
	out = _each(codes, lambda code: erp.add(code, approve=bool(cint(approve))))
	return {
		"added": sum(1 for _code, r in out["done"] if r["product"]),
		"notes": [{"name": code, "message": r["note"]} for code, r in out["done"] if r["note"]],
		"failed": out["failed"],
	}


@frappe.whitelist(methods=["POST"])
@licensed
def refresh_products(names) -> dict:
	"""Bring in what changed in ERPNext, except texts someone changed in Studio."""
	require_capability("edit_content")
	erp.require_items_access()
	out = _each(names, erp.refresh)
	return {"changed": [{"name": n, "fields": fields} for n, fields in out["done"] if fields], "failed": out["failed"]}


@frappe.whitelist(methods=["GET"])
def describe(product: str) -> dict | None:
	require_capability("open_studio")
	if erp.available() and not frappe.has_permission("Item", "read"):
		code = erp.links().get(product)
		return {"item_code": code, "hidden": True} if code else None
	return erp.describe(product)


@frappe.whitelist(methods=["POST"])
@licensed
def disconnect(product: str) -> None:
	"""Keep the product, but without price, stock and updates from ERPNext."""
	require_capability("edit_content")
	ct = content.get(erp.KEY)
	frappe.has_permission(ct["doctype"], "write", product, throw=True)
	erp.forget(product)
