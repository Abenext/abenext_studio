"""The shared header and footer: read, save and start sharing (compare-and-swap like pages)."""

import json

import frappe
from frappe import _
from frappe.utils import get_fullname

from abenext_studio.api._util import get_readable, get_website_name, only_keys, parse
from abenext_studio.engine import blocks
from abenext_studio.engine.revisions import cas_save, create_revision, lock_and_check
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import require_capability


def _json(value) -> dict:
	return (json.loads(value) if isinstance(value, str) else value) or {}


def block_payload(row) -> dict:
	return {
		"name": row.get("name"),
		"title": row.get("title"),
		"area": row.get("area"),
		"draft_rev": row.get("draft_rev"),
		"modified": str(row.get("modified")),
		"modified_by_name": get_fullname(row.get("modified_by")),
		"pages": len(blocks.pages_using(row.get("name"))),
		"values": {
			f: _json(row.get(f)) if f in ("props", "style", "animation", "responsive") else row.get(f)
			for f in blocks.BLOCK_FIELDS
		},
	}


@frappe.whitelist(methods=["GET"])
def list_blocks() -> list[dict]:
	require_capability("open_studio")
	website = get_website_name(required=False)
	return [block_payload(b) for b in blocks.load(website).values()] if website else []


@frappe.whitelist(methods=["POST"])
@licensed
def save_block(name: str, base_rev: int | None, values) -> dict:
	require_capability("edit_content")
	values = only_keys(parse(values, {}), blocks.BLOCK_FIELDS, _("A shared block"))

	def apply(doc):
		for key, value in values.items():
			doc.set(key, json.dumps(value, sort_keys=True) if isinstance(value, dict) else value)

	return block_payload(cas_save("Studio Block", name, base_rev, apply))


def _own_section(page, section_id: str):
	row = next((s for s in page.sections if s.section_id == section_id), None)
	if not row:
		raise frappe.DoesNotExistError(_("That section isn't on this page any more."))
	area = blocks.area_of_row(row)
	if not area:
		frappe.throw(_("Only a header or a footer can be shared by all pages."))
	return row, area


def _others(page, area: str, row) -> list[dict]:
	"""What sharing `row` does to each other page: same settings already, different ones, or no header/footer."""
	out = []
	for name in frappe.get_all(
		"Studio Page", filters={"website": page.website, "name": ["!=", page.name]}, pluck="name", order_by="route asc"
	):
		doc = frappe.get_doc("Studio Page", name)
		edge = blocks.edge_row(doc.sections, area)
		state = "none" if not edge else ("same" if blocks.same_settings(edge, row) else "different")
		out.append({"name": name, "title": doc.title, "state": state, "doc": doc, "row": edge})
	return out


@frappe.whitelist(methods=["GET"])
def sharing_plan(page: str, section_id: str) -> dict:
	"""Before sharing: which pages would change."""
	require_capability("design")
	doc = get_readable("Studio Page", page)
	row, area = _own_section(doc, section_id)
	return {"area": area, "pages": [{k: o[k] for k in ("name", "title", "state")} for o in _others(doc, area, row)]}


@frappe.whitelist(methods=["POST"])
@licensed
def share_section(page: str, base_rev: int | None, section_id: str) -> dict:
	"""Make this page's header or footer the shared one, and use it on every page that has one.

	Pages without a header or footer (a landing page, say) stay as they are. Each changed page gets a saved
	version first, so its old header can be restored from Pages."""
	require_capability("design")
	lock_and_check("Studio Page", page, base_rev)
	doc = get_readable("Studio Page", page)
	row, area = _own_section(doc, section_id)
	if row.get("block") or frappe.db.exists("Studio Block", {"website": doc.website, "area": area}):
		frappe.throw(_("This website already has a shared {0}.").format(area.lower()))
	others = [o for o in _others(doc, area, row) if o["row"]]
	block = frappe.get_doc(
		{
			"doctype": "Studio Block",
			"website": doc.website,
			"title": _("Shared header") if area == "Header" else _("Shared footer"),
			"area": area,
			**{f: row.get(f) for f in blocks.BLOCK_FIELDS},
		}
	).insert()
	create_revision(block, "Created")
	for target, section in [(doc, row), *((o["doc"], o["row"]) for o in others)]:
		create_revision(target, "Manual")
		blocks.reference(section, block.name)
		target.save()
	return {"block": block.name, "area": area, "changed": len(others) + 1}
