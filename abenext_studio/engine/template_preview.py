"""Live preview of a template package before it's installed (R69).

Pages are rendered from the package's files by the same renderer drafts and publications use. Nothing is written to
the site: no website, page, record, picture or collection is created. Links lead to the template's other pages.
"""

import copy
import json
import os
from urllib.parse import quote

import frappe

from abenext_studio.engine import content as collections
from abenext_studio.engine import packages
from abenext_studio.engine.render import (
	RenderContext,
	RenderedPage,
	assemble,
	page_title,
	render_sections,
)

PATH = "/studio-preview/template"
MEDIA_PATH = "/studio-preview/template-media"
CONTENT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def load(template: str) -> dict | None:
	"""A template from the library; None for unknown ids and for a business's own site data."""
	if template not in packages.package_dirs():
		return None
	pkg = packages.load(template)
	return pkg if pkg["manifest"].get("kind", "template") == "template" else None


class TemplateContext(RenderContext):
	"""Render context whose website is the package. Page names are the package's page keys."""

	template = ""
	package: dict = {}
	base = ""  # address of the preview these pages link to

	def page_href(self, page: str, anchor: str | None = None) -> str | None:
		if page not in self.pages:
			return None
		return f"{self.base}?page={quote(page)}" + (f"#{anchor.lstrip('#')}" if anchor else "")

	def record_href(self, key: str, record: dict) -> str | None:
		detail = self.detail_pages.get(key)
		return f"{self.base}?page={quote(detail[0])}&record={quote(record['name'])}" if detail else None

	def resolve_image(self, value):
		if not isinstance(value, dict) or not value.get("asset"):
			return value
		ref = str(value["asset"])
		if not ref.startswith(packages.MEDIA_PREFIX):
			return super().resolve_image(value)  # the start wizard: the business's own logo
		file = picture_path(self.package, ref[len(packages.MEDIA_PREFIX) :]) if ref.startswith(packages.MEDIA_PREFIX) else None
		if not file:
			self.problems.append({"message": f"A picture of the template ({ref}) is missing."})
			return {**value, "src": None}
		from PIL import Image

		with Image.open(file) as im:
			width, height = im.size
		name = ref[len(packages.MEDIA_PREFIX) :]
		meta = self.package["media"].get(name) or {}
		resolved = {
			"src": f"{MEDIA_PATH}/{self.template}?file={quote(name)}",
			"srcset": None,
			"alt": (value.get("alt") or "").strip() or meta.get("alt") or "",
			"decorative": bool(value.get("decorative")),
			"width": width,
			"height": height,
			"credit": meta.get("credit"),
			"illustrative": False,
			"focus": "50% 50%",
		}
		self._resolved.add(id(resolved))
		self._assets_info[f"{ref}:{len(self._assets_info)}"] = resolved  # keeps the object, and so its id, alive
		return resolved


def picture_path(pkg: dict, name: str) -> str | None:
	"""The file of a picture the package really uses, or its thumbnail; None for anything else."""
	if name == packages.THUMBNAIL:
		path = os.path.join(pkg["folder"], name)
		return path if os.path.isfile(path) and not os.path.islink(path) else None
	if name not in packages.media_files(pkg) or os.path.splitext(name)[1].lower() not in CONTENT_TYPES:
		return None
	base = os.path.realpath(os.path.join(pkg["folder"], "media"))
	path = os.path.realpath(os.path.join(base, name))
	return path if path.startswith(base + os.sep) and os.path.isfile(path) else None


class _Menu:
	"""Collects menu items built by the installer's own code."""

	def __init__(self):
		self.items = []

	def append(self, _table, row):
		self.items.append(frappe._dict(row))


def _menus(pkg: dict, names: dict) -> dict:
	out = {}
	for location, items in pkg["menus"].items():
		menu = _Menu()
		for it in items:
			parent = packages._menu_item(menu, it, names, None)
			for child in it.get("children") or []:
				packages._menu_item(menu, child, names, parent)
		out[location] = menu.items
	return out


def _collections(pkg: dict) -> dict:
	"""The package's sample records in the form the renderer reads collections. A record's name is its slug."""
	standard = collections.standard_definitions()
	out = {}
	for key in (pkg["manifest"].get("requires") or {}).get("content_types") or []:
		definition = standard.get(key) or collections.get(key)
		if not definition:
			continue
		links = {f["fieldname"] for f in definition["fields"] if f["fieldtype"] == "Link"}
		records = []
		for r in pkg["content"].get(key, []):
			if r.get("studio_status", "Draft") not in ("Draft", "Approved"):
				continue
			values = {
				f: v[1:] if f in links and isinstance(v, str) and v.startswith("@") else v
				for f, v in (r.get("values") or {}).items()
			}
			row = {k: r.get(k) for k in ("title", "slug", "sort_order")}
			row.update(values, name=r["slug"], studio_status=r.get("studio_status", "Draft"), is_sample=1)
			records.append(collections.record_values(row, definition["fields"]))
		records.sort(key=lambda r: (r["sort_order"], r["title"].lower()))
		out[key] = {"key": key, "label": definition["label"], "fields": definition["fields"], "records": records}
	return out


def context(pkg: dict, base: str | None = None) -> TemplateContext:
	names = {key: key for key in pkg["pages"]}
	data = {**pkg["website"], **(pkg.get("details") or {})}
	website = frappe._dict({k: v for k, v in data.items() if k != "social_links"}, home_page="home")
	website.social_links = [frappe._dict(s) for s in data.get("social_links") or []]
	tokens = json.loads(json.dumps(packages.theme_tokens(pkg), sort_keys=True))  # as an installed theme stores them
	ctx = TemplateContext(website=website, tokens=tokens)
	ctx.template, ctx.package = pkg["manifest"]["id"], pkg
	ctx.base = base or f"{PATH}/{ctx.template}"
	for key, page in pkg["pages"].items():
		if not page:
			continue
		if page.get("page_type") == "Collection detail":
			ctx.detail_pages[page["content_type"]] = (key, page["route"])
		else:
			ctx.pages[key] = page["route"]
	ctx.menus = _menus(pkg, names)
	ctx._collections = _collections(pkg)
	return ctx


def render(pkg: dict, page_key: str = "home", record: str | None = None, base: str | None = None) -> RenderedPage | None:
	"""One page of the template, or None when it has no such page."""
	page = pkg["pages"].get(page_key)
	if not page:
		return None
	ctx = context(pkg, base)
	title = page_title(frappe._dict(page), ctx.website)
	if page.get("page_type") == "Collection detail":
		records = (ctx.collections().get(page["content_type"]) or {}).get("records") or []
		chosen = next((r for r in records if r["name"] == record), None) or (records[0] if records else None)
		if chosen:
			ctx.record = ctx.item(page["content_type"], chosen)
			title = f"{chosen['title']} · {ctx.website.website_name}"
	names = {key: key for key in pkg["pages"]}
	rows = packages._section_rows(pkg["manifest"]["id"], page_key, copy.deepcopy(page["sections"]), names)
	return assemble(ctx, render_sections(ctx, rows), title=title, description=page.get("seo_description"))
