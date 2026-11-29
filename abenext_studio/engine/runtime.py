"""Draft preview pages served under /studio-preview/ (registered with Frappe's page_renderer hook).

Only signed-in users with Studio access can see these pages; everyone else gets "not found", so drafts
are never public and their names aren't confirmed. Responses are never cached or indexed and carry a
strict Content Security Policy: inline styles and scripts run only with a per-response nonce, images load
only from this site, and the page can be framed only by Studio itself.

Paths:
  /studio-preview/page/<page name>              a draft page
  /studio-preview/component/<id>?variant=<v>    a component with its default content
                                                (&theme=default: engine theme, for thumbnails)
  /studio-preview/thumb/<id>                    a component's library thumbnail (preview.webp)
  /studio-preview/motion/<preset>?options=<json> a live demo of an animation preset

Milestone 1.4 adds signed, time-limited preview links (HMAC) on top of this session check.
"""

import json

import frappe
from markupsafe import Markup
from werkzeug.wrappers import Response

from abenext_studio.engine import schema as S
from abenext_studio.engine.registry import get_registry
from abenext_studio.engine.render import RenderContext, assemble, render_component_demo, render_page
from abenext_studio.permissions import has_capability

PREFIX = "studio-preview"


def csp(nonce: str) -> str:
	return (
		"default-src 'none'; "
		f"script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
		"img-src 'self' data:; font-src 'self'; connect-src 'none'; "
		"base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
	)


def _headers(extra=None) -> dict:
	headers = {
		"Cache-Control": "no-store, private",
		"X-Robots-Tag": "noindex, nofollow",
		"X-Content-Type-Options": "nosniff",
		"Referrer-Policy": "same-origin",
	}
	headers.update(extra or {})
	return headers


def _not_found() -> Response:
	return Response("Not found", status=404, mimetype="text/plain", headers=_headers())


def _html(rendered) -> Response:
	return Response(
		rendered.html,
		status=200,
		mimetype="text/html",
		headers=_headers({"Content-Security-Policy": csp(rendered.nonce)}),
	)


class StudioPreviewRenderer:
	def __init__(self, path=None, http_status_code=None):
		self.path = (path or "").strip("/ ")

	def can_render(self) -> bool:
		return self.path == PREFIX or self.path.startswith(PREFIX + "/")

	def render(self) -> Response:
		if frappe.session.user == "Guest" or not has_capability("open_studio"):
			return _not_found()
		parts = self.path.split("/")
		if len(parts) != 3:
			return _not_found()
		kind, ident = parts[1], parts[2]
		try:
			if kind == "page":
				return self.page(ident)
			if kind == "component":
				return self.component(ident)
			if kind == "thumb":
				return self.thumb(ident)
			if kind == "motion":
				return self.motion(ident)
		except frappe.DoesNotExistError:
			pass
		return _not_found()

	def page(self, name: str) -> Response:
		if not frappe.db.exists("Studio Page", name) or not frappe.has_permission(
			"Studio Page", "read", name
		):
			return _not_found()
		return _html(render_page(frappe.get_doc("Studio Page", name)))

	def component(self, component_id: str) -> Response:
		comp = get_registry().latest(component_id)
		if not comp:
			return _not_found()
		neutral = frappe.form_dict.get("theme") == "default"
		return _html(render_component_demo(comp, frappe.form_dict.get("variant"), neutral=neutral))

	def thumb(self, component_id: str) -> Response:
		comp = get_registry().latest(component_id)
		if not comp or not comp.preview:
			return _not_found()
		with open(comp.preview, "rb") as f:
			data = f.read()
		return Response(
			data,
			status=200,
			mimetype="image/webp",
			headers=_headers({"Cache-Control": "private, max-age=300"}),
		)

	def motion(self, preset_id: str) -> Response:
		preset = get_registry().preset(preset_id)
		if not preset:
			return _not_found()
		options = {}
		raw = frappe.form_dict.get("options")
		if raw:
			try:
				options = json.loads(raw)
			except ValueError:
				options = {}
		options = S.apply_defaults(options if isinstance(options, dict) else {}, preset.options_schema)
		if S.validate(options, preset.options_schema, "options"):
			options = preset.default_options()
		website_name = frappe.db.get_value("Studio Website", {}, "name")
		website = frappe.get_doc("Studio Website", website_name) if website_name else None
		ctx = RenderContext.for_website(website)
		ctx.used_presets.add(preset_id)
		body = motion_demo(preset, options)
		return _html(
			assemble(
				ctx, body, title=f"{preset.manifest['name']} · preview", description=None, extra_css=DEMO_CSS
			)
		)


DEMO_CSS_CLASS = "stu-motion-demo"
DEMO_CSS = """
body { background: var(--stu-surface-alt); }
.stu-motion-demo { display: grid; place-items: center; min-height: 100vh; padding: 24px; overflow: hidden; }
.stu-motion-demo .d-row { display: flex; gap: 14px; }
.stu-motion-demo .d-card { width: 64px; height: 76px; border-radius: var(--stu-r-md); background: var(--stu-surface); border: 1px solid var(--stu-border); box-shadow: var(--stu-shadow-sm); }
.stu-motion-demo .d-accent { background: var(--stu-surface-tint); border-color: var(--stu-brand); }
.stu-motion-demo .d-number { font-family: var(--stu-font-heading); font-size: 56px; font-weight: 800; color: var(--stu-brand); }
.stu-motion-demo .d-words { font-family: var(--stu-font-heading); font-size: 30px; font-weight: 700; }
.stu-motion-demo .d-words [data-stu-item] { color: var(--stu-brand); }
.stu-motion-demo .d-mq { width: 100%; }
.stu-motion-demo .d-pill { padding: 8px 16px; border-radius: 999px; background: var(--stu-surface); border: 1px solid var(--stu-border); white-space: nowrap; font-weight: 600; }
"""


def motion_demo(preset, options: dict) -> str:
	"""Neutral demo markup for a preset, using the engine's base styles."""
	attrs = Markup('data-stu-anim="{0}" data-stu-opts="{1}"').format(
		preset.id, json.dumps(options, sort_keys=True, separators=(",", ":"))
	)
	group = Markup(" data-stu-group") if "group" in preset.manifest["targets"] else Markup("")
	demos = {
		"reveal": Markup(
			'<div class="d-row" {0}{1}><div class="d-card" data-stu-item></div><div class="d-card d-accent" data-stu-item></div><div class="d-card" data-stu-item></div></div>'
		).format(attrs, group),
		"hover-lift": Markup(
			'<div class="d-row" {0}{1}><div class="d-card" data-stu-item tabindex="0"></div><div class="d-card d-accent" data-stu-item tabindex="0"></div><div class="d-card" data-stu-item tabindex="0"></div></div>'
		).format(attrs, group),
		"counter": Markup('<p class="d-number"><span {0}>1,250</span></p>').format(attrs),
		"rotator": Markup(
			'<p class="d-words">Made <span {0}{1}><span data-stu-item>fresh</span><span data-stu-item>daily</span><span data-stu-item>by hand</span></span></p>'
		).format(attrs, group),
		"marquee": Markup(
			'<div class="d-mq" {0}{1}><span class="d-pill" data-stu-item>Item one</span><span class="d-pill" data-stu-item>Item two</span><span class="d-pill" data-stu-item>Item three</span><span class="d-pill" data-stu-item>Item four</span><span class="d-pill" data-stu-item>Item five</span></div>'
		).format(attrs, group),
	}
	inner = demos.get(preset.id) or Markup(
		'<div class="d-row" {0}{1}><div class="d-card" data-stu-item></div></div>'
	).format(attrs, group)
	return str(
		Markup('<main id="main" class="{0}" data-stu-section="s_demo">{1}</main>').format(
			DEMO_CSS_CLASS, inner
		)
	)
