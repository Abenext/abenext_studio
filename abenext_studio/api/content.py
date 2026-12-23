"""Content API (architecture §11, §3.11 of the implementation matrix): collections and their records.

Collections are created only from the standard definitions (or by a Studio Administrator in Desk), so
the shell never sends a schema. Records are saved with a base revision, like pages, so two editors can't
overwrite each other.
"""

import json

import frappe
from frappe import _

from abenext_studio.api._util import get_website_name, parse
from abenext_studio.engine import content
from abenext_studio.engine.ids import new_section_id
from abenext_studio.engine.media import pick, preview_url
from abenext_studio.engine.registry import get_registry
from abenext_studio.engine.revisions import cas_save, create_revision
from abenext_studio.engine.routing import RouteError, check_detail_route
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

RECORD_STANDARD = ("title", "slug", "studio_status", "sort_order", "is_sample")


def _collection(key: str) -> dict:
	ct = content.get(key)
	if not ct:
		raise frappe.DoesNotExistError(_("The collection {0} isn't installed.").format(key))
	return ct


def _detail_page(key: str):
	return frappe.db.get_value(
		"Studio Page",
		{"page_type": "Collection detail", "content_type": key},
		["name", "title", "route", "status"],
		as_dict=True,
	)


def _image(name):
	if not name:
		return None
	row = frappe.db.get_value("Studio Asset", name, ["name", "title", "status", "alt"], as_dict=True)
	if not row:
		return {"name": name, "missing": True}
	sizes = frappe.get_all(
		"Studio Asset Derivative",
		filters={"parent": name, "parenttype": "Studio Asset"},
		fields=["width", "height"],
	)
	small = pick(sizes, 480)
	return {
		"name": row.name,
		"title": row.title,
		"status": row.status,
		"alt": row.alt or "",
		"thumb": preview_url(row.name, small["width"]) if small else None,
	}


def _record_payload(ct: dict, doc) -> dict:
	values = content.record_values(doc, ct["fields"])
	images = {
		f["fieldname"]: _image(values["values"].get(f["fieldname"]))
		for f in ct["fields"]
		if f["fieldtype"] == "Image"
	}
	pictures = {
		name: _image(name)
		for name in content.record_images(values["values"], [f for f in ct["fields"] if f["fieldtype"] == "List"])
	}
	return {
		**values,
		"published_rev": int(doc.get("published_rev") or 0),
		"modified": str(doc.get("modified")),
		"images": images,
		"pictures": pictures,
		"links": {
			f["fieldname"]: frappe.db.get_value(
				_collection(f["options"])["doctype"], values["values"].get(f["fieldname"]), "title"
			)
			for f in ct["fields"]
			if f["fieldtype"] == "Link" and values["values"].get(f["fieldname"])
		},
	}


@frappe.whitelist(methods=["GET"])
def get_collections() -> dict:
	require_capability("open_studio")
	installed = {}
	for ct in content.installed():
		counts = {s: frappe.db.count(ct["doctype"], {"studio_status": s}) for s in content.STATUSES}
		detail = _detail_page(ct["key"])
		installed[ct["key"]] = {
			"key": ct["key"],
			"label": ct["label"],
			"plural_label": ct["plural_label"],
			"description": ct["description"],
			"is_standard": ct["is_standard"],
			"doctype": ct["doctype"],
			"fields": [
				{**f, "list": content.list_schema(f["options"])[0]} if f["fieldtype"] == "List" else f
				for f in ct["fields"]
			],
			"counts": counts,
			"detail_page": detail,
		}
	standard = [
		{
			"key": k,
			"label": d["label"],
			"plural_label": d["plural_label"],
			"description": d.get("description"),
		}
		for k, d in content.standard_definitions().items()
		if k not in installed
	]
	from abenext_studio.engine.icons import icon_names

	return {
		"collections": list(installed.values()),
		"icons": sorted(icon_names()),
		"available_standard": standard,
		"can_install": has_capability("administer"),
		"can_edit": has_capability("edit_content"),
		"can_design": has_capability("design"),
	}


@frappe.whitelist(methods=["POST"])
@licensed
def install_standard_collections(keys=None) -> dict:
	require_capability("administer")
	keys = parse(keys, None)
	done = content.install_standard(keys)
	return {"installed": done, **get_collections()}


@frappe.whitelist(methods=["GET"])
def list_records(key: str, status: str = "all", search: str | None = None) -> dict:
	require_capability("open_studio")
	ct = _collection(key)
	frappe.has_permission(ct["doctype"], "read", throw=True)
	filters = {}
	if status in content.STATUSES:
		filters["studio_status"] = status
	or_filters = None
	if search:
		term = f"%{search.strip()[:80]}%"
		or_filters = [["title", "like", term], ["slug", "like", term]]
	names = frappe.get_all(
		ct["doctype"],
		filters=filters,
		or_filters=or_filters,
		pluck="name",
		order_by="sort_order asc, title asc",
		limit=500,
	)
	return {
		"collection": {k: ct[k] for k in ("key", "label", "plural_label", "fields")},
		"records": [_record_payload(ct, frappe.get_doc(ct["doctype"], n)) for n in names],
		"can_edit": has_capability("edit_content") and bool(frappe.has_permission(ct["doctype"], "write")),
		"can_delete": bool(frappe.has_permission(ct["doctype"], "delete")),
		"detail_page": _detail_page(key),
	}


def _apply(ct: dict, doc, values: dict):
	allowed = set(RECORD_STANDARD) | {f["fieldname"] for f in ct["fields"]}
	unknown = [k for k in values if k not in allowed]
	if unknown:
		frappe.throw(_("These fields don't exist in {0}: {1}.").format(ct["label"], ", ".join(unknown)))
	types = {f["fieldname"]: f for f in ct["fields"]}
	for key, value in values.items():
		f = types.get(key)
		if f and f["fieldtype"] == "Image" and value:
			status = frappe.db.get_value("Studio Asset", value, "status")
			if not status:
				frappe.throw(_("{0}: that image isn't in the media library.").format(f["label"]))
			if status == "Archived" and doc.get(key) != value:
				frappe.throw(_("{0}: that image is archived. Restore it first.").format(f["label"]))
		if f and f["fieldtype"] == "Link" and value:
			target = _collection(f["options"])
			if not frappe.db.exists(target["doctype"], value):
				frappe.throw(_("{0}: choose a record from {1}.").format(f["label"], target["plural_label"]))
		if key in ("is_sample",) or (f and f["fieldtype"] == "Check"):
			value = 1 if value else 0
		doc.set(key, value if value != "" else None)


@frappe.whitelist(methods=["POST"])
@licensed
def save_record(key: str, values, name: str | None = None, base_rev: int | None = None) -> dict:
	"""Create a record (no name) or update one with the base revision the editor loaded."""
	require_capability("edit_content")
	ct = _collection(key)
	values = parse(values, {})
	if not isinstance(values, dict):
		frappe.throw(_("values must be an object."))
	if name:
		doc = cas_save(ct["doctype"], name, base_rev, lambda d: _apply(ct, d, values))
	else:
		frappe.has_permission(ct["doctype"], "create", throw=True)
		doc = frappe.new_doc(ct["doctype"])
		doc.website = get_website_name(required=False)
		_apply(ct, doc, values)
		doc.insert()
		create_revision(doc, "Created")
	return _record_payload(ct, doc)


@frappe.whitelist(methods=["POST"])
@licensed
def delete_record(key: str, name: str) -> dict:
	require_capability("edit_content")
	ct = _collection(key)
	frappe.delete_doc(ct["doctype"], name)
	return {"deleted": name}


@frappe.whitelist(methods=["POST"])
@licensed
def create_detail_page(key: str, route: str | None = None) -> dict:
	"""A collection detail page: the home page's header and footer around a Record details section."""
	require_capability("design")
	ct = _collection(key)
	existing = _detail_page(key)
	if existing:
		frappe.throw(_("{0} already has a detail page: {1}.").format(ct["plural_label"], existing.title))
	website = frappe.get_doc("Studio Website", get_website_name())
	from abenext_studio.engine.routing import slugify

	route = route or f"/{slugify(ct['plural_label'])}/{{slug}}"
	try:
		route = check_detail_route(route)
	except RouteError as e:
		frappe.throw(str(e), title=_("Route not allowed"))
	reg = get_registry()
	sections = []
	chrome_after = []
	if website.home_page:
		home = frappe.get_doc("Studio Page", website.home_page)
		for s in home.sections:
			comp = reg.resolve(s.component, s.component_version)
			landmark = (comp.manifest.get("a11y") or {}).get("landmark") if comp else None
			row = {
				k: s.get(k)
				for k in (
					"label",
					"component",
					"component_version",
					"variant",
					"props",
					"style",
					"animation",
					"responsive",
					"visibility",
					"block",
				)
			}
			row["section_id"] = new_section_id()
			if landmark == "banner":
				sections.append(row)
			elif landmark == "contentinfo":
				chrome_after.append(row)
	detail = reg.latest("collection.product-detail" if key == "studio.product" else "collection.detail")
	if not detail:
		frappe.throw(_("The Record details component isn't installed."))
	row = detail.default_section()
	row["section_id"] = new_section_id()
	listing = frappe.db.get_value(
		"Studio Page", {"website": website.name, "route": route.rsplit("/", 1)[0]}, "name"
	)
	props = dict(row["props"])
	if listing:
		props["back"] = {"type": "page", "page": listing}
		props["back_label"] = _("All {0}").format(ct["plural_label"].lower())
	contact = frappe.db.get_value("Studio Page", {"website": website.name, "route": "/contact"}, "name")
	if props.get("cta"):
		if contact:
			props["cta"] = {**props["cta"], "target": {"type": "page", "page": contact}}
		else:
			del props["cta"]  # a button to nowhere couldn't be published
	row["props"] = json.dumps(props, sort_keys=True)
	for f in ("style", "animation"):
		row[f] = json.dumps(row.get(f) or {}, sort_keys=True) if row.get(f) else None
	sections.append(row)
	sections.extend(chrome_after)
	doc = frappe.get_doc(
		{
			"doctype": "Studio Page",
			"website": website.name,
			"title": _("{0} detail").format(ct["label"]),
			"route": route,
			"page_type": "Collection detail",
			"content_type": key,
			"status": "Draft",
			"sections": sections,
		}
	).insert()
	create_revision(doc, "Created")
	from abenext_studio.api.pages import page_payload

	return page_payload(doc)
