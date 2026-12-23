"""Version history of everything a website is made of (architecture §13.6, §13.7).

Every kind of draft keeps versions (Studio Revision). This module lists them, says in plain words how a version
differs from the draft as it is now, and puts one back into the draft. The live website never changes here.

A restore brings back what people edit: words, sections, colours, menu items, business details. What a document
*is* on the site today stays: a page's address and status, a record's address and status, the website's domain,
analytics and robots.txt. Things that no longer exist are left out, and the caller is told which.
"""

import json

import frappe
from frappe import _
from frappe.utils import get_fullname

from abenext_studio.engine import blocks
from abenext_studio.engine import content as collections
from abenext_studio.engine.registry import get_registry
from abenext_studio.engine.revisions import cas_save, create_revision

TYPES = {
	"Studio Page": {"group": "Pages", "label": "title"},
	"Studio Block": {"group": "Header and footer", "label": "title"},
	"Studio Menu": {"group": "Menus", "label": "menu_name"},
	"Studio Theme": {"group": "Design", "label": "theme_name"},
	"Studio Website": {"group": "Website", "label": "website_name"},
}
PAGE_FIELDS = ("title", "seo_title", "seo_description", "canonical_override", "noindex")
SECTION_FIELDS = (
	"section_id", "label", "mode", "block", "component", "component_version", "variant", "anchor", "visibility",
	"hidden", "props", "style", "animation", "responsive", "origin_id",
)  # fmt: skip
MENU_ITEM_FIELDS = (
	"item_id", "label", "link_type", "page", "anchor", "url", "parent_item_id", "description", "badge_text", "icon",
	"opens_new_tab",
)  # fmt: skip
WEBSITE_FIELDS = (
	"website_name", "company_name", "tagline", "country", "contact_email", "contact_phone", "whatsapp", "address",
	"language", "title_suffix", "organization_logo", "logo_on_dark", "favicon",
)  # fmt: skip
MAX_CHANGES = 200
MAX_TEXT = 160


def collection_of(doctype: str) -> dict | None:
	return next((c for c in collections.installed() if c["doctype"] == doctype), None)


def is_versioned(doctype: str) -> bool:
	return doctype in TYPES or collection_of(doctype) is not None


# ---------------------------------------------------------------- listing


def documents(website: str) -> list[dict]:
	"""Everything with versions the user may read, most recently changed first within each group."""
	counts = dict(
		frappe.db.sql("select concat(ref_doctype, ':', ref_name), count(*) from `tabStudio Revision` group by 1")
	)
	out = []

	def add(doctype, group, label_field):
		filters = {"name": website} if doctype == "Studio Website" else {"website": website}
		for r in frappe.get_list(
			doctype,
			filters=filters,
			fields=["name", label_field, "modified", "modified_by", "draft_rev", "published_rev"],
			order_by="modified desc",
			limit_page_length=0,
		):
			out.append(
				{
					"doctype": doctype,
					"name": r.name,
					"group": _(group),
					"label": _("Business details") if doctype == "Studio Website" else r.get(label_field),
					"modified": str(r.modified),
					"modified_by_name": get_fullname(r.modified_by),
					"versions": counts.get(f"{doctype}:{r.name}", 0),
					"unpublished": (r.draft_rev or 0) != (r.published_rev or 0),
				}
			)

	for doctype, spec in TYPES.items():
		if frappe.has_permission(doctype, "read"):
			add(doctype, spec["group"], spec["label"])
	for ct in collections.installed():
		if frappe.has_permission(ct["doctype"], "read"):
			add(ct["doctype"], ct["plural_label"], "title")
	return out


def _published_in(website: str, doctype: str, name: str) -> dict:
	"""{draft revision: first publication number that contained it}."""
	key = f"{doctype}:{name}"
	out = {}
	for p in frappe.get_all(
		"Studio Publication",
		filters={"website": website, "status": ["in", ("Live", "Superseded")]},
		fields=["seq", "captured_revs"],
		order_by="seq asc",
	):
		rev = json.loads(p.captured_revs or "{}").get(key)
		if rev is not None:
			out.setdefault(int(rev), p.seq)
	return out


def versions(website: str, doctype: str, name: str, limit: int = 200) -> list[dict]:
	published = _published_in(website, doctype, name)
	rows = frappe.get_all(
		"Studio Revision",
		filters={"ref_doctype": doctype, "ref_name": name},
		fields=["name", "draft_rev", "reason", "author", "creation"],
		order_by="creation desc, draft_rev desc",
		limit_page_length=limit,
	)
	return [
		{
			**r,
			"creation": str(r.creation),
			"author_name": get_fullname(r.author),
			"published_in": published.get(int(r.draft_rev or 0)),
		}
		for r in rows
	]


# ---------------------------------------------------------------- comparing


def _obj(value):
	if isinstance(value, str) and value.strip()[:1] in ("{", "["):
		try:
			return json.loads(value)
		except ValueError:
			return value
	return value


def _same(a, b) -> bool:
	empty = (None, "", 0, False)
	a, b = _obj(a), _obj(b)
	return a == b or (not a and not b and (a in empty or a in ({}, [])) and (b in empty or b in ({}, [])))


class _Text:
	"""Values as people read them: page titles instead of record names, picture titles instead of ids."""

	def __init__(self):
		self.titles = {}

	def title(self, doctype, name):
		key = (doctype, name)
		if key not in self.titles:
			field = {"Studio Page": "title", "Studio Asset": "title"}.get(doctype)
			self.titles[key] = (frappe.db.get_value(doctype, name, field) if field else None) or _("(deleted)")
		return self.titles[key]

	def __call__(self, value) -> str:
		value = _obj(value)
		if value in (None, "", [], {}):
			return ""
		if value is True:
			return _("On")
		if value is False:
			return _("Off")
		if isinstance(value, dict):
			if value.get("type") == "page" and value.get("page"):
				return self.title("Studio Page", value["page"]) + (f" #{value['anchor']}" if value.get("anchor") else "")
			if value.get("asset"):
				return self.title("Studio Asset", value["asset"])
			for key in ("url", "label", "title", "heading", "name", "text", "preset", "src"):
				if isinstance(value.get(key), str) and value[key]:
					return self.clip(value[key])
			return _("{0} settings").format(len(value))
		if isinstance(value, list):
			return _("1 item") if len(value) == 1 else _("{0} items").format(len(value))
		text = str(value)
		return self.clip(frappe.utils.strip_html(text) if "<" in text else text)

	@staticmethod
	def clip(text: str) -> str:
		text = " ".join(text.split())
		return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 1] + "…"


def _humanise(key: str) -> str:
	return str(key).replace("_", " ").replace("-", " ").strip().capitalize()


def _change(kind, where, what, version="", now="") -> dict:
	return {"kind": kind, "where": where, "what": what, "version": version, "now": now}


def _values(where: str, version: dict, now: dict, labels: dict, text: _Text) -> list[dict]:
	"""Changed settings, looking inside groups and lists until the difference is something readable."""
	out = []
	for key in dict.fromkeys([*labels, *version, *now]):
		a, b = _obj(version.get(key)), _obj(now.get(key))
		if _same(a, b):
			continue
		label = labels.get(key) or _humanise(key)
		if isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(isinstance(i, dict) for i in a + b):
			for n, (x, y) in enumerate(zip(a, b, strict=True), 1):
				out += [
					{**c, "what": f"{label} {n}: {c['what']}"} for c in _values(where, x, y, {}, text)
				]
			continue
		before, after = text(a), text(b)
		if before == after:  # a difference the short text can't show
			before, after = "", _("Changed")
		out.append(_change("changed", where, label, before, after))
	return out


def _component(row):
	return get_registry().resolve(row.get("component"), row.get("component_version"))


def _section_name(row) -> str:
	comp = _component(row)
	return row.get("label") or (comp.manifest["name"] if comp else row.get("component")) or _("Shared section")


def _settings(where: str, version: dict, now: dict, text: _Text) -> list[dict]:
	"""Differences inside one section (or a shared header or footer)."""
	comp = _component(now) or _component(version)
	props = {k: v.get("title") or _humanise(k) for k, v in ((comp.props_schema.get("properties") or {}) if comp else {}).items()}
	style = {k: v.get("title") or _humanise(k) for k, v in ((comp.style_schema.get("properties") or {}) if comp else {}).items()}
	plain = {"component": _("Kind of section"), "variant": _("Layout"), "anchor": _("Link name"), "visibility": _("Shown on"), "hidden": _("Hidden")}  # fmt: skip
	out = _values(where, {k: version.get(k) for k in plain}, {k: now.get(k) for k in plain}, plain, text)
	for field, labels in (("props", props), ("style", style), ("animation", {}), ("responsive", {})):
		found = _values(where, _obj(version.get(field)) or {}, _obj(now.get(field)) or {}, labels, text)
		if field == "animation":
			found = [{**c, "what": _("Animation: {0}").format(c["what"])} for c in found]
		elif field == "responsive":
			found = [{**c, "what": _("Phone: {0}").format(c["what"])} for c in found]
		out += found
	return out


def _by_id(rows, key) -> dict:
	return {r.get(key) or f"#{n}": r for n, r in enumerate(rows or [])}


def _order_changed(version: dict, now: dict) -> bool:
	return [k for k in version if k in now] != [k for k in now if k in version]


def _compare_page(version, now, text) -> list[dict]:
	labels = {
		"title": _("Title"), "seo_title": _("Search title"), "seo_description": _("Search description"),
		"canonical_override": _("Preferred address"), "noindex": _("Hidden from search engines"),
	}  # fmt: skip
	out = _values(_("Page"), {k: version.get(k) for k in labels}, {k: now.get(k) for k in labels}, labels, text)
	a, b = _by_id(version.get("sections"), "section_id"), _by_id(now.get("sections"), "section_id")
	for key, row in a.items():
		if key not in b:
			out.append(_change("removed", _section_name(row), _("This section isn't in the draft any more")))
	for key, row in b.items():
		if key not in a:
			out.append(_change("added", _section_name(row), _("This section was added after this version")))
		elif row.get("block") or a[key].get("block"):
			if row.get("block") != a[key].get("block"):
				own, shared = _("Own settings"), _("Shared with other pages")
				out.append(
					_change("changed", _section_name(row), _("Header or footer"), shared if a[key].get("block") else own, shared if row.get("block") else own)
				)
		else:
			out += _settings(_section_name(row), a[key], row, text)
	if _order_changed(a, b):
		out.append(_change("moved", _("Page"), _("The sections are in a different order")))
	return out


def _compare_menu(version, now, text) -> list[dict]:
	labels = {
		"label": _("Label"), "link_type": _("Kind of link"), "page": _("Page"), "anchor": _("Section"), "url": _("Address"),
		"description": _("Description"), "badge_text": _("Badge"), "icon": _("Icon"), "opens_new_tab": _("Opens a new tab"),
		"parent_item_id": _("Placed under"),
	}  # fmt: skip
	a, b = _by_id(version.get("items"), "item_id"), _by_id(now.get("items"), "item_id")
	out = [_change("removed", r.get("label"), _("This item isn't in the menu any more")) for k, r in a.items() if k not in b]

	def shown(row, rows):
		row = {k: row.get(k) for k in labels}
		if row["page"]:
			row["page"] = text.title("Studio Page", row["page"])
		parent = rows.get(row["parent_item_id"])
		row["parent_item_id"] = parent.get("label") if parent else None
		return row

	for key, row in b.items():
		if key not in a:
			out.append(_change("added", row.get("label"), _("This item was added after this version")))
		else:
			out += _values(row.get("label"), shown(a[key], a), shown(row, b), labels, text)
	if _order_changed(a, b):
		out.append(_change("moved", _("Menu"), _("The items are in a different order")))
	return out


def _compare_theme(version, now, text) -> list[dict]:
	a, b = _obj(version.get("tokens")) or {}, _obj(now.get("tokens")) or {}
	groups = {"colors": _("Colours"), "typography": _("Fonts and text")}
	out = _values(_("Theme"), {"n": version.get("theme_name")}, {"n": now.get("theme_name")}, {"n": _("Name")}, text)
	for group in dict.fromkeys([*a, *b]):
		x, y = a.get(group), b.get(group)
		where = groups.get(group) or _humanise(group)
		if isinstance(x, dict) and isinstance(y, dict):
			out += _values(where, x, y, {}, text)
		elif not _same(x, y):
			out.append(_change("changed", where, where, text(x), text(y)))
	return out


def _compare_website(version, now, text) -> list[dict]:
	meta = frappe.get_meta("Studio Website")
	labels = {f: _(meta.get_label(f)) for f in WEBSITE_FIELDS}

	def shown(row):
		row = {k: row.get(k) for k in labels}
		for f in ("organization_logo", "logo_on_dark", "favicon"):
			row[f] = text.title("Studio Asset", row[f]) if row[f] else None
		return row

	out = _values(_("Business details"), shown(version), shown(now), labels, text)
	links = [{r.get("network"): r.get("url") for r in d.get("social_links") or []} for d in (version, now)]
	return out + _values(_("Social links"), links[0], links[1], {n: n for n in {**links[0], **links[1]}}, text)


def _compare_record(ct, version, now, text) -> list[dict]:
	labels = {"title": _("Title"), "is_sample": _("Sample content"), "sort_order": _("Order")}
	labels.update({f["fieldname"]: f["label"] for f in ct["fields"]})
	links = {f["fieldname"]: "Studio Asset" for f in ct["fields"] if f["fieldtype"] == "Image"}

	def shown(row):
		return {k: text.title(links[k], row[k]) if k in links and row.get(k) else row.get(k) for k in labels}

	return _values(ct["label"], shown(version), shown(now), labels, text)


def compare(doctype: str, version: dict, now: dict) -> dict:
	"""How a version differs from the draft: [{kind, where, what, version, now}]."""
	text = _Text()
	if doctype == "Studio Page":
		changes = _compare_page(version, now, text)
	elif doctype == "Studio Block":
		changes = _settings(now.get("title") or version.get("title"), version, now, text)
	elif doctype == "Studio Menu":
		changes = _compare_menu(version, now, text)
	elif doctype == "Studio Theme":
		changes = _compare_theme(version, now, text)
	elif doctype == "Studio Website":
		changes = _compare_website(version, now, text)
	else:
		changes = _compare_record(collection_of(doctype), version, now, text)
	return {"changes": changes[:MAX_CHANGES], "more": max(0, len(changes) - MAX_CHANGES)}


# ---------------------------------------------------------------- restoring


def _existing(doctype: str, name) -> bool:
	return bool(name and frappe.db.exists(doctype, name))


def _put_page(doc, data) -> list[str]:
	left_out = []
	for field in PAGE_FIELDS:
		doc.set(field, data.get(field))
	doc.set("sections", [])
	shared = blocks.load(doc.website)
	for row in data.get("sections") or []:
		if row.get("block") and row["block"] not in shared:
			left_out.append(_("{0}: the shared header or footer it used no longer exists").format(_section_name(row)))
			continue
		doc.append("sections", {k: row.get(k) for k in SECTION_FIELDS})
	return left_out


def _put_block(doc, data) -> list[str]:
	for field in ("title", *blocks.BLOCK_FIELDS):
		doc.set(field, data.get(field))
	return []


def _put_theme(doc, data) -> list[str]:
	doc.theme_name = data.get("theme_name") or doc.theme_name
	doc.tokens = data.get("tokens")
	doc.set("fonts", [])
	for row in data.get("fonts") or []:
		doc.append("fonts", {k: row.get(k) for k in ("role", "family", "weights", "licence_ref")})
	return []


def _put_menu(doc, data) -> list[str]:
	left_out, gone = [], set()
	doc.set("items", [])
	for row in data.get("items") or []:
		if row.get("parent_item_id") in gone:
			gone.add(row.get("item_id"))
			left_out.append(_("{0}: the item above it was left out").format(row.get("label")))
			continue
		if row.get("link_type") == "Page" and not _existing("Studio Page", row.get("page")):
			gone.add(row.get("item_id"))
			left_out.append(_("{0}: its page no longer exists").format(row.get("label")))
			continue
		doc.append("items", {k: row.get(k) for k in MENU_ITEM_FIELDS})
	return left_out


def _put_website(doc, data) -> list[str]:
	left_out = []
	for field in WEBSITE_FIELDS:
		if field not in data:
			continue  # saved before this field existed
		value = data.get(field)
		if field in ("organization_logo", "logo_on_dark", "favicon") and value and not _existing("Studio Asset", value):
			left_out.append(_("{0}: the picture is no longer in the media library").format(_(doc.meta.get_label(field))))
			continue
		doc.set(field, value)
	doc.website_name = doc.website_name or data.get("website_name")
	doc.set("social_links", [])
	for row in data.get("social_links") or []:
		doc.append("social_links", {"network": row.get("network"), "url": row.get("url")})
	return left_out


def _put_record(doc, data) -> list[str]:
	left_out = []
	ct = collection_of(doc.doctype)
	doc.title = data.get("title") or doc.title
	doc.is_sample = data.get("is_sample") or 0
	doc.sort_order = data.get("sort_order") or 0
	targets = {c["key"]: c["doctype"] for c in collections.installed()}
	for f in ct["fields"]:
		if f["fieldname"] not in data:
			continue  # the field was added to the collection later
		value = data.get(f["fieldname"])
		target = "Studio Asset" if f["fieldtype"] == "Image" else targets.get(f["options"]) if f["fieldtype"] == "Link" else None
		if value and target and not _existing(target, value):
			left_out.append(_("{0}: what it pointed to no longer exists").format(f["label"]))
			value = None
		doc.set(f["fieldname"], json.dumps(value) if isinstance(value, list | dict) else value)
	return left_out


PUT = {
	"Studio Page": _put_page,
	"Studio Block": _put_block,
	"Studio Theme": _put_theme,
	"Studio Menu": _put_menu,
	"Studio Website": _put_website,
}


def put(doc, data: dict) -> list[str]:
	"""Set a version's content on a loaded document (nothing is saved). Returns what had to be left out."""
	return PUT.get(doc.doctype, _put_record)(doc, data)


def restore(revision, base_rev) -> tuple:
	"""Put a version back into its draft, keeping the draft as it was as a version of its own.
	Returns (saved document, what was left out)."""
	data = json.loads(revision.data or "{}")
	left_out = []

	def apply(doc):
		create_revision(doc, "Pre-restore")
		left_out.extend(put(doc, data))

	doc = cas_save(revision.ref_doctype, revision.ref_name, base_rev, apply)
	return doc, left_out
