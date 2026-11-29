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

from abenext_studio.engine import schema as S
from abenext_studio.engine.icons import icon_names, render_icon
from abenext_studio.engine.registry import NONE_PRESET, Component, get_registry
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

	@classmethod
	def for_website(cls, website, mode="preview"):
		ctx = cls(website=website, tokens=load_tokens(website), mode=mode)
		if website:
			for p in frappe.get_all(
				"Studio Page", filters={"website": website.name}, fields=["name", "route"]
			):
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
							"opens_new_tab",
						],
						order_by="idx asc",
					)
		return ctx

	# -- links

	def page_href(self, page: str, anchor: str | None = None) -> str | None:
		if page not in self.pages:
			return None
		href = f"/studio-preview/page/{page}" if self.mode == "preview" else self.pages[page]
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
			labels = ("Home", "About", "Services", "Contact")
			return [
				{"label": x, "href": "#main", "new_tab": False, "description": None, "children": []}
				for x in labels
			]
		items = self.menus.get(location) or []
		out, by_id = [], {}
		for it in items:
			if it.link_type == "Page":
				href = self.page_href(it.page, it.anchor)
			elif it.link_type == "Anchor":
				href = "#" + (it.anchor or "").lstrip("#") if it.anchor else None
			else:
				href = it.url if is_safe_url(it.url) else None
			entry = {
				"label": it.label,
				"href": href,
				"new_tab": bool(it.opens_new_tab),
				"description": it.description,
				"children": [],
			}
			by_id[it.item_id] = entry
			parent = by_id.get(it.parent_item_id) if it.parent_item_id else None
			(parent["children"] if parent else out).append(entry)
		return out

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
		}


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
		if not isinstance(image, dict) or not is_public_image(image.get("src")):
			return Markup("")
		alt = "" if image.get("decorative") else (image.get("alt") or "")
		attrs = [f'src="{escape(image["src"])}"', f'alt="{escape(alt)}"']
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
		"menu": ctx.menu,
		"hide_m": lambda name: "stu-hide-m" if name in hidden_m else "",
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


def assemble(
	ctx: RenderContext,
	body: str,
	*,
	title: str,
	description: str | None,
	lang: str = "en",
	extra_css: str = "",
) -> RenderedPage:
	"""Wrap rendered sections in a complete document with only the CSS/JS the page uses."""
	reg = get_registry()
	nonce = secrets.token_urlsafe(18)
	css = [
		theme_css(ctx.tokens),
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
	if extra_css:
		css.append(extra_css)
	css = [_strip_css(c) for c in css if c]
	preset_js = [_strip_js(reg.preset(pid).js) for pid in sorted(ctx.used_presets)]
	head_script = (
		"(function(d){var r=d.documentElement,q=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)');"
		"if(q&&q.matches)return;r.classList.add('stu-motion-ready');"
		"setTimeout(function(){if(!(window.StudioMotion&&window.StudioMotion.started))r.classList.remove('stu-motion-ready');},2500);})(document);"
	)
	runtime = "\n".join(
		[
			f"window.StudioMotionMeta={_js_json(_motion_meta(ctx))};",
			_strip_js(_read_engine_file("motion", "core.js")),
			*preset_js,
			*js,
			"if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',StudioMotion.start);}else{StudioMotion.start();}",
		]
	)
	robots = '<meta name="robots" content="noindex, nofollow">' if ctx.mode == "preview" else ""
	desc = f'<meta name="description" content="{escape(description)}">' if description else ""
	html = (
		f'<!doctype html><html lang="{escape(lang)}"><head><meta charset="utf-8">'
		'<meta name="viewport" content="width=device-width, initial-scale=1">'
		f"<title>{escape(title)}</title>{desc}{robots}"
		'<link rel="icon" href="data:,">'
		f'<meta name="theme-color" content="{escape(ctx.tokens["colors"]["brand"])}">'
		f'<script nonce="{nonce}">{head_script}</script>'
		f'<style nonce="{nonce}">' + "\n".join(css).replace("</", "<\\/") + "</style></head>"
		f'<body><a class="stu-skip" href="#main">Skip to content</a>{body}'
		f'<script nonce="{nonce}">' + runtime.replace("</script", "<\\/script") + "</script></body></html>"
	)
	return RenderedPage(html=html, nonce=nonce, problems=ctx.problems)


def render_sections(ctx: RenderContext, rows) -> str:
	"""Render rows, placing banner sections before <main> and contentinfo sections after it."""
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
		rendered.append((landmark, render_section(ctx, row, i, heading)))
	start = 0
	while start < len(rendered) and rendered[start][0] == "banner":
		start += 1
	end = len(rendered)
	while end > start and rendered[end - 1][0] == "contentinfo":
		end -= 1
	before = "".join(h for _l, h in rendered[:start])
	main = "".join(h for _l, h in rendered[start:end])
	after = "".join(h for _l, h in rendered[end:])
	return f'{before}<main id="main" tabindex="-1">{main}</main>{after}'


def render_page(page, mode: str = "preview") -> RenderedPage:
	website = frappe.get_doc("Studio Website", page.website)
	ctx = RenderContext.for_website(website, mode=mode)
	rows = [s.as_dict() for s in page.sections]
	body = render_sections(ctx, rows)
	if page.seo_title:
		title = page.seo_title
	elif page.route == "/":
		title = website.website_name + (f" · {website.tagline}" if website.tagline else "")
	else:
		title = f"{page.title} · {website.website_name}"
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
	heading = "h1" if "h1" in ((component.manifest.get("a11y") or {}).get("heading_levels") or []) else "h2"
	body = '<main id="main" tabindex="-1">' + render_section(ctx, row, 0, heading) + "</main>"
	return assemble(ctx, body, title=f"{component.manifest['name']} · preview", description=None)
