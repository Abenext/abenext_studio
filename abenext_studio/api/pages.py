"""Pages API: list, read, create, save (compare-and-swap), delete and save versions."""

import json

import frappe
from frappe import _
from frappe.utils import get_fullname

from abenext_studio.api._util import get_readable, get_website_name, only_keys, parse
from abenext_studio.engine import blocks
from abenext_studio.engine.public_runtime import live_info
from abenext_studio.engine.revisions import cas_save, create_revision, lock_and_check
from abenext_studio.engine.routing import check_route, registered_owner, slugify
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import require_capability

PAGE_FIELDS = (
	"title",
	"route",
	"status",
	"seo_title",
	"seo_description",
	"canonical_override",
	"noindex",
	"sections",
)
SECTION_FIELDS = (
	"section_id", "label", "component", "component_version", "variant", "anchor",
	"visibility", "hidden", "props", "style", "animation", "responsive", "block",
)  # fmt: skip


# Returned by page_payload for display; ignored if a client sends them back.
SECTION_DISPLAY_KEYS = ("component_name", "available")


def _json(value):
	if value in (None, ""):
		return {}
	return json.loads(value) if isinstance(value, str) else value


def _component_name(reg, section) -> str:
	comp = reg.resolve(section["component"], section["component_version"])
	return comp.manifest["name"] if comp else section["component"]


def page_payload(doc, with_sections: bool = True) -> dict:
	home = frappe.db.get_value("Studio Website", doc.website, "home_page")
	data = {
		"name": doc.name,
		"title": doc.title,
		"route": doc.route,
		"status": doc.status,
		"page_type": doc.page_type,
		"is_home": doc.name == home,
		"seo_title": doc.seo_title,
		"seo_description": doc.seo_description,
		"canonical_override": doc.canonical_override,
		"noindex": bool(doc.noindex),
		"section_count": len(doc.sections),
		"draft_rev": doc.draft_rev,
		"published_rev": doc.published_rev,
		"modified": str(doc.modified),
		"modified_by": doc.modified_by,
		"modified_by_name": get_fullname(doc.modified_by),
	}
	if with_sections:
		from abenext_studio.engine.registry import get_registry

		reg = get_registry()
		data["sections"] = [
			{
				"section_id": s.section_id,
				"label": s.label,
				"component": s.component,
				"component_version": s.component_version,
				"variant": s.variant,
				"anchor": s.anchor,
				"visibility": s.visibility,
				"hidden": bool(s.hidden),
				"props": _json(s.props),
				"style": _json(s.style),
				"animation": _json(s.animation),
				"responsive": _json(s.responsive),
				"component_name": _component_name(reg, s),
				"block": s.block or None,
				"available": reg.resolve(s.component, s.component_version) is not None,
			}
			for s in map(frappe._dict, blocks.page_rows(doc))
		]
	return data


@frappe.whitelist(methods=["GET"])
def list_pages() -> list[dict]:
	require_capability("open_studio")
	website = get_website_name(required=False)
	if not website:
		return []
	home = frappe.db.get_value("Studio Website", website, "home_page")
	rows = frappe.get_list(
		"Studio Page",
		filters={"website": website},
		fields=["name", "title", "route", "status", "draft_rev", "published_rev", "modified", "modified_by"],
		order_by="route asc",
		limit_page_length=0,
	)
	counts = dict(
		frappe.db.sql(
			"""select parent, count(*) from `tabStudio Page Section` where parenttype = 'Studio Page' group by parent"""
		)
	)
	for r in rows:
		r["is_home"] = r["name"] == home
		r["section_count"] = counts.get(r["name"], 0)
		r["modified"] = str(r["modified"])
		r["modified_by_name"] = get_fullname(r["modified_by"])
	rows.sort(key=lambda r: (not r["is_home"], r["route"]))
	return rows


@frappe.whitelist(methods=["GET"])
def get_page(name: str) -> dict:
	require_capability("open_studio")
	return page_payload(get_readable("Studio Page", name))


@frappe.whitelist(methods=["GET"])
def check_page_route(route: str, name: str | None = None) -> dict:
	"""Early feedback while typing a route: format, reserved routes and routes already used."""
	require_capability("open_studio")
	try:
		normalized = check_route(route)
	except frappe.ValidationError as e:
		return {"ok": False, "route": route, "message": str(e)}
	website = get_website_name(required=False)
	owner = registered_owner(website, normalized, "Studio Page", name)
	if owner:
		return {
			"ok": False,
			"route": normalized,
			"message": _("{0} is already used by {1}.").format(normalized, owner),
		}
	return {"ok": True, "route": normalized, "message": None}


@frappe.whitelist(methods=["POST"])
@licensed
def create_page(title: str, route: str | None = None, status: str = "Draft") -> dict:
	require_capability("design")
	website = get_website_name()
	doc = frappe.get_doc(
		{
			"doctype": "Studio Page",
			"website": website,
			"title": (title or "").strip(),
			"route": route or "/" + slugify(title),
			"status": status if status in ("Draft", "Included", "Excluded") else "Draft",
			# a new page starts with the website's shared header and footer
			"sections": [
				{"label": b["title"], "component": b["component"], "block": b["name"], "visibility": "All"}
				for b in sorted(blocks.load(website).values(), key=lambda b: b["area"] != "Header")
			],
		}
	).insert()
	create_revision(doc, "Created")
	return page_payload(doc)


def _apply_sections(doc, sections):
	if not isinstance(sections, list):
		frappe.throw(_("sections must be a list."))
	existing = {s.section_id: s for s in doc.sections}
	doc.set("sections", [])
	for raw in sections:
		if isinstance(raw, dict):
			raw = {k: v for k, v in raw.items() if k not in SECTION_DISPLAY_KEYS}
		row = only_keys(raw, SECTION_FIELDS, _("A section"))
		prev = existing.get(row.get("section_id"))
		values = {}
		if prev:
			values = {f: prev.get(f) for f in SECTION_FIELDS}
			if row.get("component") and row["component"] != prev.component:
				# a different component starts from its own defaults, not the old one's settings
				for f in ("component_version", "variant", "props", "style", "animation", "responsive"):
					values[f] = None
		values.update(row)
		for f in ("props", "style", "animation", "responsive"):
			if isinstance(values.get(f), dict | list):
				values[f] = json.dumps(values[f], sort_keys=True)
		doc.append("sections", values)


@frappe.whitelist(methods=["POST"])
@licensed
def save_page(name: str, base_rev: int | None, changes) -> dict:
	"""Apply changes only if base_rev is the current draft revision; otherwise 409 with the latest state."""
	require_capability("edit_content")
	changes = only_keys(parse(changes, {}), PAGE_FIELDS, _("Page settings"))

	def apply(doc):
		for key, value in changes.items():
			if key == "sections":
				_apply_sections(doc, value)
			elif key == "noindex":
				doc.noindex = 1 if value else 0
			else:
				doc.set(key, value)

	old_route = frappe.db.get_value("Studio Page", name, "route")
	doc = cas_save("Studio Page", name, base_rev, apply)
	return {**page_payload(doc), "redirect_suggestion": _redirect_suggestion(old_route, doc.route)}


def _redirect_suggestion(old_route: str | None, new_route: str | None) -> dict | None:
	"""Offer a redirect when a published page's address is given up, so existing links keep working."""
	if not old_route or old_route in ("/", new_route):
		return None
	info = live_info()
	if info.get("none") or info["routing"] == "Off" or old_route not in info["routes"]:
		return None
	return {"from_path": old_route, "to_path": new_route}


@frappe.whitelist(methods=["POST"])
@licensed
def delete_page(name: str, base_rev: int | None) -> dict:
	require_capability("design")
	lock_and_check("Studio Page", name, base_rev)
	old_route = frappe.db.get_value("Studio Page", name, "route")
	frappe.delete_doc("Studio Page", name)
	return {"deleted": name, "redirect_suggestion": _redirect_suggestion(old_route, None)}


@frappe.whitelist(methods=["POST"])
@licensed
def save_version(name: str) -> dict:
	"""Save a named point the page can be restored to later."""
	require_capability("edit_content")
	doc = get_readable("Studio Page", name)
	doc.check_permission("write")
	return {"revision": create_revision(doc, "Manual"), "draft_rev": doc.draft_rev}


@frappe.whitelist(methods=["GET"])
def list_revisions(name: str) -> list[dict]:
	require_capability("open_studio")
	get_readable("Studio Page", name)
	rows = frappe.get_all(
		"Studio Revision",
		filters={"ref_doctype": "Studio Page", "ref_name": name},
		fields=["name", "draft_rev", "reason", "author", "creation", "size"],
		order_by="creation desc",
		limit_page_length=50,
	)
	for r in rows:
		r["author_name"] = get_fullname(r["author"])
		r["creation"] = str(r["creation"])
	return rows


@frappe.whitelist(methods=["GET"])
def get_preview_link(name: str) -> dict:
	"""A signed draft-preview link for this page, valid for the current user only (§15.5)."""
	from abenext_studio.engine import preview_tokens

	require_capability("open_studio")
	get_readable("Studio Page", name)
	token = preview_tokens.make("draft", name)
	return {"url": f"/studio-preview/page/{name}?t={token}", "expires_in": preview_tokens.ttl_seconds()}


RESTORE_FIELDS = ("title", "seo_title", "seo_description", "canonical_override", "noindex")


@frappe.whitelist(methods=["POST"])
@licensed
def restore_revision(name: str, revision: str, base_rev: int | None) -> dict:
	"""Copy a saved version back into the draft (§13.7). The live website is untouched until published.

	Restores the title, search settings and sections. The route and status stay as they are now, so a
	restore can't take a route another page has started using since."""
	require_capability("design")
	rev = frappe.get_doc("Studio Revision", revision)
	if rev.ref_doctype != "Studio Page" or rev.ref_name != name:
		frappe.throw(_("That version belongs to another page."))
	data = json.loads(rev.data or "{}")

	def apply(doc):
		create_revision(doc, "Pre-restore")
		for field in RESTORE_FIELDS:
			doc.set(field, data.get(field))
		doc.set("sections", [])
		for row in data.get("sections") or []:
			doc.append("sections", {k: row.get(k) for k in (*SECTION_FIELDS, "mode", "origin_id")})

	doc = cas_save("Studio Page", name, base_rev, apply)
	return page_payload(doc)
