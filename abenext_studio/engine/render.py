"""Component renderer (architecture §7, §13.4, §14).

One renderer serves the draft preview now and the publisher in Milestone 1.4. It turns a page's
sections into HTML using the registered components, the website theme and the animation presets, and
returns everything the page needs (HTML, stylesheet, scripts) so the caller decides how to deliver it.

Templates receive only data and a small set of helpers:

=====================  ==================================================================
``props`` / ``style``  validated values with defaults applied; rich text already sanitised
``variant``            the layout variant id
``section``            ``id``, ``anchor``, ``mobile_variant``, ``index``, ``heading`` (h1 for the
                       first heading section on a page, otherwise h2)
``site``               website name, company, tagline, contact details and social links
``link(target)``       a safe href for a ``studio://link`` value (``None`` when not set)
``link_attrs(target)`` ``href`` plus ``target``/``rel`` for links opening in a new tab
``img(image, ...)``    an ``<img>`` for a ``studio://image`` value with alt text, size and lazy loading
``icon(name, ...)``    inline SVG from the curated icon set
``rich(html)``         sanitised rich text (sanitised again here, whatever is stored)
``anim(target)``       data attributes for an animation target (preset + validated options)
``menu(location)``     the website's Header/Footer menu as nested items with resolved links
``word(text)``         a fixed word of the section in the website's language (engine/language.py)
``hide_m(name)``       the "hide on mobile" class when the section hides that element
=====================  ==================================================================
"""

import datetime
import json
import os
import re
import secrets
from dataclasses import dataclass, field

import frappe
from markupsafe import Markup, escape

from abenext_studio.engine import blocks, fonts, form_fields, language
from abenext_studio.engine import schema as S
from abenext_studio.engine.icons import DIRECTIONAL, icon_names, render_icon
from abenext_studio.engine.registry import DETAIL_COMPONENTS, NONE_PRESET, Component, get_registry
from abenext_studio.engine.sanitize import is_public_image, is_safe_url, sanitize_rich_text
from abenext_studio.engine.theme import default_tokens

_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOCIAL_ICONS = {
	"LinkedIn": "linkedin",
	"Facebook": "facebook",
	"Instagram": "instagram",
	"YouTube": "youtube",
}


_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_JS_HEADER = re.compile(r"^\s*/\*.*?\*/\s*", re.S)


def _read_engine_file(*parts) -> str:
	with open(os.path.join(_DIR, *parts), encoding="utf-8") as f:
		return f.read()


def _strip_css(css: str) -> str:
	"""Drop comments (engine notes and vendor names never reach visitors)."""
	return _CSS_COMMENT.sub("", css).strip()


def _strip_js(js: str) -> str:
	return _JS_HEADER.sub("", js).strip()


# ---------------------------------------------------------------- theme


def _fluid(lo: float, hi: float) -> str:
	if lo == hi:
		return f"{lo}px"
	slope = (hi - lo) / 905
	return f"clamp({lo}px, calc({lo}px + (100vw - 375px) * {slope:.5f}), {hi}px)"


def theme_css(tokens: dict) -> str:
	"""CSS custom properties for a validated token set."""
	lines = []
	for key, value in tokens["colors"].items():
		lines.append(f"--stu-{key}:{value};")
	for role, family in tokens["type"]["families"].items():
		lines.append(f"--stu-font-{role}:{family};")
	for step, (lo, hi) in tokens["type"]["scale"].items():
		lines.append(f"--stu-fs-{step}:{_fluid(lo, hi)};")
	for key, value in tokens["shape"]["radius"].items():
		lines.append(f"--stu-r-{key}:{value}px;")
	for key, value in tokens["shape"]["shadow"].items():
		lines.append(f"--stu-shadow-{key}:{value};")
	space = tokens["space"]
	lines.append(f"--stu-space:{space['base']}px;")
	lines.append(f"--stu-section-y:{_fluid(*space['section'])};")
	lines.append(f"--stu-gutter:clamp(16px, 4vw, {space['gutter']}px);")
	lines.append(f"--stu-container:{space['container']}px;")
	lines.append(f"--stu-speed:{tokens['motion']['speed']};")
	for key, value in tokens["motion"]["easing"].items():
		lines.append(f"--stu-ease-{key}:{value};")
	if (tokens.get("details") or {}).get("eyebrow") == "dash":
		lines.append("--stu-eyebrow-ink:var(--stu-ink);--stu-eyebrow-dash:28px;--stu-eyebrow-gap:12px;")
	return ":root{" + "".join(lines) + "}"


def load_tokens(website) -> dict:
	if website and website.theme:
		raw = frappe.db.get_value("Studio Theme", website.theme, "tokens")
		if raw:
			try:
				return json.loads(raw)
			except ValueError:
				pass
	return default_tokens()


# ---------------------------------------------------------------- render context


def asset_snapshot(a) -> dict:
	"""What rendering needs to know about a media library image (also stored in publication snapshots)."""
	return {
		"name": a.name,
		"title": a.title,
		"status": a.status,
		"alt": a.alt or "",
		"credit": a.credit or "",
		"licence_ref": a.licence_ref or "",
		"is_illustrative": int(a.is_illustrative or 0),
		"width": a.width,
		"height": a.height,
		"focus_x": a.focus_x if a.focus_x is not None else 50,
		"focus_y": a.focus_y if a.focus_y is not None else 50,
		"draft_rev": a.draft_rev or 0,
		"derivatives": [
			{"width": d.width, "height": d.height, "sha256": d.sha256, "bytes": d.bytes, "format": d.format or "webp"}
			for d in sorted(a.derivatives, key=lambda d: d.width)
		],
	}


# Record fields that only feed the page's search engine title and description (engine/seo.py).
SEO_FIELDS = ("seo_title", "seo_description")


@dataclass
class RenderContext:
	website: object
	tokens: dict
	mode: str = "preview"  # "preview" (draft, links point at previews) or "public" (Milestone 1.4)
	pages: dict = field(default_factory=dict)  # page name -> route
	menus: dict = field(default_factory=dict)  # location -> raw items
	used_components: dict = field(default_factory=dict)  # id@major -> Component
	used_presets: set = field(default_factory=set)
	problems: list = field(default_factory=list)
	icons: frozenset = field(default_factory=icon_names)
	demo: bool = False  # neutral sample data for library previews (no website)
	assets: object = None  # AssetCollector when publishing: images become content-addressed copies
	page_url: object = None  # callable(page, record name or None) -> address or None, instead of the signed-in preview
	image_url: object = None  # callable(asset, width) -> address, instead of the signed-in preview
	_erp: tuple | None = None  # what ERPNext products show: (definition, values)
	font_url: object = None  # callable(sha256) -> address of an own font, likewise
	approved_only: bool = False  # leave out draft records, as the published website will
	link_token: object = None  # callable(page) -> signed preview token, for links between draft previews
	snapshot: dict | None = None  # the captured publication (public mode): media and collections come from it
	record: dict | None = None  # the collection record a detail page is showing
	detail_pages: dict = field(default_factory=dict)  # collection key -> (page name, route pattern)
	_assets_info: dict = field(default_factory=dict)
	_collections: dict | None = None
	_resolved: set = field(default_factory=set)
	_brand: dict = field(default_factory=dict)

	@classmethod
	def for_website(cls, website, mode="preview"):
		ctx = cls(website=website, tokens=load_tokens(website), mode=mode)
		if website:
			for p in frappe.get_all(
				"Studio Page",
				filters={"website": website.name},
				fields=["name", "route", "page_type", "content_type"],
			):
				if p.page_type == "Collection detail":
					if p.content_type:
						ctx.detail_pages[p.content_type] = (p.name, p.route)
					continue
				ctx.pages[p.name] = p.route
			for m in frappe.get_all(
				"Studio Menu",
				filters={"website": website.name},
				fields=["name", "location"],
				order_by="creation asc",
			):
				if m.location not in ctx.menus:
					ctx.menus[m.location] = frappe.get_all(
						"Studio Menu Item",
						filters={"parent": m.name, "parenttype": "Studio Menu"},
						fields=[
							"item_id",
							"label",
							"link_type",
							"page",
							"anchor",
							"url",
							"parent_item_id",
							"description",
							"badge_text",
							"icon",
							"opens_new_tab",
						],
						order_by="idx asc",
					)
		return ctx

	@property
	def lang(self) -> "language.Language":
		return language.of(self.website)

	# -- links

	@classmethod
	def for_snapshot(cls, snap: dict, mode: str = "public"):
		"""Context from a captured publication snapshot: no draft is read again while rendering."""
		website = frappe._dict(snap["website"])
		website["social_links"] = [frappe._dict(x) for x in snap["website"].get("social_links") or []]
		ctx = cls(website=website, tokens=snap["tokens"], mode=mode)
		ctx.snapshot = snap
		for p in snap["pages"]:
			if p.get("page_type") == "Collection detail":
				if p.get("content_type"):
					ctx.detail_pages[p["content_type"]] = (p["name"], p["route"])
			else:
				ctx.pages[p["name"]] = p["route"]
		ctx.menus = {loc: [frappe._dict(i) for i in items] for loc, items in snap["menus"].items()}
		return ctx

	def page_href(self, page: str, anchor: str | None = None) -> str | None:
		if page not in self.pages:
			return None
		if self.page_url:
			href = self.page_url(page, None)
			if not href:
				return None
		elif self.mode == "preview":
			href = f"/studio-preview/page/{page}"
			if self.link_token:
				href += f"?t={self.link_token(page)}"
		else:
			href = self.pages[page]
		return href + (f"#{anchor.lstrip('#')}" if anchor else "")

	def href(self, target) -> str | None:
		if not isinstance(target, dict):
			return None
		kind = target.get("type")
		if kind == "page":
			return self.page_href(target.get("page"), target.get("anchor"))
		if kind == "anchor" and target.get("anchor"):
			return "#" + str(target["anchor"]).lstrip("#")
		if kind == "url" and is_safe_url(target.get("url")):
			return target["url"].strip()
		return None

	def link_attrs(self, target) -> Markup:
		href = self.href(target)
		if not href:
			return Markup("")
		attrs = f'href="{escape(href)}"'
		if isinstance(target, dict) and target.get("new_tab"):
			attrs += ' target="_blank" rel="noopener noreferrer"'
		elif href.startswith(("http://", "https://")):
			attrs += ' rel="noopener noreferrer"'
		return Markup(attrs)

	def menu(self, location: str) -> list[dict]:
		if self.demo:

			def entry(label, children=(), icon=None, description=None):
				return {"label": label, "href": "#main", "new_tab": False, "description": description,
					"badge": None, "icon": icon, "children": list(children)}  # fmt: skip

			services = [
				entry("Consulting", icon="compass", description="Plan the right system for your team."),
				entry("Implementation", icon="layers", description="Set up, configure and launch."),
				entry("Support", icon="headset", description="Help from people who know your system."),
			]
			return [entry("Services", services), entry("About"), entry("Projects"), entry("Contact")]
		items = self.menus.get(location) or []
		out, by_id = [], {}
		for it in items:
			if it.link_type == "Page":
				href = self.page_href(it.page, it.anchor)
			elif it.link_type == "Anchor":
				href = "#" + (it.anchor or "").lstrip("#") if it.anchor else None
			elif it.link_type == "Heading":
				href = None
			else:
				href = it.url if is_safe_url(it.url) else None
			entry = {
				"label": it.label,
				"href": href,
				"new_tab": bool(it.opens_new_tab),
				"description": it.description,
				"badge": it.get("badge_text"),
				"icon": it.get("icon") if it.get("icon") in self.icons else None,
				"heading": it.link_type == "Heading",
				"children": [],
			}
			by_id[it.item_id] = entry
			parent = by_id.get(it.parent_item_id) if it.parent_item_id else None
			(parent["children"] if parent else out).append(entry)
		return out

	# -- media library images

	def asset_info(self, name: str) -> dict | None:
		if name in self._assets_info:
			return self._assets_info[name]
		info = None
		if self.snapshot is not None:
			info = (self.snapshot.get("assets") or {}).get(name)
		elif frappe.db.exists("Studio Asset", name):
			a = frappe.get_doc("Studio Asset", name)
			info = asset_snapshot(a)
		self._assets_info[name] = info
		return info

	def resolve_image(self, value):
		"""A studio://image value with a media library asset → src, srcset, size and alt for templates."""
		if not isinstance(value, dict) or not value.get("asset"):
			return value
		info = self.asset_info(value["asset"])
		if not info or not info.get("derivatives"):
			self.problems.append(
				{"message": f"An image from the media library ({value['asset']}) is missing."}
			)
			return {**value, "src": None}
		urls, vector = [], info["derivatives"][0].get("format") == "svg"
		for d in sorted(info["derivatives"], key=lambda d: d["width"]):
			if self.mode == "public":
				url = self.assets.add_private(d["sha256"], f"asset:{value['asset']}@{d['width']}")
			else:
				from abenext_studio.engine.media import preview_url

				url = (self.image_url or preview_url)(value["asset"], d["width"])
			urls.append((d["width"], url))
		src = next((u for w, u in reversed(urls) if w <= 1600), urls[0][1])
		resolved = {
			"src": src,
			"srcset": ", ".join(f"{u} {w}w" for w, u in urls) if len(urls) > 1 or not vector else None,
			"alt": (value.get("alt") or "").strip() or (info.get("alt") or ""),
			"decorative": bool(value.get("decorative")),
			"width": info.get("width"),
			"height": info.get("height"),
			"credit": info.get("credit"),
			"illustrative": bool(info.get("is_illustrative")),
			"focus": f"{info.get('focus_x', 50)}% {info.get('focus_y', 50)}%",
		}
		self._resolved.add(id(resolved))
		return resolved

	# -- collections

	def collections(self) -> dict:
		if self._collections is None:
			if self.snapshot is not None:
				self._collections = self.snapshot.get("collections") or {}
			else:
				from abenext_studio.engine import content as C

				self._collections = {}
				for ct in C.installed():
					self._collections[ct["key"]] = {**ct, "records": C.list_records(ct, ("Approved",)) if self.approved_only else C.list_records(ct)}
		return self._collections

	def erp_spot(self, kind: str, record: str):
		"""Price or stock from ERPNext for one product, or nothing (engine/erp_products.py)."""
		from abenext_studio.engine import erp_products

		if self._erp is None:
			d = self.snapshot.get("erp") if self.snapshot else erp_products.definition()
			self._erp = (d, erp_products.current(d))
		d, values = self._erp
		if not d or record not in d["items"]:
			return ""
		return erp_products.spot(kind, record, d, values, self.lang, self.mode == "public")

	def record_href(self, key: str, record: dict) -> str | None:
		detail = self.detail_pages.get(key)
		if not detail:
			return None
		page, pattern = detail
		if self.page_url:
			return self.page_url(page, record["name"])
		if self.mode == "preview":
			href = f"/studio-preview/page/{page}?record={record['name']}"
			if self.link_token:
				href += f"&t={self.link_token(page)}"
			return href
		return pattern.replace("{slug}", record["slug"])

	def item(self, key: str, record: dict) -> dict:
		"""What templates get for one record: common fields, the first image, its link and every field."""
		ct = self.collections().get(key) or {}
		values = record.get("values") or {}
		fields = []
		lists = {}
		first_image = None
		for f in ct.get("fields") or []:
			if f["fieldname"] in SEO_FIELDS:  # page details for search engines, never shown on the page
				continue
			value = values.get(f["fieldname"])
			entry = {"name": f["fieldname"], "label": f["label"], "type": f["fieldtype"], "value": value}
			if f["fieldtype"] == "Image":
				entry["value"] = self.resolve_image({"asset": value}) if value else None
				first_image = first_image or entry["value"]
			elif f["fieldtype"] == "Text Editor":
				entry["value"] = Markup(sanitize_rich_text(value)) if value else None
			elif f["fieldtype"] == "Link" and value:
				target = self.collections().get(f.get("options"))
				rec = next((r for r in (target or {}).get("records", []) if r["name"] == value), None)
				entry["value"] = rec["title"] if rec else None
				entry["href"] = self.record_href(target["key"], rec) if rec and target else None
			elif f["fieldtype"] == "Check":
				entry["value"] = bool(value)
			elif f["fieldtype"] == "Icon":
				entry["value"] = value if value in self.icons else None
			elif f["fieldtype"] == "List":
				entry["value"] = lists[f["fieldname"]] = self.list_items(f, value)
			fields.append(entry)
		return {
			"name": record["name"],
			"title": record["title"],
			"slug": record["slug"],
			"collection": ct.get("label"),
			"summary": values.get("summary"),
			"icon": values.get("icon") if values.get("icon") in self.icons else None,
			"image": first_image,
			"href": self.record_href(key, record),
			"fields": fields,
			"lists": lists,
			"values": values,
			# the product's own text wins over the price from ERPNext
			"price": values.get("price_text") or (self.erp_spot("price", record["name"]) if key == "studio.product" else None),
			"stock": self.erp_spot("stock", record["name"]) if key == "studio.product" else None,
			"unapproved": record.get("studio_status") != "Approved",
		}

	def list_items(self, field: dict, value) -> list[dict]:
		"""A List field's items for templates: pictures resolved, unknown icons dropped."""
		from abenext_studio.engine.content import list_schema

		schema, _errors = list_schema(field.get("options"))
		out = []
		for raw in value if isinstance(value, list) else []:
			if not isinstance(raw, dict):
				continue
			item = {}
			for f in schema.get("fields", []):
				v = raw.get(f["fieldname"]) or None
				if f["fieldtype"] == "Image":
					v = self.resolve_image({"asset": v}) if v else None
				elif f["fieldtype"] == "Icon":
					v = v if v in self.icons else None
				item[f["fieldname"]] = v
			out.append(item)
		return out

	def sample_item(self, i: int = 0) -> dict:
		"""Neutral placeholder record for component library previews (no website data)."""
		titles = ("First item", "Second item", "Third item")
		image = {
			"src": "/assets/abenext_studio/images/placeholders/landscape.svg",
			"alt": "",
			"decorative": True,
			"width": 1200,
			"height": 800,
		}
		return {
			"name": f"sample-{i}",
			"title": titles[i % 3],
			"slug": f"item-{i + 1}",
			"collection": "Collection",
			"summary": "A sentence or two that introduces this record.",
			"icon": ("sparkles", "layers", "target")[i % 3],
			"image": image,
			"href": "#main",
			"fields": [
				{
					"name": "body",
					"label": "Description",
					"type": "Text Editor",
					"value": Markup(
						"<p>The record's main text appears here, with paragraphs, lists and links.</p>"
					),
				},
				{"name": "client", "label": "Detail", "type": "Data", "value": "A short fact"},
				{"name": "challenge", "label": "Challenge", "type": "Text Editor", "value": Markup("<p>The problem this record solved, in a sentence or two.</p>")},
				{"name": "results", "label": "Results", "type": "Text Editor", "value": Markup("<p>What changed afterwards.</p>")},
			],
			"lists": {
				"steps": [
					{"title": "First step", "text": "What happened first.", "kind": "Plan", "icon": None},
					{"title": "Second step", "text": "What came next.", "kind": "Build", "icon": None},
					{"title": "Third step", "text": "How it finished.", "kind": "Launch", "icon": None},
				],
				"gallery": [],
			},
			"values": {},
			"unapproved": False,
		}

	def items(self, key: str, limit: int = 12) -> list[dict]:
		if self.demo:
			return [self.sample_item(i) for i in range(3)]
		ct = self.collections().get(key)
		if not ct:
			self.problems.append({"message": f"The collection {key} isn't installed."})
			return []
		return [self.item(key, r) for r in ct.get("records", [])[: max(1, min(int(limit or 12), 48))]]

	def site(self) -> dict:
		w = self.website
		if not w and self.demo:
			return {
				"name": "Your business", "home": "#main", "company": "Your business", "tagline": None,
				"email": "hello@example.com", "phone": "+1 555 0100", "whatsapp": None,
				"address": "1 Example Street", "year": datetime.date.today().year,
				"socials": [{"network": "Instagram", "url": "https://example.com", "icon": "instagram"}],
			}  # fmt: skip
		if not w:
			return {"name": "Website", "year": datetime.date.today().year, "socials": []}
		socials = []
		for s in w.get("social_links") or []:
			if is_safe_url(s.url):
				socials.append(
					{"network": s.network, "url": s.url, "icon": SOCIAL_ICONS.get(s.network, "globe")}
				)
		return {
			"name": w.website_name,
			"home": self.page_href(w.home_page) if w.home_page else None,
			"company": w.company_name or w.website_name,
			"tagline": w.tagline,
			"email": w.contact_email,
			"phone": w.contact_phone,
			"whatsapp": w.whatsapp,
			"address": w.address,
			"socials": socials,
			"year": datetime.date.today().year,
			"logo": self._brand_image("organization_logo", w),
			"logo_on_dark": self._brand_image("logo_on_dark", w),
		}

	def _brand_image(self, field: str, w):
		"""The website's own logo, for headers and footers without one of theirs."""
		if field not in self._brand:
			name = w.get(field)
			image = self.resolve_image({"asset": name}) if name and self.asset_info(name) else None
			if image and image.get("src"):
				image["alt"] = image.get("alt") or w.website_name
			self._brand[field] = image
		return self._brand[field]


# ---------------------------------------------------------------- sections


def _obj(value) -> dict:
	if not value:
		return {}
	if isinstance(value, dict):
		return value
	try:
		v = json.loads(value)
		return v if isinstance(v, dict) else {}
	except ValueError:
		return {}


def resolve_animation(component: Component, saved: dict) -> dict:
	"""target -> {"preset", "options"}; invalid saved settings fall back to the target default."""
	reg = get_registry()
	out = {}
	for name, target in component.targets.items():
		conf = saved.get(name) if isinstance(saved.get(name), dict) else {}
		preset_id = conf.get("preset") or target.get("default", NONE_PRESET)
		if preset_id not in target["allowed"]:
			preset_id = target.get("default", NONE_PRESET)
		preset = reg.preset(preset_id) if preset_id != NONE_PRESET else None
		if not preset:
			out[name] = {"preset": NONE_PRESET, "options": {}}
			continue
		options = S.apply_defaults(conf.get("options") or {}, preset.options_schema)
		if S.validate(options, preset.options_schema, "options"):
			options = preset.default_options()
		out[name] = {"preset": preset_id, "options": options, "kind": target.get("kind", "element")}
	return out


def render_section(ctx: RenderContext, row, index: int, heading: str = "h2") -> str:
	reg = get_registry()
	comp = reg.resolve(row.get("component"), row.get("component_version"))
	section_id = row.get("section_id") or f"s_{index}"
	if not comp:
		ctx.problems.append(
			{"section_id": section_id, "message": f"Component {row.get('component')} isn't installed."}
		)
		if ctx.mode != "preview":
			return ""
		return str(
			Markup(
				'<div class="stu-unavailable" data-stu-section="{0}"><strong>Unavailable component</strong>{1} isn\'t installed, so this section can\'t be shown or published. It is kept in the draft.</div>'
			).format(section_id, row.get("component"))
		)

	ctx.used_components[f"{comp.id}@{comp.major}"] = comp
	props = S.apply_defaults(_obj(row.get("props")), comp.props_schema)
	props = S.transform(props, comp.props_schema, "studio://rich-text", sanitize_rich_text)
	props = S.transform(props, comp.props_schema, "studio://image", ctx.resolve_image)
	style = S.apply_defaults(_obj(row.get("style")), comp.style_schema)
	if S.validate(style, comp.style_schema, "style"):
		style = S.apply_defaults(comp.manifest["defaults"].get("style") or {}, comp.style_schema)
	variant = row.get("variant") if row.get("variant") in comp.variant_ids else comp.variant_ids[0]
	responsive = _obj(row.get("responsive"))
	mobile_variant = responsive.get("mobile_variant")
	allowed_mobile = (comp.manifest.get("responsive") or {}).get("mobile_variants", [])
	mobile_variant = mobile_variant if mobile_variant in allowed_mobile else None
	hideable = (comp.manifest.get("responsive") or {}).get("hideable", {})
	hidden_m = {h for h in responsive.get("hide_on_mobile", []) if h in hideable}

	animation = resolve_animation(comp, _obj(row.get("animation")))
	for conf in animation.values():
		if conf["preset"] != NONE_PRESET:
			ctx.used_presets.add(conf["preset"])

	def anim(target: str) -> Markup:
		conf = animation.get(target)
		if not conf or conf["preset"] == NONE_PRESET:
			return Markup("")
		opts = escape(json.dumps(conf["options"], sort_keys=True, separators=(",", ":")))
		group = " data-stu-group" if conf.get("kind") == "group" else ""
		return Markup(f'data-stu-anim="{escape(conf["preset"])}" data-stu-opts="{opts}"{group}')

	def img(image, cls: str = "", sizes: str | None = None, eager: bool = False) -> Markup:
		if not isinstance(image, dict):
			return Markup("")
		resolved = id(image) in ctx._resolved
		if not image.get("src") or (not resolved and not is_public_image(image.get("src"))):
			return Markup("")
		alt = "" if image.get("decorative") else (image.get("alt") or "")
		if resolved:
			src = image["src"]
		else:
			src = ctx.assets.add_image(image["src"]) if ctx.assets is not None else image["src"]
		attrs = [f'src="{escape(src)}"', f'alt="{escape(alt)}"']
		if resolved and image.get("srcset"):
			attrs.append(f'srcset="{escape(image["srcset"])}"')
		if image.get("width") and image.get("height"):
			attrs.append(f'width="{int(image["width"])}" height="{int(image["height"])}"')
		attrs.append('loading="eager" fetchpriority="high"' if eager else 'loading="lazy"')
		attrs.append('decoding="async"')
		if cls:
			attrs.append(f'class="{escape(cls)}"')
		if sizes:
			attrs.append(f'sizes="{escape(sizes)}"')
		return Markup("<img " + " ".join(attrs) + ">")

	def icon(name, cls: str = "", label: str | None = None, size: int = 24) -> Markup:
		if ctx.lang.rtl and name in DIRECTIONAL:
			cls = f"{cls} stu-flip"
		return render_icon(name, cls, label, size) if name in ctx.icons else Markup("")

	variables = {
		"props": props,
		"style": style,
		"variant": variant,
		"section": {
			"id": section_id,
			"anchor": row.get("anchor"),
			"index": index,
			"heading": heading,
			"mobile_variant": mobile_variant,
		},
		"site": ctx.site(),
		"link": ctx.href,
		"link_attrs": ctx.link_attrs,
		"img": img,
		"icon": icon,
		"rich": lambda html: Markup(sanitize_rich_text(html)),
		"anim": anim,
		"word": ctx.lang.word,
		"form_questions": form_fields.questions,
		"form_files": {"count": form_fields.MAX_FILES, "mb": form_fields.MAX_FILE_MB, "kinds": form_fields.KIND_NAMES, "accept": form_fields.ACCEPT},
		"menu": ctx.menu,
		"hide_m": lambda name: "stu-hide-m" if name in hidden_m else "",
		"items": ctx.items,
		"record": ctx.record,
		"preview": ctx.mode == "preview",
	}
	try:
		inner = comp.template().render(**variables)
	except Exception as e:
		ctx.problems.append({"section_id": section_id, "message": f"{comp.id} couldn't render: {e}"})
		if ctx.mode != "preview":
			raise
		return str(
			Markup(
				'<div class="stu-unavailable" data-stu-section="{0}"><strong>This section couldn\'t be rendered</strong>{1}</div>'
			).format(section_id, str(e)[:200])
		)

	classes = [comp.css_class, f"{comp.css_class}--v-{variant}"]
	if mobile_variant:
		classes.append(f"{comp.css_class}--m-{mobile_variant}")
	for key, value in sorted(style.items()):
		name = key.replace("_", "-")
		if value is True:
			classes.append(f"{comp.css_class}--s-{name}")
		elif isinstance(value, str) and value:
			classes.append(f"{comp.css_class}--s-{name}-{value}")
	vis = row.get("visibility") or "All"
	if vis == "Desktop and tablet":
		classes.append("stu-vis-desktop")
	elif vis == "Mobile only":
		classes.append("stu-vis-mobile")
	anchor = row.get("anchor")
	id_attr = f' id="{escape(anchor)}"' if anchor else ""
	behaviour = f' data-stu-component="{escape(comp.id)}"' if comp.js else ""
	return (
		f'<div class="{escape(" ".join(classes))}"{id_attr} data-stu-section="{escape(section_id)}"{behaviour}>'
		f"{inner}</div>"
	)


# ---------------------------------------------------------------- page


@dataclass
class RenderedPage:
	html: str
	nonce: str
	problems: list


def _motion_meta(ctx: RenderContext) -> dict:
	reg = get_registry()
	presets = {}
	for pid in sorted(ctx.used_presets):
		p = reg.preset(pid)
		presets[pid] = {
			"loops": p.manifest["loops"],
			"mobile": (p.manifest.get("devices") or {}).get("mobile", {}),
		}
	return {"speed": ctx.tokens["motion"]["speed"], "presets": presets}


def _js_json(data) -> str:
	return (
		json.dumps(data, sort_keys=True)
		.replace("<", "\\u003c")
		.replace(">", "\\u003e")
		.replace("&", "\\u0026")
	)


HEAD_SCRIPT = (
	"(function(d){var r=d.documentElement,q=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)');"
	"if(q&&q.matches)return;r.classList.add('stu-motion-ready');"
	"setTimeout(function(){if(!(window.StudioMotion&&window.StudioMotion.started))r.classList.remove('stu-motion-ready');},2500);})(document);"
)


def head_script_hash() -> str:
	"""CSP source for the one inline script public pages carry (it switches motion styles on early)."""
	import base64
	import hashlib

	return "'sha256-" + base64.b64encode(hashlib.sha256(HEAD_SCRIPT.encode()).digest()).decode() + "'"


def build_bundle(ctx: RenderContext, extra_css: str = "", consent: bool = False) -> tuple[str, str]:
	"""(css, js) for everything the context rendered: theme, base, components, presets, runtime."""
	reg = get_registry()
	css = [
		fonts.css(ctx.tokens, ctx.assets, ctx.lang.companion(ctx.tokens), ctx.font_url),
		theme_css(ctx.lang.tokens(ctx.tokens)),
		_read_engine_file("runtime", "base.css"),
		_read_engine_file("motion", "core.css"),
	]
	js = []
	for key in sorted(ctx.used_components):
		comp = ctx.used_components[key]
		css.append(comp.css)
		if comp.js:
			js.append(_strip_js(comp.js))
	for pid in sorted(ctx.used_presets):
		preset = reg.preset(pid)
		if preset.css:
			css.append(preset.css)
	if consent:
		css.append(_read_engine_file("runtime", "consent.css"))
	css += [_read_engine_file("runtime", name) for name in ctx.lang.stylesheets(ctx.tokens)]
	if extra_css:
		css.append(extra_css)
	css_text = "\n".join(_strip_css(c) for c in css if c)
	preset_js = [_strip_js(reg.preset(pid).js) for pid in sorted(ctx.used_presets)]
	js_text = "\n".join(
		[
			f"window.StudioMotionMeta={_js_json(_motion_meta(ctx))};",
			*([f"window.StudioWords={_js_json(ctx.lang.script_words())};"] if ctx.lang.words else []),
			_strip_js(_read_engine_file("motion", "core.js")),
			*preset_js,
			*(
				[_strip_js(_read_engine_file("runtime", "forms.js"))]
				if any("forms" in c.capabilities for c in ctx.used_components.values())
				else []
			),
			*([_strip_js(_read_engine_file("runtime", "consent.js"))] if consent else []),
			*js,
			"if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',StudioMotion.start);}else{StudioMotion.start();}",
		]
	)
	return css_text, js_text


def _head(
	title: str, description: str | None, theme_color: str, lang: "language.Language", extra: str = "", icons: str = ""
) -> str:
	desc = f'<meta name="description" content="{escape(description)}">' if description else ""
	return (
		f'<!doctype html><html {lang.attributes}><head><meta charset="utf-8">'
		'<meta name="viewport" content="width=device-width, initial-scale=1">'
		f"<title>{escape(title)}</title>{desc}{extra}"
		+ (icons or '<link rel="icon" href="data:,">')
		+ f'<meta name="theme-color" content="{escape(theme_color)}">'
	)


def assemble(
	ctx: RenderContext,
	body: str,
	*,
	title: str,
	description: str | None,
	lang: "language.Language | None" = None,
	extra_css: str = "",
	extra_js: str = "",
) -> RenderedPage:
	"""Draft preview document: the CSS/JS the page uses, inlined under a per-response nonce."""
	nonce = secrets.token_urlsafe(18)
	lang = lang or ctx.lang
	css, js = build_bundle(ctx, extra_css)
	html = (
		_head(
			title,
			description,
			ctx.tokens["colors"]["brand"],
			lang,
			'<meta name="robots" content="noindex, nofollow">',
		)
		+ f'<script nonce="{nonce}">{HEAD_SCRIPT}</script>'
		+ f'<style nonce="{nonce}">'
		+ css.replace("</", "<\\/")
		+ "</style></head>"
		+ f'<body><a class="stu-skip" href="#main">{escape(lang.word("Skip to content"))}</a>{body}'
		+ f'<script nonce="{nonce}">'
		+ (js + extra_js).replace("</script", "<\\/script")
		+ "</script></body></html>"
	)
	return RenderedPage(html=html, nonce=nonce, problems=ctx.problems)


def public_document(
	body: str,
	*,
	title: str,
	description: str | None,
	theme_color: str,
	css_url: str,
	js_url: str,
	noindex: bool = False,
	canonical: str | None = None,
	lang: "language.Language | None" = None,
	head_extra: str = "",
	structured_data: str = "",
	icon_tags: str = "",
	consent: tuple[str, str] = ("", ""),
) -> str:
	"""Published page: external, content-addressed bundles; hashed inline scripts; no nonce.

	head_extra, structured_data and consent are trusted engine markup only (analytics tags and the cookie banner
	from engine/analytics.py, JSON-LD from engine/seo.py). The banner comes first, so keyboard users reach it first."""
	lang = lang or language.ENGLISH
	extra = '<meta name="robots" content="noindex">' if noindex else ""
	if canonical:
		extra += f'<link rel="canonical" href="{escape(canonical)}">'
	extra += f'<meta property="og:title" content="{escape(title)}">'
	if description:
		extra += f'<meta property="og:description" content="{escape(description)}">'
	if canonical:
		extra += f'<meta property="og:url" content="{escape(canonical)}">'
	extra += structured_data
	return (
		_head(title, description, theme_color, lang, extra, icon_tags)
		+ f"<script>{HEAD_SCRIPT}</script>"
		+ f'<link rel="stylesheet" href="{escape(css_url)}">{head_extra}</head>'
		+ f'<body><a class="stu-skip" href="#main">{escape(lang.word("Skip to content"))}</a>{consent[0]}{body}{consent[1]}'
		+ f'<script src="{escape(js_url)}" defer></script></body></html>'
	)


def page_title(page, website) -> str:
	from abenext_studio.engine.seo import page_title as seo_page_title

	return seo_page_title(page, website)


def place_sections(ctx: RenderContext, rows, skip=frozenset()) -> list[dict]:
	"""Render rows in order: [{section_id, place, html}]. Banner sections at the top go before <main> and
	contentinfo sections at the end go after it. Sections in `skip` keep their place but aren't rendered."""
	reg = get_registry()
	rendered = []
	first_heading_done = False
	for i, row in enumerate(rows):
		if row.get("hidden"):
			continue
		comp = reg.resolve(row.get("component"), row.get("component_version"))
		landmark = ((comp.manifest.get("a11y") or {}).get("landmark") if comp else None) or "none"
		heading = "h2"
		if (
			comp
			and not first_heading_done
			and "h1" in ((comp.manifest.get("a11y") or {}).get("heading_levels") or [])
		):
			heading, first_heading_done = "h1", True
		html = None if row.get("section_id") in skip else render_section(ctx, row, i, heading)
		rendered.append({"section_id": row.get("section_id"), "place": "main", "html": html, "landmark": landmark})
	start = 0
	while start < len(rendered) and rendered[start]["landmark"] == "banner":
		rendered[start]["place"] = "before"
		start += 1
	end = len(rendered)
	while end > start and rendered[end - 1]["landmark"] == "contentinfo":
		rendered[end - 1]["place"] = "after"
		end -= 1
	return rendered


def join_sections(rendered: list[dict]) -> str:
	parts = {place: "".join(r["html"] or "" for r in rendered if r["place"] == place) for place in ("before", "main", "after")}
	return f'{parts["before"]}<main id="main" tabindex="-1">{parts["main"]}</main>{parts["after"]}'


def render_sections(ctx: RenderContext, rows) -> str:
	return join_sections(place_sections(ctx, rows))


def page_context(page, mode: str = "preview", link_token=None, record: str | None = None, **options) -> tuple:
	"""(render context, page title) for a page document. `options` set other fields of the context."""
	website = frappe.get_doc("Studio Website", page.website)
	ctx = RenderContext.for_website(website, mode=mode)
	ctx.link_token = link_token
	for key, value in options.items():
		setattr(ctx, key, value)
	title = page_title(page.as_dict(), website)
	if page.page_type == "Collection detail" and page.content_type:
		records = (ctx.collections().get(page.content_type) or {}).get("records") or []
		chosen = next((r for r in records if r["name"] == record), None) or (records[0] if records else None)
		if chosen:
			ctx.record = ctx.item(page.content_type, chosen)
			title = f"{chosen['title']} · {website.website_name}"
	return ctx, title


def render_page(
	page, mode: str = "preview", link_token=None, record: str | None = None, **options
) -> RenderedPage:
	"""Draft preview of a page (publishing renders from a snapshot instead, see engine/publish.py).

	A collection detail page shows `record` (or the collection's first record) in place of {slug}."""
	ctx, title = page_context(page, mode, link_token, record, **options)
	rows = blocks.page_rows(page)
	body = render_sections(ctx, rows)
	return assemble(ctx, body, title=title, description=page.seo_description)


def render_component_demo(
	component: Component, variant: str | None = None, neutral: bool = False
) -> RenderedPage:
	"""A component on its own with its default content, for library previews and thumbnails.

	``neutral`` uses the engine's default theme and no website data, so thumbnails look the same on
	every site."""
	website_name = None if neutral else frappe.db.get_value("Studio Website", {}, "name")
	website = frappe.get_doc("Studio Website", website_name) if website_name else None
	ctx = RenderContext.for_website(website, mode="preview")
	ctx.demo = website is None
	row = component.default_section()
	if variant in component.variant_ids:
		row["variant"] = variant
	row["section_id"] = "s_demo"
	if component.id in DETAIL_COMPONENTS:
		ctx.record = ctx.sample_item(0)
	elif component.id == "collection.cards" and not website:
		ctx.demo = True
	heading = "h1" if "h1" in ((component.manifest.get("a11y") or {}).get("heading_levels") or []) else "h2"
	body = '<main id="main" tabindex="-1">' + render_section(ctx, row, 0, heading) + "</main>"
	return assemble(ctx, body, title=f"{component.manifest['name']} · preview", description=None)
