"""Component library and animation presets for the Studio shell (architecture §15.6)."""

import frappe
from frappe import _

from abenext_studio.api._util import get_readable, parse
from abenext_studio.engine.ids import new_section_id
from abenext_studio.engine.registry import ENGINE_VERSION, NONE_PRESET, get_registry
from abenext_studio.engine.revisions import cas_save
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

CATEGORY_LABELS = {
	"site": "Header & footer", "hero": "Hero", "features": "Features", "cards": "Cards", "cta": "Call to action",
	"content": "Text & numbers", "media": "Media", "social-proof": "Social proof", "pricing": "Pricing",
	"faq": "Questions", "contact": "Contact", "layout": "Layout",
}  # fmt: skip


PAGE_ORDER = (
	"site",
	"hero",
	"features",
	"cards",
	"content",
	"media",
	"social-proof",
	"pricing",
	"faq",
	"contact",
	"cta",
	"layout",
)


def _page_order(comp):
	"""Roughly the order sections appear on a page: header first, footer last."""
	cat = comp.manifest["category"]
	if comp.id.endswith("footer"):
		return (len(PAGE_ORDER) + 1, comp.manifest["name"])
	return (PAGE_ORDER.index(cat) if cat in PAGE_ORDER else len(PAGE_ORDER), comp.manifest["name"])


def _summary(comp) -> dict:
	m = comp.manifest
	return {
		"id": comp.id,
		"version": comp.version,
		"name": m["name"],
		"category": m["category"],
		"category_label": CATEGORY_LABELS.get(m["category"], m["category"]),
		"description": m["description"],
		"tags": m.get("tags", []),
		"variants": m["variants"],
		"source": comp.app,
		"has_preview": bool(comp.preview),
		"preview_url": f"/studio-preview/thumb/{comp.id}" if comp.preview else None,
		"demo_url": f"/studio-preview/component/{comp.id}",
	}


@frappe.whitelist(methods=["GET"])
def list_components() -> dict:
	"""Installed components (newest major of each), grouped data for the library."""
	require_capability("open_studio")
	reg = get_registry()
	data = {
		"engine": ENGINE_VERSION,
		"components": [_summary(c) for c in sorted(reg.list_latest(), key=_page_order)],
		"categories": CATEGORY_LABELS,
	}
	if has_capability("administer"):
		data["problems"] = reg.problems
	return data


@frappe.whitelist(methods=["GET"])
def get_component_schema(component: str, version: str | None = None) -> dict:
	"""Everything an editor needs to build a section's settings form."""
	require_capability("open_studio")
	comp = get_registry().resolve(component, version)
	if not comp:
		raise frappe.DoesNotExistError(_("The component {0} isn't installed.").format(component))
	m = comp.manifest
	roles = {k: v.get("x-role") for k, v in comp.props_schema.get("properties", {}).items()}
	return {
		**_summary(comp),
		"props_schema": comp.props_schema,
		"style_schema": comp.style_schema,
		"roles": roles,
		"responsive": m.get("responsive", {}),
		"animations": {
			name: {
				"label": t.get("label") or name,
				"kind": t.get("kind", "element"),
				"allowed": t["allowed"],
				"default": t.get("default", NONE_PRESET),
			}
			for name, t in comp.targets.items()
		},
		"a11y": m.get("a11y", {}),
		"defaults": comp.default_section(),
	}


def _preset_summary(p) -> dict:
	m = p.manifest
	return {
		"id": p.id,
		"version": p.version,
		"name": m["name"],
		"description": m["description"],
		"category": m["category"],
		"targets": m["targets"],
		"loops": m["loops"],
		"reduced_motion": m["reduced_motion"],
		"options_schema": m["options_schema"],
		"defaults": p.default_options(),
		"source": p.app,
		"demo_url": f"/studio-preview/motion/{p.id}",
	}


@frappe.whitelist(methods=["GET"])
def list_presets() -> list[dict]:
	require_capability("open_studio")
	reg = get_registry()
	return [_preset_summary(reg.presets[k]) for k in sorted(reg.presets)]


@frappe.whitelist(methods=["POST"])
@licensed
def add_section(
	page: str, base_rev: int | None, component: str, variant: str | None = None, position: int | None = None
) -> dict:
	"""Add a component with its default content to a page (Designer). Compare-and-swap like save_page."""
	from abenext_studio.api.pages import page_payload

	require_capability("design")
	comp = get_registry().latest(component)
	if not comp:
		raise frappe.DoesNotExistError(_("The component {0} isn't installed.").format(component))
	get_readable("Studio Page", page)
	row = comp.default_section()
	if variant:
		if variant not in comp.variant_ids:
			frappe.throw(_("{0} has no layout called {1}.").format(comp.manifest["name"], variant))
		row["variant"] = variant
	row.update({"section_id": new_section_id(), "label": comp.manifest["name"], "visibility": "All"})
	for key in ("props", "style", "animation"):
		row[key] = frappe.as_json(row[key]) if row[key] else None

	def apply(doc):
		rows = [r.as_dict() for r in doc.sections]
		pos = len(rows) if position is None else max(0, min(int(position), len(rows)))
		keep = (
			"section_id",
			"label",
			"mode",
			"component",
			"component_version",
			"variant",
			"anchor",
			"visibility",
			"hidden",
			"props",
			"style",
			"animation",
			"responsive",
			"block",
			"origin_id",
		)
		rows = [{k: r.get(k) for k in keep} for r in rows]
		rows.insert(pos, row)
		doc.set("sections", [])
		for r in rows:
			doc.append("sections", r)

	doc = cas_save("Studio Page", page, base_rev, apply)
	return {"page": page_payload(doc), "section_id": row["section_id"]}


@frappe.whitelist(methods=["POST"])
def validate_section(component: str, props=None, style=None, animation=None, responsive=None) -> dict:
	"""Check settings without saving, so the editor can show problems field by field."""
	from abenext_studio.engine import schema as S
	from abenext_studio.engine.icons import icon_names
	from abenext_studio.engine.sections import check_animation, check_responsive

	require_capability("edit_content")
	comp = get_registry().latest(component)
	if not comp:
		raise frappe.DoesNotExistError(_("The component {0} isn't installed.").format(component))
	errors = S.validate(parse(props, {}), comp.props_schema, "props", icons=icon_names())
	errors += S.validate(parse(style, {}), comp.style_schema, "style")
	errors += check_animation(comp, parse(animation, {}))
	errors += check_responsive(comp, parse(responsive, {}))
	return {
		"valid": not errors,
		"errors": [{"path": e.partition(": ")[0], "message": e.partition(": ")[2]} for e in errors],
	}
