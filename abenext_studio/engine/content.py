"""Generated collection DocTypes (architecture §11.1, decision D3 with its safeguards).

A Studio Content Type describes a collection (Services, Industries, Case studies…). Its records live in a
**generated custom DocType** so they get native Desk forms, lists, permissions, import and reports. The
safeguards:

* Namespace: the DocType is ``Studio <Label>`` in the module "Studio Content". A name that already
  belongs to anything else (a core Studio DocType, another app, another collection) is refused.
* Stable identity: the content type ``key`` (``studio.service``) never changes and the generated DocType
  is never reused for a different key.
* Field types come from an allowlist. Code, HTML, Password, Dynamic Link, scripts and links to arbitrary
  DocTypes can't be declared. Images are links to Studio Asset; links point only to other collections.
* Standard fields on every collection: title, slug (unique), studio_status (Draft/Approved/Archived),
  sort_order, is_sample, website, draft_rev, published_rev, origin_id.
* Permissions come from the Studio roles only.
* Changes are additive: add a field, add a choice, make text longer. Removing a field, changing its type,
  removing a choice or shortening text is refused (it needs an explicit, approved migration).
* Only a Studio Administrator can create or change a collection.
"""

import json
import os
import re

import frappe
from frappe import _

from abenext_studio.engine.routing import slugify
from abenext_studio.engine.sanitize import sanitize_rich_text
from abenext_studio.licensing.licence import guard_record
from abenext_studio.permissions import (
	ANALYTICS_VIEWER,
	CONTENT_EDITOR,
	MEDIA_MANAGER,
	STUDIO_ADMINISTRATOR,
	WEBSITE_DESIGNER,
	WEBSITE_PUBLISHER,
)

MODULE = "Studio Content"
KEY = re.compile(r"^[a-z][a-z0-9]*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)+$")
FIELDNAME = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
LABEL = re.compile(r"^[A-Za-z][A-Za-z0-9 ]{1,40}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
STATUSES = ("Draft", "Approved", "Archived")
MAX_FIELDS = 40
MAX_SELECT_OPTIONS = 40

STANDARD_FIELDNAMES = (
	"title", "slug", "studio_status", "sort_order", "is_sample", "website", "draft_rev", "published_rev",
	"origin_id",
)  # fmt: skip
RESERVED_FIELDNAMES = set(STANDARD_FIELDNAMES) | {
	"name", "owner", "creation", "modified", "modified_by", "docstatus", "idx", "parent", "parentfield",
	"parenttype", "doctype", "order", "status", "amended_from", "naming_series", "route",
}  # fmt: skip

# Studio type -> how it is stored. Everything else is refused.
FIELD_TYPES = {
	"Data": {"fieldtype": "Data", "length": (140, 500)},
	"Small Text": {"fieldtype": "Small Text", "length": (1000, 5000)},
	"Text Editor": {"fieldtype": "Text Editor", "length": (20_000, 20_000)},
	"Int": {"fieldtype": "Int"},
	"Float": {"fieldtype": "Float"},
	"Currency": {"fieldtype": "Currency"},
	"Check": {"fieldtype": "Check"},
	"Select": {"fieldtype": "Select"},
	"Date": {"fieldtype": "Date"},
	"Image": {"fieldtype": "Link", "options": "Studio Asset"},
	"Link": {"fieldtype": "Link"},
	"Icon": {"fieldtype": "Data", "length": (40, 40)},
	# An ordered list of small items (steps, pictures, points). Stored as JSON; its item fields are described in
	# `options` as {"max_items": n, "fields": [{fieldname, label, fieldtype, options?, reqd?}]}.
	"List": {"fieldtype": "JSON"},
}
LIST_ITEM_TYPES = {"Data": 200, "Small Text": 1000, "Select": 80, "Icon": 40, "Image": 140}
MAX_LIST_ITEMS = 30
MAX_LIST_FIELDS = 8
STANDARD_DEFINITIONS = os.path.join(
	os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content_types"
)
STANDARD_ORDER = ("studio.service", "studio.industry", "studio.case-study", "studio.product")

ROLE_PERMISSIONS = (
	(STUDIO_ADMINISTRATOR, dict(read=1, write=1, create=1, delete=1, export=1, import_=1, report=1)),
	(WEBSITE_DESIGNER, dict(read=1, write=1, create=1, delete=1, export=1, report=1)),
	(CONTENT_EDITOR, dict(read=1, write=1, create=1, export=1, report=1)),
	(WEBSITE_PUBLISHER, dict(read=1, write=1, report=1)),
	(MEDIA_MANAGER, dict(read=1)),
	(ANALYTICS_VIEWER, dict(read=1)),
)


class CollectionError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- definitions


def doctype_name_for(label: str) -> str:
	return "Studio " + " ".join(w[:1].upper() + w[1:] for w in label.split())


def _rows(ct) -> list[dict]:
	rows = []
	for f in ct.get("fields") or []:
		get = f.get
		rows.append(
			{
				"fieldname": (get("fieldname") or "").strip(),
				"label": (get("label") or "").strip(),
				"fieldtype": get("fieldtype"),
				"options": (get("options") or "").strip(),
				"reqd": 1 if get("reqd") else 0,
				"in_list_view": 1 if get("in_list_view") else 0,
				"max_length": int(get("max_length") or 0),
				"description": (get("description") or "").strip()[:200],
			}
		)
	return rows


def list_schema(options) -> tuple[dict, list[str]]:
	"""Parse and check a List field's item description. Returns (schema, problems)."""
	try:
		raw = json.loads(options) if isinstance(options, str) else options
	except ValueError:
		return {}, [_("the list's items must be described as JSON.")]
	if not isinstance(raw, dict) or not isinstance(raw.get("fields"), list) or not raw["fields"]:
		return {}, [_('describe the list\'s items as {"fields": [...]}.')]
	errors = []
	try:
		max_items = int(raw.get("max_items") or 12)
	except (TypeError, ValueError):
		max_items = 0
	if not 1 <= max_items <= MAX_LIST_ITEMS:
		errors.append(_("a list holds 1 to {0} items.").format(MAX_LIST_ITEMS))
	if len(raw["fields"]) > MAX_LIST_FIELDS:
		errors.append(_("a list item has at most {0} fields.").format(MAX_LIST_FIELDS))
	fields, seen = [], set()
	for f in raw["fields"]:
		f = f if isinstance(f, dict) else {}
		name, ftype = (f.get("fieldname") or "").strip(), f.get("fieldtype")
		if not FIELDNAME.match(name) or name in seen:
			errors.append(_("list item field names use lowercase letters, digits and _, each once."))
			continue
		seen.add(name)
		if ftype not in LIST_ITEM_TYPES:
			errors.append(_("{0}: list items can use {1}.").format(name, ", ".join(LIST_ITEM_TYPES)))
			continue
		choices = [c.strip() for c in str(f.get("options") or "").split("\n") if c.strip()]
		if ftype == "Select" and not 1 <= len(choices) <= MAX_SELECT_OPTIONS:
			errors.append(_("{0}: a choice list needs 1 to {1} choices.").format(name, MAX_SELECT_OPTIONS))
		fields.append(
			{
				"fieldname": name,
				"label": (f.get("label") or name).strip()[:40],
				"fieldtype": ftype,
				"options": "\n".join(choices) if ftype == "Select" else "",
				"reqd": 1 if f.get("reqd") else 0,
			}
		)
	return {"max_items": max_items, "fields": fields}, errors


def clean_list(value, schema: dict, label: str) -> list[dict]:
	"""A List field's value made safe: known item fields only, trimmed, checked; raises on real problems."""
	if value in (None, "", "[]"):
		return []
	try:
		items = json.loads(value) if isinstance(value, str) else value
	except ValueError:
		frappe.throw(_("{0}: the list can't be read.").format(label))
	if not isinstance(items, list):
		frappe.throw(_("{0}: the list can't be read.").format(label))
	if len(items) > schema["max_items"]:
		frappe.throw(_("{0} can have at most {1} items.").format(label, schema["max_items"]))
	from abenext_studio.engine.icons import icon_names

	out = []
	for i, item in enumerate(items, 1):
		item = item if isinstance(item, dict) else {}
		clean = {}
		for f in schema["fields"]:
			v = item.get(f["fieldname"])
			v = "" if v is None else str(v).strip()
			limit = LIST_ITEM_TYPES[f["fieldtype"]]
			if len(v) > limit:
				frappe.throw(_("{0}, item {1}: {2} is longer than {3} characters.").format(label, i, f["label"], limit))
			if v and f["fieldtype"] == "Select" and v not in f["options"].split("\n"):
				frappe.throw(_("{0}, item {1}: choose a {2} from the list.").format(label, i, f["label"]))
			if v and f["fieldtype"] == "Icon" and v not in icon_names():
				frappe.throw(_("{0}, item {1}: {2} isn't an icon in the set.").format(label, i, v))
			if v and f["fieldtype"] == "Image" and not frappe.db.exists("Studio Asset", v):
				frappe.throw(_("{0}, item {1}: the picture isn't in the media library.").format(label, i))
			clean[f["fieldname"]] = v
		if not any(clean.values()):
			continue  # an empty row is simply left out
		for f in schema["fields"]:
			if f["reqd"] and not clean[f["fieldname"]]:
				frappe.throw(_("{0}, item {1}: add {2}.").format(label, i, f["label"]))
		out.append(clean)
	return out


def record_images(values: dict, fields: list[dict]) -> list[str]:
	"""Every media library asset a record uses: Image fields and pictures inside List items."""
	names = []
	for f in fields:
		v = values.get(f["fieldname"])
		if f["fieldtype"] == "Image" and v:
			names.append(v)
		elif f["fieldtype"] == "List" and v:
			schema, _errors = list_schema(f.get("options"))
			pics = [x["fieldname"] for x in schema.get("fields", []) if x["fieldtype"] == "Image"]
			for item in v if isinstance(v, list) else []:
				names += [item[p] for p in pics if isinstance(item, dict) and item.get(p)]
	return names


def check_definition(ct) -> list[str]:
	"""Problems with a content type definition (key, names, field allowlist, link targets)."""
	errors = []
	key = (ct.get("key") or "").strip()
	label = (ct.get("label") or "").strip()
	if not KEY.match(key):
		errors.append(_("The key must look like studio.service: lowercase words separated by dots."))
	if not LABEL.match(label):
		errors.append(
			_(
				"The name must start with a letter and use only letters, numbers and spaces (2 to 41 characters)."
			)
		)
	rows = _rows(ct)
	if len(rows) > MAX_FIELDS:
		errors.append(_("A collection can have at most {0} fields.").format(MAX_FIELDS))
	seen = set()
	for i, f in enumerate(rows, 1):
		where = _("Field {0}").format(i)
		if not FIELDNAME.match(f["fieldname"]):
			errors.append(
				_("{0}: field names use lowercase letters, digits and _, starting with a letter.").format(
					where
				)
			)
		elif f["fieldname"] in RESERVED_FIELDNAMES:
			errors.append(_("{0}: {1} is a reserved field name.").format(where, f["fieldname"]))
		elif f["fieldname"] in seen:
			errors.append(_("{0}: {1} is used twice.").format(where, f["fieldname"]))
		seen.add(f["fieldname"])
		if not f["label"]:
			errors.append(_("{0}: add a label.").format(where))
		if f["fieldtype"] not in FIELD_TYPES:
			errors.append(
				_("{0}: the type {1} isn't allowed in collections. Allowed: {2}.").format(
					where, f["fieldtype"], ", ".join(FIELD_TYPES)
				)
			)
			continue
		if f["fieldtype"] == "Select":
			choices = [c for c in f["options"].split("\n") if c.strip()]
			if not choices or len(choices) > MAX_SELECT_OPTIONS:
				errors.append(
					_("{0}: a choice list needs 1 to {1} choices, one per line.").format(
						where, MAX_SELECT_OPTIONS
					)
				)
		if f["fieldtype"] == "Link":
			target = f["options"]
			if target == key:
				pass
			elif not KEY.match(target or "") or not frappe.db.get_value(
				"Studio Content Type", target, "doctype_name"
			):
				errors.append(
					_(
						"{0}: a link must point to another collection by its key, for example studio.industry."
					).format(where)
				)
		if f["fieldtype"] == "List":
			errors += [f"{where}: {e}" for e in list_schema(f["options"])[1]]
		limits = FIELD_TYPES[f["fieldtype"]].get("length")
		if limits and f["max_length"] and not 1 <= f["max_length"] <= limits[1]:
			errors.append(_("{0}: the maximum length is at most {1}.").format(where, limits[1]))
	return errors


def _field_spec(f: dict, key: str, doctype_name: str) -> dict:
	kind = FIELD_TYPES[f["fieldtype"]]
	spec = {
		"fieldname": f["fieldname"],
		"label": f["label"],
		"fieldtype": kind["fieldtype"],
		"reqd": f["reqd"],
		"in_list_view": f["in_list_view"],
		"description": f["description"] or None,
	}
	if f["fieldtype"] == "Image":
		spec["options"] = "Studio Asset"
	elif f["fieldtype"] == "Link":
		spec["options"] = (
			frappe.db.get_value("Studio Content Type", f["options"], "doctype_name")
			if f["options"] != key
			else doctype_name
		)
	elif f["fieldtype"] == "Select":
		spec["options"] = "\n".join(c.strip() for c in f["options"].split("\n") if c.strip())
	if f["fieldtype"] == "Icon":
		spec["description"] = spec["description"] or "An icon name from the Studio icon set, for example layers."
	if kind.get("length") and kind["fieldtype"] == "Data":
		spec["length"] = f["max_length"] or kind["length"][0]
	return spec


def _standard_fields() -> list[dict]:
	return [
		{
			"fieldname": "title",
			"label": "Title",
			"fieldtype": "Data",
			"reqd": 1,
			"in_list_view": 1,
			"bold": 1,
			"length": 140,
		},
		{
			"fieldname": "slug",
			"label": "Slug",
			"fieldtype": "Data",
			"unique": 1,
			"length": 80,
			"description": "Used in the record's web address. Lowercase letters, numbers and hyphens; filled in from the title if empty.",
		},
		{
			"fieldname": "studio_status",
			"label": "Status",
			"fieldtype": "Select",
			"options": "\n".join(STATUSES),
			"default": "Draft",
			"in_list_view": 1,
			"in_standard_filter": 1,
			"search_index": 1,
			"description": "Only Approved records are published.",
		},
		{"fieldname": "sort_order", "label": "Order", "fieldtype": "Int", "default": "0", "search_index": 1},
		{
			"fieldname": "is_sample",
			"label": "Sample content",
			"fieldtype": "Check",
			"description": "Sample records are flagged and can't be published.",
		},
		{"fieldname": "column_break_studio", "fieldtype": "Column Break"},
		{
			"fieldname": "website",
			"label": "Website",
			"fieldtype": "Link",
			"options": "Studio Website",
			"read_only": 1,
		},
		{
			"fieldname": "draft_rev",
			"label": "Draft revision",
			"fieldtype": "Int",
			"read_only": 1,
			"hidden": 1,
			"default": "0",
		},
		{
			"fieldname": "published_rev",
			"label": "Published revision",
			"fieldtype": "Int",
			"read_only": 1,
			"hidden": 1,
			"default": "0",
		},
		{"fieldname": "origin_id", "label": "Origin", "fieldtype": "Data", "read_only": 1, "hidden": 1},
		{"fieldname": "section_break_content", "fieldtype": "Section Break", "label": "Content"},
	]


def _permissions() -> list[dict]:
	out = []
	for role, p in ROLE_PERMISSIONS:
		out.append(
			{
				"role": role,
				"read": p.get("read", 0),
				"write": p.get("write", 0),
				"create": p.get("create", 0),
				"delete": p.get("delete", 0),
				"export": p.get("export", 0),
				"import": p.get("import_", 0),
				"report": p.get("report", 0),
				"print": 0,
				"email": 0,
				"share": 0,
			}
		)
	return out


def _owner_of(doctype_name: str) -> str | None:
	return frappe.db.get_value("Studio Content Type", {"doctype_name": doctype_name}, "name")


def _generated_for(name: str, key: str) -> bool:
	row = frappe.db.get_value("DocType", name, ["module", "custom", "description"], as_dict=True)
	return bool(
		row
		and row.custom
		and row.module == MODULE
		and (row.description or "").startswith(f"Studio collection {key}.")
		and _owner_of(name) in (None, key)
	)


def _require_admin():
	from abenext_studio.permissions import has_capability

	if frappe.session.user != "Administrator" and not has_capability("administer"):
		raise frappe.PermissionError(_("Only a Studio Administrator can create or change collections."))


def sync(ct) -> bool:
	"""Create or extend the collection's DocType. Returns True when the DocType changed."""
	_require_admin()
	errors = check_definition(ct)
	if errors:
		raise CollectionError(" ".join(errors))
	key = ct.key
	name = ct.doctype_name or doctype_name_for(ct.label)
	rows = _rows(ct)
	if not ct.doctype_name and _generated_for(name, key):
		# an earlier run created the DocType but stopped before recording it (DDL commits on its own)
		ct.db_set("doctype_name", name, update_modified=False)
		ct.doctype_name = name
	if not ct.doctype_name:
		if frappe.db.exists("DocType", name) or (_owner_of(name) not in (None, key)):
			raise CollectionError(
				_("{0} already exists on this site, so this collection needs a different name.").format(name)
			)
		if len(name) > 61 or frappe.db.table_exists(name):
			raise CollectionError(_("{0} can't be used as a collection name.").format(name))
		dt = frappe.new_doc("DocType")
		dt.update(
			{
				"name": name,
				"module": MODULE,
				"custom": 1,
				"autoname": "hash",
				"title_field": "title",
				"show_title_field_in_link": 1,
				"search_fields": "slug",
				"sort_field": "sort_order",
				"sort_order": "ASC",
				"track_changes": 1,
				"allow_import": 1,
				"description": f"Studio collection {key}. Generated from its content type; change it there.",
			}
		)
		for spec in _standard_fields():
			dt.append("fields", spec)
		for f in rows:
			dt.append("fields", _field_spec(f, key, name))
		for p in _permissions():
			dt.append("permissions", p)
		dt.flags.ignore_permissions = True
		dt.insert()
		ct.db_set("doctype_name", name, update_modified=False)
		ct.doctype_name = name
		return True

	if _owner_of(name) != key or frappe.db.get_value("DocType", name, "module") != MODULE:
		raise CollectionError(_("{0} doesn't belong to this collection.").format(name))
	dt = frappe.get_doc("DocType", name)
	existing = {f.fieldname: f for f in dt.fields if f.fieldname not in STANDARD_FIELDNAMES}
	existing.pop("column_break_studio", None)
	existing.pop("section_break_content", None)
	wanted = {f["fieldname"]: f for f in rows}
	problems = []
	for fieldname, old in existing.items():
		if fieldname not in wanted:
			problems.append(_("{0} can't be removed (it may hold content).").format(old.label or fieldname))
			continue
		new = _field_spec(wanted[fieldname], key, name)
		if new["fieldtype"] != old.fieldtype or (
			old.fieldtype == "Link" and new.get("options") != old.options
		):
			problems.append(_("{0} can't change type.").format(old.label or fieldname))
		if old.fieldtype == "Select":
			removed = set((old.options or "").split("\n")) - set((new.get("options") or "").split("\n"))
			if removed - {""}:
				problems.append(
					_("{0}: choices can't be removed ({1}).").format(old.label, ", ".join(sorted(removed)))
				)
		if old.fieldtype == "Data" and (new.get("length") or 0) < (old.length or 140):
			problems.append(_("{0} can't be made shorter.").format(old.label or fieldname))
	if problems:
		raise CollectionError(
			_(
				"Collections can only grow. {0} Removing or retyping a field needs an approved migration."
			).format(" ".join(problems))
		)
	changed = False
	for f in rows:
		spec = _field_spec(f, key, name)
		old = existing.get(f["fieldname"])
		if old is None:
			dt.append("fields", spec)
			changed = True
			continue
		for attr in ("label", "description", "reqd", "in_list_view", "options", "length"):
			if attr in spec and (spec[attr] or None) != (old.get(attr) or None):
				old.set(attr, spec[attr])
				changed = True
	if changed:
		dt.flags.ignore_permissions = True
		dt.save()
		frappe.clear_cache(doctype=name)
	return changed


def drop(ct):
	"""Remove a collection's DocType when it has no records."""
	_require_admin()
	if not ct.doctype_name or not frappe.db.exists("DocType", ct.doctype_name):
		return
	if frappe.db.count(ct.doctype_name):
		raise CollectionError(
			_("Delete or move the records of {0} first.").format(ct.plural_label or ct.label)
		)
	frappe.delete_doc("DocType", ct.doctype_name, ignore_permissions=True, force=True)
	frappe.db.sql_ddl(f"drop table if exists `tab{ct.doctype_name}`")


# ---------------------------------------------------------------- standard collections


def standard_definitions() -> dict[str, dict]:
	out = {}
	for name in sorted(os.listdir(STANDARD_DEFINITIONS)):
		if name.endswith(".json"):
			with open(os.path.join(STANDARD_DEFINITIONS, name), encoding="utf-8") as f:
				d = json.load(f)
			out[d["key"]] = d
	return out


def install_standard(keys=None, website: str | None = None) -> list[str]:
	"""Install (or extend) the standard collections. Idempotent; returns the keys created or changed."""
	_require_admin()
	defs = standard_definitions()
	keys = [k for k in STANDARD_ORDER if k in defs and (keys is None or k in keys)]
	website = website or frappe.db.get_value("Studio Website", {}, "name")
	done = []
	for key in keys:
		d = defs[key]
		if frappe.db.exists("Studio Content Type", key):
			ct = frappe.get_doc("Studio Content Type", key)
			have = {f.fieldname for f in ct.fields}
			added = not ct.doctype_name  # saving again finishes an interrupted install
			if ct.get("website") and not frappe.db.exists("Studio Website", ct.website):
				ct.website = website  # the website it was made for was deleted; collections outlive websites
				added = True
			for f in d["fields"]:
				if f["fieldname"] not in have:
					ct.append("fields", f)
					added = True
			if added:
				ct.save(ignore_permissions=True)
				done.append(key)
			continue
		ct = frappe.get_doc(
			{
				"doctype": "Studio Content Type",
				"key": key,
				"label": d["label"],
				"plural_label": d["plural_label"],
				"description": d.get("description"),
				"is_standard": 1,
				"website": website,
				"fields": d["fields"],
			}
		)
		ct.insert(ignore_permissions=True)
		done.append(key)
	return done


# ---------------------------------------------------------------- records


def is_known_doctype(doctype: str) -> bool:
	"""A generated collection DocType that still exists (safe for names read from old snapshots)."""
	return (
		bool(doctype)
		and frappe.db.exists("Studio Content Type", {"doctype_name": doctype}) is not None
		and bool(frappe.db.exists("DocType", doctype))
	)


def is_collection_doctype(doctype: str) -> bool:
	meta = frappe.get_meta(doctype)
	return bool(meta.custom and meta.module == MODULE)


def installed(website: str | None = None) -> list[dict]:
	"""Every collection with its stored fields, in a form the renderer and the shell use."""
	out = []
	for ct in frappe.get_all(
		"Studio Content Type",
		fields=[
			"name",
			"key",
			"label",
			"plural_label",
			"doctype_name",
			"description",
			"is_standard",
			"website",
		],
		order_by="creation asc",
	):
		if not ct.doctype_name or not frappe.db.exists("DocType", ct.doctype_name):
			continue
		rows = frappe.get_all(
			"Studio Content Field",
			filters={"parent": ct.name, "parenttype": "Studio Content Type"},
			fields=[
				"fieldname",
				"label",
				"fieldtype",
				"options",
				"reqd",
				"in_list_view",
				"max_length",
				"description",
			],
			order_by="idx asc",
		)
		out.append(
			{
				"key": ct.key,
				"label": ct.label,
				"plural_label": ct.plural_label or ct.label,
				"doctype": ct.doctype_name,
				"description": ct.description,
				"is_standard": bool(ct.is_standard),
				"fields": [dict(r) for r in rows],
				"image_fields": [r.fieldname for r in rows if r.fieldtype == "Image"],
				"list_fields": [r.fieldname for r in rows if r.fieldtype == "List"],
			}
		)
	return out


def get(key: str) -> dict | None:
	return next((c for c in installed() if c["key"] == key), None)


def on_record_validate(doc, method=None):
	"""doc_events hook for every DocType: only generated collections are touched."""
	if not is_collection_doctype(doc.doctype):
		return
	guard_record(doc)
	ct = frappe.db.get_value("Studio Content Type", {"doctype_name": doc.doctype}, "name")
	if not ct:
		return
	doc.title = (doc.title or "").strip()
	if not doc.title:
		frappe.throw(_("Add a title."))
	doc.slug = (doc.slug or "").strip().lower() or slugify(doc.title)
	if not SLUG.match(doc.slug) or len(doc.slug) > 80:
		frappe.throw(
			_(
				"The slug can use lowercase letters, numbers and single hyphens, for example celebration-cakes."
			)
		)
	other = frappe.db.get_value(doc.doctype, {"slug": doc.slug, "name": ["!=", doc.name or ""]}, "title")
	if other:
		frappe.throw(
			_("The slug {0} is already used by “{1}”.").format(doc.slug, other), frappe.DuplicateEntryError
		)
	if doc.studio_status not in STATUSES:
		doc.studio_status = "Draft"
	doc.sort_order = int(doc.sort_order or 0)
	if not doc.website:
		doc.website = frappe.db.get_value("Studio Website", {}, "name")
	from abenext_studio.engine.icons import icon_names

	for f in frappe.get_all(
		"Studio Content Field",
		filters={"parent": ct, "parenttype": "Studio Content Type", "fieldtype": ["in", ("List", "Icon")]},
		fields=["fieldname", "label", "fieldtype", "options"],
	):
		if f.fieldtype == "Icon":
			icon = (doc.get(f.fieldname) or "").strip()
			if icon and icon not in icon_names():
				frappe.throw(_("{0}: {1} isn't an icon in the set.").format(f.label, icon))
			doc.set(f.fieldname, icon or None)
		else:
			schema, _errors = list_schema(f.options)
			items = clean_list(doc.get(f.fieldname), schema, f.label)
			doc.set(f.fieldname, json.dumps(items, ensure_ascii=False) if items else None)
	meta = frappe.get_meta(doc.doctype)
	for f in meta.fields:
		if f.fieldtype == "Text Editor" and doc.get(f.fieldname):
			doc.set(f.fieldname, sanitize_rich_text(doc.get(f.fieldname)))
		elif f.fieldtype in ("Data", "Small Text") and isinstance(doc.get(f.fieldname), str):
			doc.set(f.fieldname, doc.get(f.fieldname).strip())
	if doc.is_new():
		doc.draft_rev = 1
		doc.published_rev = 0
	else:
		current = frappe.db.get_value(
			doc.doctype, doc.name, ["draft_rev", "published_rev"], as_dict=True, for_update=True
		)
		doc.draft_rev = int(current.draft_rev or 0) + 1
		doc.published_rev = int(current.published_rev or 0)


def on_record_trash(doc, method=None):
	"""Saved versions of a collection record go with it (Studio pages do the same in their controller)."""
	if is_collection_doctype(doc.doctype):
		guard_record(doc)
		frappe.db.delete("Studio Revision", {"ref_doctype": doc.doctype, "ref_name": doc.name})
		from abenext_studio.engine import erp_products

		erp_products.forget(doc.name)


def record_values(doc_or_dict, fields: list[dict]) -> dict:
	"""Plain, JSON-safe values of a record for snapshots and rendering."""
	get = doc_or_dict.get
	out = {
		"name": get("name"),
		"title": get("title"),
		"slug": get("slug"),
		"studio_status": get("studio_status"),
		"sort_order": int(get("sort_order") or 0),
		"is_sample": int(get("is_sample") or 0),
		"draft_rev": int(get("draft_rev") or 0),
		"values": {},
	}
	for f in fields:
		value = get(f["fieldname"])
		if f["fieldtype"] == "Date" and value:
			value = str(value)
		elif f["fieldtype"] in ("Int", "Check"):
			value = int(value or 0)
		elif f["fieldtype"] in ("Float", "Currency"):
			value = float(value or 0)
		elif f["fieldtype"] == "List":
			try:
				value = json.loads(value) if isinstance(value, str) else (value or [])
			except ValueError:
				value = []
			value = value if isinstance(value, list) else []
		out["values"][f["fieldname"]] = value
	return out


def list_records(ct: dict, statuses=("Draft", "Approved"), limit: int = 500) -> list[dict]:
	fieldnames = ["name", "title", "slug", "studio_status", "sort_order", "is_sample", "draft_rev"] + [
		f["fieldname"] for f in ct["fields"]
	]
	rows = frappe.get_all(
		ct["doctype"],
		filters={"studio_status": ["in", list(statuses)]},
		fields=fieldnames,
		order_by="sort_order asc, title asc",
		limit=limit,
	)
	return [record_values(r, ct["fields"]) for r in rows]
