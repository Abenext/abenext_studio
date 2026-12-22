"""Redirects API: list, check an address while typing, create, save (compare-and-swap) and delete."""

import frappe
from frappe import _
from frappe.utils import cint, get_fullname

from abenext_studio.api._util import get_website_name, only_keys, parse
from abenext_studio.engine import redirects as engine
from abenext_studio.engine import routing
from abenext_studio.engine.public_runtime import live_info
from abenext_studio.engine.revisions import cas_save, lock_and_check
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import require_capability

FIELDS = ("from_path", "to_path", "status_code", "enabled")


def _payload(row, live: dict) -> dict:
	"""One redirect with its real state: live as shown, live with older details, waiting for a publish, or off."""
	published = live.get(row.from_path)
	if not row.enabled:
		state = "off_pending" if published else "off"
	elif (row.draft_rev or 0) == (row.published_rev or 0) and published:
		state = "live"
	else:
		state = "changed" if published else "new"
	return {
		"name": row.name,
		"from_path": row.from_path,
		"to_path": row.to_path,
		"status_code": str(row.status_code),
		"enabled": bool(row.enabled),
		"state": state,
		"draft_rev": row.draft_rev,
		"modified": str(row.modified),
		"modified_by_name": get_fullname(row.modified_by),
	}


def _live_redirects() -> dict:
	info = live_info()
	return {} if info.get("none") else info.get("redirects") or {}


@frappe.whitelist(methods=["GET"])
def list_redirects() -> list[dict]:
	require_capability("open_studio")
	website = get_website_name(required=False)
	if not website:
		return []
	live = _live_redirects()
	rows = frappe.get_list(
		"Studio Redirect",
		filters={"website": website},
		fields=["name", *FIELDS, "draft_rev", "published_rev", "modified", "modified_by"],
		order_by="from_path asc",
		limit_page_length=0,
	)
	return [_payload(r, live) for r in rows]


@frappe.whitelist(methods=["GET"])
def check_address(from_path: str, name: str | None = None) -> dict:
	"""Early feedback while typing the old address."""
	require_capability("open_studio")
	try:
		source = engine.check_source(from_path)
	except routing.RouteError as e:
		return {"ok": False, "message": str(e)}
	owner = routing.registered_owner(get_website_name(), source, "Studio Redirect", name)
	if owner:
		return {"ok": False, "message": _("{0} is already used by {1}.").format(source, owner)}
	return {"ok": True, "from_path": source, "message": None}


def _apply(doc, changes: dict):
	for key, value in changes.items():
		doc.set(key, cint(value) if key == "enabled" else value)


@frappe.whitelist(methods=["POST"])
@licensed
def create_redirect(from_path: str, to_path: str, status_code: str | int = "301") -> dict:
	require_capability("design")
	doc = frappe.get_doc(
		{
			"doctype": "Studio Redirect",
			"website": get_website_name(),
			"from_path": from_path,
			"to_path": to_path,
			"status_code": str(status_code),
			"enabled": 1,
		}
	).insert()
	return _payload(doc, _live_redirects())


@frappe.whitelist(methods=["POST"])
@licensed
def save_redirect(name: str, base_rev: int | None, changes) -> dict:
	require_capability("design")
	changes = only_keys(parse(changes, {}), FIELDS, _("A redirect"))
	doc = cas_save("Studio Redirect", name, base_rev, lambda d: _apply(d, changes))
	return _payload(doc, _live_redirects())


@frappe.whitelist(methods=["POST"])
@licensed
def delete_redirect(name: str, base_rev: int | None) -> dict:
	require_capability("design")
	lock_and_check("Studio Redirect", name, base_rev)
	frappe.delete_doc("Studio Redirect", name)
	return {"deleted": name}
