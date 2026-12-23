"""Draft preview pages served under /studio-preview/ (registered with Frappe's page_renderer hook).

Only signed-in users with Studio access can see these pages; everyone else gets "not found", so drafts
are never public and their names aren't confirmed. Responses are never cached or indexed and carry a
strict Content Security Policy: inline styles and scripts run only with a per-response nonce, images load
only from this site, and the page can be framed only by Studio itself.

Paths:
  /studio-preview/page/<page name>?t=<token>    a draft page (signed link, see engine/preview_tokens.py)
                                                (&editor=1: the visual editor's canvas)
  /studio-preview/version/<revision>?t=<token> a saved version of a page, as it would look with today's design
  /studio-preview/pub/<seq>?route=/x&t=<token>  a page of a retained publication, exactly as published
  /studio-preview/component/<id>?variant=<v>    a component with its default content
                                                (&theme=default: engine theme, for thumbnails)
  /studio-preview/thumb/<id>                    a component's library thumbnail (preview.webp)
  /studio-preview/brand/sample                  the Branding screen's sample page
  /studio-preview/motion/<preset>?options=<json> a live demo of an animation preset
  /studio-preview/template/<id>?page=<key>&record=<slug>  a page of a template package, before installing it
  /studio-preview/start/draft?page=<key>                 a page of the website the start wizard is preparing
  /studio-preview/template-media/<id>?file=<name>         a picture that template uses
  /studio-preview/media/<asset>?w=<width>       a media library image size (drafts, previews, the shell)
  /studio-preview/font/<sha256>                 a file of one of the business's own fonts

A collection detail page previews `&record=<record name>` (or the collection's first record).

Draft pages and publications additionally need a signed, expiring link issued to the same user; component
and motion demos and templates contain no website content and need only the session.
"""

import json

import frappe
from markupsafe import Markup
from werkzeug.wrappers import Response

from abenext_studio.engine import preview_tokens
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


def _message(status: int, title: str, text: str) -> Response:
	body = (
		"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
		f"<meta name=robots content='noindex, nofollow'><title>{title}</title></head>"
		"<body style='font-family:system-ui,sans-serif;display:grid;place-items:center;min-height:90vh;margin:0;color:#0f172a'>"
		f"<main style='max-width:440px;padding:24px;text-align:center'><h1 style='font-size:24px'>{title}</h1>"
		f"<p style='color:#475569;line-height:1.6'>{text}</p></main></body></html>"
	)
	return Response(
		body,
		status=status,
		mimetype="text/html",
		headers=_headers(
			{
				"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'"
			}
		),
	)


def _token_error(exc) -> Response:
	if isinstance(exc, preview_tokens.PreviewTokenExpired):
		return _message(
			403,
			"This preview link has expired",
			"Preview links last a short time. Open the preview again from Abenext Studio.",
		)
	return _not_found()


def _html(rendered) -> Response:
	return Response(
		rendered.html,
		status=200,
		mimetype="text/html",
		headers=_headers({"Content-Security-Policy": csp(rendered.nonce)}),
	)


def media_response(name: str) -> Response:
	"""One stored size of a media library picture. The caller has checked who may see it."""
	from abenext_studio.engine import media

	asset = frappe.get_doc("Studio Asset", name)
	try:
		width = int(frappe.form_dict.get("w") or 0)
	except ValueError:
		width = 0
	size = media.pick(asset.derivatives, width)
	if not size:
		return _not_found()
	try:
		data = media.read_private(size.sha256)
	except media.MediaError:
		return _not_found()
	return Response(
		data,
		status=200,
		mimetype=media.PRIVATE_TYPES[media.private_ext(size.sha256)],
		headers=_headers(
			{
				"Cache-Control": "private, max-age=300",
				"Content-Security-Policy": "default-src 'none'; sandbox",
				"ETag": f'"{size.sha256}"',
			}
		),
	)


def font_response(sha: str) -> Response:
	"""One of the business's own font files. The caller has checked who may see it."""
	from abenext_studio.engine import media

	if not frappe.db.exists("Studio Font File", {"sha256": sha}):
		return _not_found()
	try:
		data = media.read_private(sha)
	except media.MediaError:
		return _not_found()
	return Response(
		data,
		status=200,
		mimetype="font/woff2",
		headers=_headers({"Cache-Control": "private, max-age=86400", "Content-Security-Policy": "default-src 'none'; sandbox"}),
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
			if kind == "version":
				return self.version(ident)
			if kind == "component":
				return self.component(ident)
			if kind == "thumb":
				return self.thumb(ident)
			if kind == "pub":
				return self.publication(ident)
			if kind == "motion":
				return self.motion(ident)
			if kind == "media":
				return self.media(ident)
			if kind == "font":
				return font_response(ident)
			if kind == "brand" and ident == "sample":
				return self.brand_sample()
			if kind == "template":
				return self.template(ident)
			if kind == "start" and ident == "draft":
				return self.start()
			if kind == "template-media":
				return self.template_media(ident)
		except frappe.DoesNotExistError:
			pass
		return _not_found()

	def page(self, name: str) -> Response:
		if not frappe.db.exists("Studio Page", name) or not frappe.has_permission(
			"Studio Page", "read", name
		):
			return _not_found()
		try:
			preview_tokens.verify(frappe.form_dict.get("t"), "draft", name)
		except (preview_tokens.PreviewTokenInvalid, preview_tokens.PreviewTokenExpired) as e:
			return _token_error(e)
		if frappe.form_dict.get("editor"):
			from abenext_studio.engine import canvas

			return _html(canvas.document(frappe.get_doc("Studio Page", name), frappe.form_dict.get("record")))
		user = frappe.session.user
		return _html(
			render_page(
				frappe.get_doc("Studio Page", name),
				link_token=lambda page: preview_tokens.make("draft", page, user=user),
				record=frappe.form_dict.get("record"),
			)
		)

	def version(self, name: str) -> Response:
		from abenext_studio.engine import history

		rev = frappe.db.get_value("Studio Revision", name, ["ref_doctype", "ref_name", "data"], as_dict=True)
		if (
			not rev
			or rev.ref_doctype != "Studio Page"
			or not frappe.db.exists("Studio Page", rev.ref_name)
			or not frappe.has_permission("Studio Page", "read", rev.ref_name)
		):
			return _not_found()
		try:
			preview_tokens.verify(frappe.form_dict.get("t"), "version", name)
		except (preview_tokens.PreviewTokenInvalid, preview_tokens.PreviewTokenExpired) as e:
			return _token_error(e)
		page = frappe.get_doc("Studio Page", rev.ref_name)
		history.put(page, json.loads(rev.data or "{}"))
		return _html(render_page(page))

	def brand_sample(self) -> Response:
		from abenext_studio.engine import brand_sample, canvas

		website_name = frappe.db.get_value("Studio Website", {}, "name")
		ctx = RenderContext.for_website(frappe.get_doc("Studio Website", website_name) if website_name else None)
		return _html(
			assemble(
				ctx,
				brand_sample.body(),
				title="Brand sample",
				description=None,
				extra_css=brand_sample.CSS,
				extra_js=canvas.script({}),
			)
		)

	def template(self, template_id: str) -> Response:
		from abenext_studio.engine import template_preview

		pkg = template_preview.load(template_id)
		if not pkg:
			return _not_found()
		rendered = template_preview.render(
			pkg, frappe.form_dict.get("page") or "home", frappe.form_dict.get("record")
		)
		return _html(rendered) if rendered else _not_found()

	def start(self) -> Response:
		"""The template with the start wizard's answers so far. Nothing is created."""
		from abenext_studio.engine import start, template_preview

		pkg = start.current_package() if has_capability("administer") else None
		if not pkg:
			return _not_found()
		form = frappe.form_dict
		rendered = template_preview.render(pkg, form.get("page") or "home", form.get("record"), start.PREVIEW)
		return _html(rendered) if rendered else _not_found()

	def template_media(self, template_id: str) -> Response:
		from abenext_studio.engine import template_preview

		pkg = template_preview.load(template_id)
		path = template_preview.picture_path(pkg, frappe.form_dict.get("file") or "") if pkg else None
		if not path:
			return _not_found()
		with open(path, "rb") as f:
			data = f.read()
		return Response(
			data,
			status=200,
			mimetype=template_preview.CONTENT_TYPES[path[path.rindex(".") :].lower()],
			headers=_headers(
				{"Cache-Control": "private, max-age=300", "Content-Security-Policy": "default-src 'none'; sandbox"}
			),
		)

	def media(self, name: str) -> Response:
		"""A private image size. Only Studio users get here; visitors and other users get "not found"."""
		if not frappe.db.exists("Studio Asset", name) or not frappe.has_permission(
			"Studio Asset", "read", name
		):
			return _not_found()
		return media_response(name)

	def publication(self, seq: str) -> Response:
		from abenext_studio.engine.public_runtime import public_csp, read_publication_page
		from abenext_studio.engine.publish import read_manifest

		if not seq.isdigit() or not frappe.has_permission("Studio Publication", "read"):
			return _not_found()
		name = frappe.db.get_value(
			"Studio Publication", {"seq": int(seq), "status": ["in", ("Live", "Superseded", "Ready")]}
		)
		if not name:
			return _not_found()
		try:
			preview_tokens.verify(frappe.form_dict.get("t"), f"publication:{seq}", None)
		except (preview_tokens.PreviewTokenInvalid, preview_tokens.PreviewTokenExpired) as e:
			return _token_error(e)
		pub = frappe.get_doc("Studio Publication", name)
		route = frappe.form_dict.get("route") or "/"
		html = read_publication_page(pub, route)
		if html is None:
			return _not_found()
		csp = public_csp(read_manifest(pub).get("csp_script_hashes") or []).replace(
			"frame-ancestors 'none'", "frame-ancestors 'self'"
		)
		html = html.replace(b"<head>", b'<head><meta name="robots" content="noindex, nofollow">', 1)
		return Response(
			html, status=200, mimetype="text/html", headers=_headers({"Content-Security-Policy": csp})
		)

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
.stu-motion-demo .d-path { width: min(90vw, 480px); }
.stu-motion-demo .d-path path { stroke: var(--stu-brand); stroke-width: 2; stroke-linecap: round; }
.stu-motion-demo .d-path circle { fill: var(--stu-brand); }
.stu-motion-demo .d-tab { position: relative; overflow: hidden; padding: 10px 18px; border: 1px solid var(--stu-border); border-radius: var(--stu-r-md); background: var(--stu-surface); font: inherit; font-weight: 600; }
.stu-motion-demo .d-tab[aria-selected="true"] { border-color: var(--stu-brand); }
.stu-motion-demo .d-tab i { position: absolute; left: 0; right: 0; bottom: 0; height: 3px; background: var(--stu-brand); }
.stu-motion-demo .d-app { width: min(90vw, 420px); }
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
		"path-draw": Markup(
			'<svg class="d-path" viewBox="0 0 400 160" fill="none" aria-hidden="true" {0}><path d="M10 140 C 120 140, 150 40, 220 60 S 330 20, 390 16" data-stu-draw data-stu-track/><path d="M40 156 C 150 150, 200 90, 260 96 S 350 60, 396 56" data-stu-draw/><circle r="5" cx="10" cy="140" data-stu-signal/></svg>'
		).format(attrs),
		"scene-cycle": Markup(
			'<div class="d-cycle" {0}><div class="d-row"><button type="button" role="tab" aria-selected="true" class="d-tab">One<i data-stu-cycle-bar></i></button><button type="button" role="tab" aria-selected="false" class="d-tab">Two<i data-stu-cycle-bar></i></button><button type="button" role="tab" aria-selected="false" class="d-tab">Three<i data-stu-cycle-bar></i></button></div></div>'
		).format(attrs),
		"demo-sequence": Markup(
			'<div class="stu-app d-app" {0}><div class="stu-app__scene"><ul class="stu-app__rows"><li class="stu-app__row" data-stu-step><div><b>First item</b></div><span class="stu-app__val">120</span><span class="stu-st stu-st--ok"><span class="stu-st__wait">Checking</span><span class="stu-st__done">Done</span></span></li><li class="stu-app__row" data-stu-step><div><b>Second item</b></div><span class="stu-app__val">85</span><span class="stu-st stu-st--review"><span class="stu-st__wait">Checking</span><span class="stu-st__done">Review</span></span></li></ul><p data-stu-type>A short message types itself here.</p></div><p class="stu-app__note" data-stu-replay-slot></p></div>'
		).format(attrs),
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
