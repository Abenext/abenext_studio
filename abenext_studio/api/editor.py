"""The visual editor: everything it needs to open a page, and rendering of unsaved changes.

Saving goes through api.pages.save_page, so the editor follows the same conflict, validation and role rules
as every other way of changing a page."""

import frappe
from frappe import _

from abenext_studio.api._util import get_readable, only_keys, parse
from abenext_studio.api.components import get_component_schema, list_presets
from abenext_studio.api.pages import SECTION_DISPLAY_KEYS, SECTION_FIELDS, get_preview_link, list_pages, page_payload
from abenext_studio.api.blocks import list_blocks
from abenext_studio.engine import canvas
from abenext_studio.engine import content as C
from abenext_studio.engine.registry import get_registry
from abenext_studio.licensing import licence
from abenext_studio.permissions import has_capability, require_capability

MAX_SECTIONS = 100
MAX_BYTES = 2_000_000


def schema_key(component: str, version: str | None) -> str:
	return f"{component}@{(version or '').split('.')[0]}"


@frappe.whitelist(methods=["GET"])
def open_page(name: str) -> dict:
	require_capability("open_studio")
	doc = get_readable("Studio Page", name)
	page = page_payload(doc)
	reg = get_registry()
	schemas = {}
	for s in page["sections"]:
		comp = reg.resolve(s["component"], s["component_version"])
		if comp:
			key = schema_key(comp.id, s["component_version"] or comp.version)
			schemas.setdefault(key, get_component_schema(comp.id, comp.version))
	shared = list_blocks()
	for b in shared:
		comp = reg.resolve(b["values"]["component"], b["values"]["component_version"])
		if comp:
			schemas.setdefault(schema_key(comp.id, comp.version), get_component_schema(comp.id, comp.version))
	collections = C.installed()
	records = []
	if doc.page_type == "Collection detail" and doc.content_type:
		ct = next((c for c in collections if c["key"] == doc.content_type), None)
		records = [{"name": r["name"], "title": r["title"]} for r in (C.list_records(ct) if ct else [])]
	anchors = canvas.anchors_by_page(doc.website)
	view_only = licence.is_read_only()
	return {
		"page": page,
		"canvas_url": get_preview_link(name)["url"] + "&editor=1",
		"schemas": schemas,
		"presets": list_presets(),
		"icons": canvas.icon_shapes(),
		"pages": [
			{**{k: p[k] for k in ("name", "title", "route", "status", "is_home")}, "anchors": anchors.get(p["name"], [])}
			for p in list_pages()
		],
		"collections": [{"key": c["key"], "label": c["label"]} for c in collections],
		"records": records,
		"blocks": shared,
		"can": {
			k: has_capability(k) and not view_only for k in ("edit_content", "design", "publish", "manage_media")
		},
	}


@frappe.whitelist(methods=["GET"])
def canvas_link(name: str) -> dict:
	"""A fresh address for the canvas (the signed link lasts a short time)."""
	return {"url": get_preview_link(name)["url"] + "&editor=1"}


@frappe.whitelist(methods=["POST"])
def render_draft(name: str, sections, known=None, record: str | None = None, only=None) -> dict:
	"""Render a page's unsaved sections and check their settings. Saves nothing."""
	require_capability("edit_content")
	if isinstance(sections, str) and len(sections) > MAX_BYTES:
		frappe.throw(_("This page is too large to show."))
	sections, known, only = parse(sections, []), parse(known, {}), parse(only)
	if only is not None and not isinstance(only, list):
		only = None
	if not isinstance(sections, list) or len(sections) > MAX_SECTIONS or not isinstance(known, dict):
		frappe.throw(_("sections must be a list of at most {0}.").format(MAX_SECTIONS))
	rows = []
	for raw in sections:
		if isinstance(raw, dict):
			raw = {k: v for k, v in raw.items() if k not in SECTION_DISPLAY_KEYS}
		rows.append(only_keys(raw, SECTION_FIELDS, _("A section")))
	return canvas.render_draft(get_readable("Studio Page", name), rows, known, record, only)
