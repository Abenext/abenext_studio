"""The visual editor's canvas: the real page, plus a small script that lets Studio select and update sections.

The canvas shows what the page renderer produces, so nothing is drawn twice. While someone edits, Studio
sends the page's unsaved sections to `render_draft`; the server renders them and returns the sections whose
output changed, and the canvas script swaps those in place. Nothing is saved by rendering.

The canvas document loads the styles and scripts of every installed component and animation, so a section
added while editing works without reloading the page.
"""

import hashlib
import json

import frappe

from abenext_studio.engine import blocks
from abenext_studio.engine.icons import icon_names
from abenext_studio.engine.registry import get_registry
from abenext_studio.engine.render import (
	RenderedPage,
	_js_json,
	_read_engine_file,
	_strip_js,
	assemble,
	join_sections,
	page_context,
	place_sections,
)
from abenext_studio.engine.sections import _obj, check_settings, page_names
from abenext_studio.studio_core.doctype.studio_page.studio_page import ANCHOR


def _digest(html: str) -> str:
	return hashlib.sha256(html.encode()).hexdigest()[:16]


def document(page, record: str | None = None) -> RenderedPage:
	"""The saved draft as an editable page."""
	reg = get_registry()
	ctx, title = page_context(page, record=record)
	rendered = place_sections(ctx, blocks.page_rows(page))
	for comp in reg.list_latest():
		ctx.used_components.setdefault(f"{comp.id}@{comp.major}", comp)
	ctx.used_presets.update(reg.presets)
	hashes = {r["section_id"]: _digest(r["html"]) for r in rendered}
	return assemble(
		ctx,
		join_sections(rendered),
		title=title,
		description=None,
		extra_css=_read_engine_file("runtime", "editor.css"),
		extra_js=script(hashes),
	)


def script(hashes: dict) -> str:
	"""The canvas script, which also takes an unsaved theme from the Branding screen."""
	return f"\nwindow.StudioEditorHashes={_js_json(hashes)};\n" + _strip_js(_read_engine_file("runtime", "editor.js"))


def check_rows(page, rows: list[dict]) -> dict:
	"""Problems per section: {section_id: [{path, message}]}, by the same rules as saving."""
	reg = get_registry()
	pages, icons = page_names(page.website, page.name), icon_names()
	problems, anchors = {}, {}
	for row in rows:
		found = []
		comp = reg.resolve(row.get("component"), row.get("component_version"))
		if comp:
			_clean, errors = check_settings(comp, row, pages, icons)
			for e in errors:
				path, _sep, message = e.partition(": ")
				found.append({"path": path, "message": message})
		anchor = (row.get("anchor") or "").strip().lower().lstrip("#")
		if anchor and not ANCHOR.match(anchor):
			found.append(
				{"path": "anchor", "message": "use lowercase letters, numbers and hyphens, starting with a letter."}
			)
		elif anchor and anchor in anchors:
			found.append({"path": "anchor", "message": "another section on this page already uses this name."})
		anchors.setdefault(anchor, row.get("section_id"))
		if found:
			problems[row.get("section_id")] = found
	return problems


def render_draft(page, rows: list[dict], known: dict, record: str | None = None, only=None) -> dict:
	"""Render unsaved sections (just those in `only`, when settings of a few sections are all that changed). A section with invalid settings isn't rendered, so the canvas keeps its last
	good state; html is also left out when the canvas already shows it (its digest is in `known`)."""
	rows = [{**r, **{k: _obj(r.get(k)) for k in ("props", "style", "animation", "responsive")}} for r in rows]
	problems = check_rows(page, rows)
	skip = set(problems)
	if only is not None:
		skip |= {r.get("section_id") for r in rows} - set(only)
	ctx, _title = page_context(page, record=record)
	out = []
	for r in place_sections(ctx, rows, skip=frozenset(skip)):
		item = {"id": r["section_id"], "place": r["place"]}
		if r["html"] is not None:
			item["hash"] = _digest(r["html"])
			if known.get(r["section_id"]) != item["hash"]:
				item["html"] = r["html"]
		out.append(item)
	return {"sections": out, "problems": problems}


def anchors_by_page(website: str) -> dict:
	rows = frappe.db.sql(
		"""select s.parent, s.anchor from `tabStudio Page Section` s join `tabStudio Page` p on p.name = s.parent
		where s.parenttype = 'Studio Page' and p.website = %s and ifnull(s.anchor, '') != '' order by s.idx""",
		website,
	)
	out: dict = {}
	for page, anchor in rows:
		out.setdefault(page, []).append(anchor)
	return out


def icon_shapes() -> dict:
	from abenext_studio.engine.icons import _icons

	return json.loads(json.dumps(_icons()))
