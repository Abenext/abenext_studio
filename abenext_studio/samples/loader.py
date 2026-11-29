"""Install a sample website (site data, not a template package) into this site's Studio website.

Used for the engine-independence check (C4): the Juniper Bakery sample must render from generic
components with no Abenext asset, text or style. Run on a development or test site:

	bench --site <site> execute abenext_studio.samples.loader.install --kwargs "{'sample': 'juniper_bakery'}"

Pages are matched by route, so running it again updates the same pages. Links in the sample use
``"@key"`` page references, which are resolved to this site's page names during installation.
"""

import copy
import json
import os

import frappe
from frappe import _

from abenext_studio.engine.ids import new_item_id, new_section_id

SAMPLES = ("juniper_bakery",)


def load(sample: str) -> dict:
	if sample not in SAMPLES:
		frappe.throw(_("Unknown sample {0}.").format(sample))
	with open(os.path.join(os.path.dirname(__file__), f"{sample}.json"), encoding="utf-8") as f:
		return json.load(f)


def _resolve(value, pages: dict):
	if isinstance(value, dict):
		out = {k: _resolve(v, pages) for k, v in value.items()}
		if isinstance(out.get("page"), str) and out["page"].startswith("@"):
			out["page"] = pages[out["page"][1:]]
		return out
	if isinstance(value, list):
		return [_resolve(v, pages) for v in value]
	return value


def install(sample: str = "juniper_bakery") -> dict:
	frappe.only_for(("System Manager", "Studio Administrator"))
	data = load(sample)
	frappe.flags.studio_sample_install = True
	try:
		return _install(data)
	finally:
		frappe.flags.studio_sample_install = False


def _install(data: dict) -> dict:
	website_name = frappe.db.get_value("Studio Website", {}, "name")
	if not website_name:
		w = frappe.get_doc(
			{"doctype": "Studio Website", "website_name": data["website"]["website_name"], "slug": data["id"]}
		)
		w.insert(ignore_permissions=True)
		website_name = w.name
	website = frappe.get_doc("Studio Website", website_name)

	# theme
	theme = frappe.get_doc("Studio Theme", website.theme)
	theme.theme_name = data["theme"]["theme_name"]
	theme.tokens = json.dumps(data["theme"]["tokens"], sort_keys=True)
	theme.flags.ignore_studio_guard = True
	theme.save(ignore_permissions=True)

	# pages: make sure every page exists first so links can be resolved
	names = {}
	for spec in data["pages"]:
		name = frappe.db.get_value("Studio Page", {"website": website.name, "route": spec["route"]}, "name")
		if not name:
			page = frappe.get_doc(
				{
					"doctype": "Studio Page",
					"website": website.name,
					"title": spec["title"],
					"route": spec["route"],
					"status": spec["status"],
				}
			)
			page.flags.ignore_studio_guard = True
			page.insert(ignore_permissions=True)
			name = page.name
		names[spec["key"]] = name

	for spec in data["pages"]:
		page = frappe.get_doc("Studio Page", names[spec["key"]])
		existing = {s.origin_id: s.section_id for s in page.sections if s.origin_id}
		page.title = spec["title"]
		page.status = spec["status"]
		page.seo_title = spec.get("seo_title")
		page.seo_description = spec.get("seo_description")
		page.set("sections", [])
		for sec in spec["sections"]:
			origin = f"{data['id']}:{spec['key']}:{sec['key']}"
			page.append(
				"sections",
				{
					"section_id": existing.get(origin) or new_section_id(),
					"origin_id": origin,
					"label": sec.get("label"),
					"component": sec["component"],
					"variant": sec.get("variant"),
					"anchor": sec.get("anchor"),
					"visibility": sec.get("visibility", "All"),
					"props": json.dumps(_resolve(copy.deepcopy(sec.get("props", {})), names)),
					"style": json.dumps(sec.get("style") or {}) if sec.get("style") else None,
					"animation": json.dumps(sec["animation"]) if sec.get("animation") else None,
					"responsive": json.dumps(sec["responsive"]) if sec.get("responsive") else None,
				},
			)
		page.flags.ignore_studio_guard = True
		page.save(ignore_permissions=True)

	# website details and home page
	for key, value in data["website"].items():
		if key == "social_links":
			website.set("social_links", [])
			for link in value:
				website.append("social_links", link)
		else:
			website.set(key, value)
	website.home_page = names["home"]
	website.flags.ignore_studio_guard = True
	website.save(ignore_permissions=True)

	# menus
	for location, items in data["menus"].items():
		menu_name = frappe.db.get_value(
			"Studio Menu", {"website": website.name, "location": location}, "name"
		)
		menu = (
			frappe.get_doc("Studio Menu", menu_name)
			if menu_name
			else frappe.get_doc(
				{
					"doctype": "Studio Menu",
					"website": website.name,
					"location": location,
					"menu_name": f"{location} menu",
				}
			)
		)
		menu.set("items", [])
		for it in items:
			menu.append(
				"items",
				{
					"item_id": new_item_id(),
					"label": it["label"],
					"link_type": "Page",
					"page": names[it["page"][1:]],
				},
			)
		menu.flags.ignore_studio_guard = True
		menu.save(ignore_permissions=True)

	frappe.db.commit() if not frappe.flags.in_test else None
	return {"website": website.name, "pages": names}
