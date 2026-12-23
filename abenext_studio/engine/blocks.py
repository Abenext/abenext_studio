"""The website's shared header and footer (Studio Block).

A page section either holds its own settings or points to a block. A pointing section keeps its place, link
name and visibility on the page; everything else comes from the block, so one edit changes every page.
`resolve` fills the block's settings in, and everything that renders, checks or publishes works on resolved rows.
"""

import json

import frappe

from abenext_studio.engine.registry import get_registry

BLOCK_FIELDS = ("component", "component_version", "variant", "props", "style", "animation", "responsive")
AREAS = {"banner": "Header", "contentinfo": "Footer"}


def area_of(comp) -> str | None:
	return AREAS.get((comp.manifest.get("a11y") or {}).get("landmark")) if comp else None


def area_of_row(row) -> str | None:
	return area_of(get_registry().resolve(row.get("component"), row.get("component_version")))


def load(website: str) -> dict:
	"""{name: values} of the website's blocks."""
	if not frappe.db.table_exists("Studio Block"):  # code updated, `upgrade.run` not run yet
		return {}
	rows = frappe.get_all(
		"Studio Block",
		filters={"website": website},
		fields=["name", "title", "area", "draft_rev", "modified", "modified_by", *BLOCK_FIELDS],
		order_by="creation asc",
	)
	return {r["name"]: r for r in rows}


def resolve(rows, blocks: dict) -> list[dict]:
	"""Rows with the settings of the blocks they point to."""
	out = []
	for row in rows:
		row = dict(row)
		block = blocks.get(row.get("block"))
		if block:
			row.update({f: block[f] for f in BLOCK_FIELDS})
		out.append(row)
	return out


def page_rows(page) -> list[dict]:
	return resolve([s.as_dict() for s in page.sections], load(page.website))


def pages_using(block: str) -> list[str]:
	return frappe.get_all(
		"Studio Page Section", filters={"block": block, "parenttype": "Studio Page"}, pluck="parent", distinct=True
	)


def edge_row(rows, area: str):
	"""The header at the top or the footer at the bottom of a page, or None."""
	for row in rows if area == "Header" else reversed(rows):
		return row if area_of_row(row) == area else None
	return None


def _norm(value):
	if isinstance(value, str):
		value = value.strip()
		if value[:1] in ("{", "["):
			value = json.loads(value)
	return value or None


def same_settings(a, b) -> bool:
	return all(_norm(a.get(f)) == _norm(b.get(f)) for f in BLOCK_FIELDS if f != "component_version")


def reference(row, block: str) -> None:
	"""Point a page's section at a block. The page's save clears the settings it no longer needs."""
	row.block = block
