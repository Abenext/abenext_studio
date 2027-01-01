"""Publishing, rollback and publication integrity (architecture §13, D15, C8, C10).

Publish
    lease → fence → capture (one consistent read of every draft that goes live) → validate (nothing public
    changes on a blocking error) → render every route from the snapshot to an immutable artifact → Ready →
    compare-and-swap the live pointer. A failure at any step marks the publication Failed and leaves the live
    website exactly as it was.

Artifact (private, never served as static files)
    sites/<site>/private/files/studio/publications/<website>/<seq>/
        manifest.json           routes, checksums, bundle and asset list, engine and component versions
        routes/<sha>.html.gz    one pre-rendered page per route (gzip with a fixed timestamp: deterministic)
        404.html.gz             the not-found page
        snapshot.json.gz        the captured draft state (for audit and restore)
    It is written to a temporary folder and renamed into place in one step; an existing publication folder is
    never written again. CSS/JS bundles and images are public, content-addressed files (engine/assets.py).

Rollback
    lease → fence → integrity check of the target artifact (manifest checksum, every route file, every
    public file) → the same compare-and-swap switch. It never re-renders, so it shows exactly what was
    published even after the app or a component has changed.
"""

import gzip
import hashlib
import json
import os
import secrets
import shutil
import traceback
from html import escape

import frappe
from frappe import _
from frappe.utils import now_datetime

from abenext_studio.engine import blocks, brand, erp_products, fonts, language, leases, leftovers, redirects, robots
from abenext_studio.engine import schema as S
from abenext_studio.engine import seo, storage
from abenext_studio.engine.assets import AssetCollector, AssetError, resolve_source
from abenext_studio.engine.assets import verify as verify_asset
from abenext_studio.engine.registry import DETAIL_COMPONENTS, ENGINE_VERSION, get_registry
from abenext_studio.engine.render import (
	RenderContext,
	asset_snapshot,
	build_bundle,
	head_script_hash,
	page_title,
	public_document,
	render_sections,
)
from abenext_studio.engine.revisions import keep_published
from abenext_studio.engine.routing import RouteError, check_route, detail_route, validate_route_format
from abenext_studio.engine.sections import check_animation, check_responsive
from abenext_studio.engine.theme import collect_errors, contrast_report, default_tokens
from abenext_studio.licensing.licence import licensed

SECTION_KEYS = (
	"section_id", "label", "component", "component_version", "variant", "anchor", "visibility", "hidden",
	"props", "style", "animation", "responsive",
)  # fmt: skip
MENU_ITEM_KEYS = (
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
)
WEBSITE_KEYS = (
	"name", "website_name", "language", "company_name", "tagline", "primary_domain", "contact_email", "contact_phone",
	"whatsapp", "address", "home_page", "public_routing",
	"analytics_provider", "analytics_domain", "analytics_host", "analytics_id",
	"consent_text", "consent_page", "engage_enabled", "engage_host", "engage_key", "title_suffix", "organization_logo",
	"logo_on_dark", "favicon",
	"robots_txt",
)  # fmt: skip

# Test hooks (tests only): called with the publication name at the named stage.
TEST_HOOKS: dict = {}
MAX_RECORDS = 10_000  # approved records of one collection


class PublishValidationError(frappe.ValidationError):
	pass


class PublishError(frappe.ValidationError):
	pass


class PublicationIntegrityError(frappe.ValidationError):
	pass


def publications_root() -> str:
	return os.path.join(storage.private_root(), "publications")


def publication_dir(website: str, seq: int) -> str:
	return os.path.join(publications_root(), website, str(int(seq)))


def _hook(stage: str, publication: str):
	fn = TEST_HOOKS.get(stage)
	if fn:
		fn(publication)


# ---------------------------------------------------------------- capture


def _json_obj(value) -> dict:
	if not value:
		return {}
	if isinstance(value, dict):
		return value
	try:
		v = json.loads(value)
	except ValueError:
		return {}
	return v if isinstance(v, dict) else {}


def capture(website_name: str) -> dict:
	"""Read every draft record that goes into the publication, in one consistent snapshot.

	The caller must not commit between these reads: at REPEATABLE READ (MariaDB's default) they all see the
	database as it was at the first read, so a save that lands meanwhile is simply not included."""
	w = frappe.get_doc("Studio Website", website_name)
	revs = {f"Studio Website:{w.name}": w.draft_rev}
	tokens = default_tokens()
	if w.theme:
		theme = frappe.get_doc("Studio Theme", w.theme)
		revs[f"Studio Theme:{theme.name}"] = theme.draft_rev
		tokens = json.loads(theme.tokens) if theme.tokens else tokens
	shared = blocks.load(w.name)
	for b in shared.values():
		revs[f"Studio Block:{b['name']}"] = b["draft_rev"]
	pages = []
	for name in frappe.get_all(
		"Studio Page", filters={"website": w.name, "status": "Included"}, pluck="name", order_by="route asc"
	):
		p = frappe.get_doc("Studio Page", name)
		revs[f"Studio Page:{p.name}"] = p.draft_rev
		pages.append(
			{
				"name": p.name,
				"title": p.title,
				"route": p.route,
				"seo_title": p.seo_title,
				"seo_description": p.seo_description,
				"canonical_override": p.canonical_override,
				"noindex": int(p.noindex or 0),
				"page_type": p.page_type or "Standard",
				"content_type": p.content_type if p.page_type == "Collection detail" else None,
				"sections": [
					{k: s.get(k) for k in SECTION_KEYS}
					for s in blocks.resolve([s.as_dict() for s in p.sections], shared)
				],
			}
		)
	menus = {}
	for m in frappe.get_all(
		"Studio Menu",
		filters={"website": w.name},
		fields=["name", "location", "draft_rev"],
		order_by="creation asc",
	):
		if m.location in menus:
			continue
		revs[f"Studio Menu:{m.name}"] = m.draft_rev
		menus[m.location] = frappe.get_all(
			"Studio Menu Item",
			filters={"parent": m.name, "parenttype": "Studio Menu"},
			fields=list(MENU_ITEM_KEYS),
			order_by="idx asc",
		)
	website = {k: w.get(k) for k in WEBSITE_KEYS}
	website["social_links"] = [{"network": s.network, "url": s.url} for s in w.social_links]
	colls = _capture_collections(revs)
	assets = _capture_assets(pages, colls, revs)
	for name in (w.get("organization_logo"), w.get("logo_on_dark"), w.get("favicon")):
		if not name or name in assets or not frappe.db.exists("Studio Asset", name):
			continue
		a = frappe.get_doc("Studio Asset", name)
		assets[a.name] = asset_snapshot(a)
		revs[f"Studio Asset:{a.name}"] = a.draft_rev or 0
	redirect_rows = redirects.active_rows(w.name)
	for r in redirect_rows:
		revs[f"Studio Redirect:{r['name']}"] = r.pop("draft_rev") or 0
	return {
		"website": website,
		"redirects": [dict(r) for r in redirect_rows],
		"tokens": tokens,
		"pages": pages,
		"menus": {k: [dict(i) for i in v] for k, v in menus.items()},
		"collections": colls,
		"assets": assets,
		"erp": erp_products.definition([r["name"] for r in (colls.get(erp_products.KEY) or {}).get("records") or []]),
		"captured_revs": revs,
	}


def _capture_collections(revs: dict) -> dict:
	"""Approved records of every collection (records in Draft or Archived are never published)."""
	from abenext_studio.engine import content as C

	out = {}
	for ct in C.installed():
		records = C.list_records(ct, statuses=("Approved",), limit=MAX_RECORDS + 1)
		for r in records:
			revs[f"{ct['doctype']}:{r['name']}"] = r["draft_rev"]
		out[ct["key"]] = {
			"key": ct["key"],
			"label": ct["label"],
			"plural_label": ct["plural_label"],
			"doctype": ct["doctype"],
			"fields": ct["fields"],
			"records": records,
		}
	return out


def _image_refs(pages: list, colls: dict):
	"""(asset, page, section, record, collection) for every media library image the snapshot uses."""
	reg = get_registry()
	for page in pages:
		for s in page["sections"]:
			if s.get("hidden"):
				continue
			comp = reg.resolve(s.get("component"), s.get("component_version"))
			if not comp:
				continue
			props = S.apply_defaults(_json_obj(s.get("props")), comp.props_schema)
			for image in S.collect(props, comp.props_schema, "studio://image"):
				if isinstance(image, dict) and image.get("asset"):
					yield image["asset"], page, s, image, None, None
	from abenext_studio.engine.content import record_images

	for c in colls.values():
		for r in c["records"]:
			for name in record_images(r["values"], c["fields"]):
				yield name, None, None, None, r, c


def _capture_assets(pages: list, colls: dict, revs: dict) -> dict:
	assets = {}
	for name, *_rest in _image_refs(pages, colls):
		if name in assets or not frappe.db.exists("Studio Asset", name):
			continue
		a = frappe.get_doc("Studio Asset", name)
		assets[name] = asset_snapshot(a)
		revs[f"Studio Asset:{name}"] = a.draft_rev or 0
	return assets


# ---------------------------------------------------------------- validation


def validate_snapshot(snap: dict) -> dict:
	"""Blocking errors and warnings (§13.3). Nothing public changes while there is an error."""
	errors, warnings = [], []

	def add(bucket, message, page=None, section=None, path=None):
		bucket.append(
			{
				"page": page["name"] if page else None,
				"page_title": page["title"] if page else None,
				"route": page["route"] if page else None,
				"section_id": section.get("section_id") if section else None,
				"section": (section.get("label") or section.get("component")) if section else None,
				"path": path,
				"message": message,
			}
		)

	tokens = snap["tokens"]
	token_errors = collect_errors(tokens)
	for e in token_errors:
		add(errors, f"Theme: {e}")
	if not token_errors:
		report = contrast_report(tokens)
		for c in report["checks"]:
			if not c["pass"]:
				msg = f"Theme contrast: {c['fg']} on {c['bg']} is {c['ratio']}:1, needs {c['required']}:1."
				add(errors if c["blocking"] else warnings, msg)
		for name in fonts.missing(tokens):
			add(warnings, f"The font {name} isn't part of Studio, so visitors without it see a standard font. Choose one in Branding.")

	pages = snap["pages"]
	by_name = {p["name"]: p for p in pages}
	anchors = {
		p["name"]: {s.get("anchor") for s in p["sections"] if s.get("anchor") and not s.get("hidden")}
		for p in pages
	}
	home = snap["website"].get("home_page")
	colls = snap.get("collections") or {}
	assets = snap.get("assets") or {}
	detail_names = {p["name"] for p in pages if p.get("page_type") == "Collection detail"}
	if not pages:
		add(errors, "No pages are set to “In website”, so there is nothing to publish.")
	if home not in by_name:
		add(errors, "The home page must be included in the website.")
	elif home in detail_names:
		add(errors, "The home page can't be a collection detail page.")
	seen_routes = {}
	reg = get_registry()
	for page in pages:
		if not (page.get("title") or "").strip():
			add(errors, "The page needs a title.", page)
		if page["name"] in detail_names:
			c = colls.get(page.get("content_type"))
			if not c:
				add(
					errors,
					"The collection this detail page shows isn't installed.",
					page,
					path="content_type",
				)
			else:
				if not c["records"]:
					add(
						warnings,
						f"{c['plural_label']} has no approved records, so this page isn't published yet.",
						page,
					)
				for r in c["records"]:
					route = detail_route(page["route"], r["slug"])
					try:
						validate_route_format(route)
						check_route(route)
					except RouteError as e:
						add(errors, f"{c['label']} “{r['title']}”: {e}", page, path="route")
					if route in seen_routes:
						add(
							errors,
							f"The route {route} is also used by {seen_routes[route]}.",
							page,
							path="route",
						)
					seen_routes[route] = f"{c['label']} “{r['title']}”"
		else:
			try:
				route = check_route(page["route"])
			except RouteError as e:
				add(errors, str(e), page, path="route")
				route = page["route"]
			if route in seen_routes:
				add(errors, f"The route {route} is also used by {seen_routes[route]}.", page, path="route")
			seen_routes[route] = page["title"]
		if not page.get("seo_description"):
			add(warnings, "No search description: search engines will pick some text from the page.", page)
		visible = [s for s in page["sections"] if not s.get("hidden")]
		if not visible:
			add(errors, "The page has no visible sections.", page)
		has_h1 = False
		for s in visible:
			comp = reg.resolve(s.get("component"), s.get("component_version"))
			s = {**s, "label": s.get("label") or (comp.manifest["name"] if comp else s.get("component"))}
			if not comp:
				add(errors, f"The component {s.get('component')} isn't installed.", page, s, "component")
				continue
			if "h1" in ((comp.manifest.get("a11y") or {}).get("heading_levels") or []):
				has_h1 = True
			props = S.apply_defaults(_json_obj(s.get("props")), comp.props_schema)
			problems = S.validate(props, comp.props_schema, "props")
			if s.get("variant") and s["variant"] not in comp.variant_ids:
				problems.append(f"variant: '{s['variant']}' isn't a layout of {comp.manifest['name']}.")
			problems += S.validate(_json_obj(s.get("style")), comp.style_schema, "style")
			problems += check_animation(comp, _json_obj(s.get("animation")))
			problems += check_responsive(comp, _json_obj(s.get("responsive")))
			for target in S.collect(props, comp.props_schema, "studio://link"):
				if not isinstance(target, dict):
					continue
				kind, anchor = target.get("type"), (target.get("anchor") or "").lstrip("#")
				if kind == "page" and target.get("page") in detail_names:
					problems.append(
						"props: a link points to a collection detail page; link to a record from a collection section instead."
					)
				elif kind == "page":
					if target.get("page") not in by_name:
						title = frappe.db.get_value("Studio Page", target.get("page"), "title") or target.get(
							"page"
						)
						problems.append(
							f"props: a link points to “{title}”, which isn't included in the website."
						)
					elif anchor and anchor not in anchors[target["page"]]:
						problems.append(
							f"props: a link points to #{anchor}, which doesn't exist on that page."
						)
				elif kind == "anchor" and anchor and anchor not in anchors[page["name"]]:
					problems.append(f"props: a link points to #{anchor}, which doesn't exist on this page.")
			for image in S.collect(props, comp.props_schema, "studio://image"):
				if isinstance(image, dict) and image.get("asset"):
					problems += _asset_problems(assets.get(image["asset"]), image, "props")
				elif isinstance(image, dict) and image.get("src"):
					try:
						resolve_source(image["src"])
					except AssetError as e:
						problems.append(f"props: {e}")
			key = props.get("collection") if comp.id.startswith("collection.") else None
			if comp.id.startswith("collection.") and "collection" in comp.props_schema.get("properties", {}):
				if key not in colls:
					problems.append(f"collection: the collection {key} isn't installed.")
			if comp.id in DETAIL_COMPONENTS and page["name"] not in detail_names:
				problems.append(
					"component: a record's details can only be shown on a collection detail page."
				)
			for p in problems:
				path, _sep, message = p.partition(": ")
				add(errors, message, page, s, path)
		if visible and not has_h1:
			add(warnings, "The page has no main heading (no section provides one).", page)

	for c in colls.values():
		image_fields = [f for f in c["fields"] if f["fieldtype"] == "Image"]
		for r in c["records"]:
			where = f"{c['label']} “{r['title']}”"
			if r.get("is_sample"):
				# the website owner decides when example content is replaced; it doesn't stop publishing
				add(
					warnings,
					f"{where} is still example content from the template. It will appear on the live website as it is; replace it in Content when you're ready.",
				)
			for f in image_fields:
				name = r["values"].get(f["fieldname"])
				if name:
					for p in _asset_problems(assets.get(name), {"asset": name}, f["label"]):
						add(errors, f"{where}: {p}")
			from abenext_studio.engine.content import record_images

			for name in record_images(r["values"], [f for f in c["fields"] if f["fieldtype"] == "List"]):
				for p in _asset_problems(assets.get(name), {"asset": name}, "A list picture"):
					add(errors, f"{where}: {p}")
	for location, items in snap["menus"].items():
		for it in items:
			if it.get("link_type") == "Page" and it.get("page") in detail_names:
				add(
					errors,
					f"{location} menu: “{it.get('label')}” links to a collection detail page, which has no single address.",
				)
			elif it.get("link_type") == "Page" and it.get("page") not in by_name:
				title = frappe.db.get_value("Studio Page", it.get("page"), "title") or it.get("page")
				add(
					errors,
					f"{location} menu: “{it.get('label')}” links to “{title}”, which isn't included in the website.",
				)
			elif it.get("link_type") == "Page" and it.get("anchor") and it["anchor"] not in anchors[it["page"]]:
				add(
					warnings,
					f"{location} menu: “{it.get('label')}” points to #{it['anchor']}, which doesn't exist on that page. Visitors land at the top.",
				)
	for c in (snap.get("collections") or {}).values():
		if len(c.get("records") or []) > MAX_RECORDS:
			add(errors, f"{c.get('label')}: a website can have at most {MAX_RECORDS} approved entries of one kind. Archive the ones you don't need.")
	from abenext_studio.engine import analytics

	tracking = analytics.settings_of(snap["website"])
	if analytics.needs_consent(tracking):
		if not tracking["consent_page"]:
			add(warnings, "The cookie banner doesn't link to a privacy page. Choose one under Integrations, Website analytics.")
		elif tracking["consent_page"] not in by_name or tracking["consent_page"] in detail_names:
			title = frappe.db.get_value("Studio Page", tracking["consent_page"], "title") or tracking["consent_page"]
			add(errors, f"The cookie banner links to “{title}”, which isn't included in the website.")
	redirect_errors, redirect_warnings = redirects.check_rows(
		snap.get("redirects") or [], seen_routes, snap["website"]["name"]
	)
	robots_txt = snap["website"].get("robots_txt") or ""
	for message in redirect_errors + robots.validate(robots_txt):
		add(errors, message)
	hidden = {p["route"] for p in pages if p.get("noindex")}
	indexable = [r for r in sorted(seen_routes) if r not in hidden]
	for message in redirect_warnings + [f"robots.txt: {m}" for m in robots.warnings(robots_txt, indexable)]:
		add(warnings, message)
	left_errors, left_warnings = leftovers.find(snap)
	for bucket, rows in ((errors, left_errors), (warnings, left_warnings)):
		for page, section, message in rows:
			add(bucket, message, page, section)
	return {"errors": errors, "warnings": warnings, "ok": not errors}


def _asset_problems(info: dict | None, image: dict, path: str) -> list[str]:
	if not info:
		return [f"{path}: an image was deleted from the media library. Choose another image."]
	title = info.get("title") or image.get("asset")
	if info.get("status") == "Archived":
		return [
			f"{path}: the image “{title}” is archived. Restore it in the media library or choose another."
		]
	if info.get("status") != "Ready" or not info.get("derivatives"):
		return [f"{path}: the image “{title}” isn't ready."]
	if (
		not image.get("decorative")
		and not (image.get("alt") or "").strip()
		and not (info.get("alt") or "").strip()
	):
		return [f"{path}: the image “{title}” needs alternative text (add it in the media library)."]
	return []


# ---------------------------------------------------------------- rendering


def _gzip(data: bytes) -> bytes:
	return gzip.compress(data, compresslevel=9, mtime=0)


def _sha(data: bytes) -> str:
	return hashlib.sha256(data).hexdigest()


NOT_FOUND_TEXT = "The page you were looking for isn't here. It may have moved."


def not_found_body(lang) -> str:
	return (
		'<div class="stu-container stu-section-y">'
		f'<p class="stu-eyebrow">404</p><h1 class="stu-h1">{escape(lang.word("Page not found"))}</h1>'
		f'<p class="stu-lead">{escape(lang.word(NOT_FOUND_TEXT))}</p>'
		f'<p class="stu-btns"><a class="stu-btn stu-btn--primary" href="/">{escape(lang.word("Go to the home page"))}</a></p></div>'
	)


def count_routes(snap: dict) -> int:
	colls = snap.get("collections") or {}
	return sum(
		len((colls.get(p.get("content_type")) or {}).get("records") or []) if p.get("page_type") == "Collection detail" else 1
		for p in snap["pages"]
	)


def render_snapshot(snap: dict, seq: int, publication: str, tick=None) -> dict:
	"""Render every route and write the immutable artifact. Returns manifest, checksum, size and assets.

	`tick(total)` is called before every piece of work, so a long publication can report how far it is."""
	website = snap["website"]
	root = os.path.join(publications_root(), website["name"])
	final = publication_dir(website["name"], seq)
	if os.path.exists(final):
		raise PublishError(
			_("Publication {0} already has files; publications are never written twice.").format(seq)
		)
	ctx = RenderContext.for_snapshot(snap, mode="public")
	ctx.assets = AssetCollector()
	rendered = []
	colls = snap.get("collections") or {}
	tick = tick or (lambda _total: None)
	total = 2 * count_routes(snap)  # every page is drawn, then written
	for page in snap["pages"]:
		if page.get("page_type") == "Collection detail":
			c = colls.get(page.get("content_type")) or {"records": []}
			for r in c["records"]:
				tick(total)
				ctx.record = ctx.item(page["content_type"], r)
				body = render_sections(ctx, page["sections"])
				seo_title, seo_description = seo.record_seo(r, page, website)
				detail = {
					**page,
					"route": detail_route(page["route"], r["slug"]),
					"title": r["title"],
					"seo_title": seo_title,
					"seo_description": seo_description,
					"canonical_override": None,
					"record": r["name"],
					"record_item": ctx.record,
				}
				rendered.append((detail, body))
			ctx.record = None
			continue
		tick(total)
		body = render_sections(ctx, page["sections"])
		rendered.append((page, body))
	# 404: the home page's header and footer around a not-found message
	home = next((p for p in snap["pages"] if p["name"] == website.get("home_page")), None)
	chrome_rows = []
	if home:
		reg = get_registry()
		for s in home["sections"]:
			comp = reg.resolve(s.get("component"), s.get("component_version"))
			landmark = (comp.manifest.get("a11y") or {}).get("landmark") if comp else None
			if landmark in ("banner", "contentinfo") and not s.get("hidden"):
				chrome_rows.append((landmark, s))
	head_html = render_sections(ctx, [s for mark, s in chrome_rows if mark == "banner"]).replace(
		'<main id="main" tabindex="-1"></main>', ""
	)
	foot_html = render_sections(ctx, [s for mark, s in chrome_rows if mark == "contentinfo"]).replace(
		'<main id="main" tabindex="-1"></main>', ""
	)
	missing_html = f'{head_html}<main id="main" tabindex="-1">{not_found_body(ctx.lang)}</main>{foot_html}'
	if ctx.problems:
		raise PublishError("; ".join(p["message"] for p in ctx.problems[:5]))

	from abenext_studio.engine import analytics, engage

	tracking = analytics.settings_of(website)
	analytics_tags, analytics_hashes, analytics_sources = analytics.head_tags(tracking)
	engage_tag, engage_sources = engage.head_tag(engage.settings_of(website))
	policy = next((p for p, _body in rendered if p["name"] == tracking["consent_page"]), None)
	consent = analytics.consent_html(tracking, policy, ctx.lang)

	css, js = build_bundle(ctx, consent=bool(consent[0]))
	font_tags = fonts.preload_tags(ctx.tokens, ctx.assets, ctx.lang.script, ctx.lang.companion(ctx.tokens), ctx.lang.code)
	icon = (snap.get("assets") or {}).get(website.get("favicon"))
	icon_tags = brand.icon_tags(icon, ctx.assets) if icon else ""
	css_url = ctx.assets.add_bytes(css.encode(), ".css", "css", "bundle")
	js_url = ctx.assets.add_bytes(js.encode(), ".js", "js", "bundle")
	theme_color = snap["tokens"]["colors"]["brand"]
	domain = (website.get("primary_domain") or "").strip().lower()

	base = f"https://{domain}" if domain else None
	org_ld, titles = "", {p["route"]: p["title"] for p, _body in rendered}
	if base:
		logo = None
		if website.get("organization_logo"):
			resolved = ctx.resolve_image({"asset": website["organization_logo"]})
			logo = resolved.get("src")
		org_ld = seo.organization(website, base, logo)

	tmp = os.path.join(root, f".tmp-{seq}-{secrets.token_hex(4)}")
	os.makedirs(os.path.join(tmp, "routes"))
	try:
		routes, size = {}, 0
		for page, body in rendered:
			tick(total)
			canonical = page.get("canonical_override") or (f"{base}{page['route']}" if base else None)
			structured = (org_ld + seo.breadcrumbs(page["route"], titles, base)) if base and not page.get("noindex") else ""
			if structured and page.get("record") and page.get("content_type") == seo.CASE_STUDY:
				structured += seo.case_study(page["record_item"], body, canonical, website, base)
			html = public_document(
				body,
				title=page_title(page, frappe._dict(website)),
				description=page.get("seo_description"),
				theme_color=theme_color,
				css_url=css_url,
				js_url=js_url,
				lang=ctx.lang,
				noindex=bool(page.get("noindex")),
				canonical=canonical,
				head_extra=font_tags + analytics_tags + engage_tag,
				structured_data=structured,
				icon_tags=icon_tags,
				consent=consent,
			).encode()
			gz = _gzip(html)
			sha = _sha(html)
			rel = f"routes/{sha}.html.gz"
			with open(os.path.join(tmp, rel), "wb") as f:
				f.write(gz)
			size += len(gz)
			routes[page["route"]] = {
				"file": rel,
				"sha256": sha,
				"gz_sha256": _sha(gz),
				"page": page["name"],
				"title": page["title"],
				"noindex": bool(page.get("noindex")),
			}
			if page.get("record"):
				routes[page["route"]]["record"] = page["record"]
			if b"<!--stu:" in html:
				routes[page["route"]]["live"] = True  # price or stock is filled in when it's sent
		nf = public_document(
			missing_html,
			title=f"{ctx.lang.word('Page not found')} · {website['website_name']}",
			description=None,
			theme_color=theme_color,
			css_url=css_url,
			js_url=js_url,
			lang=ctx.lang,
			noindex=True,
			head_extra=font_tags + analytics_tags + engage_tag,
			icon_tags=icon_tags,
			consent=consent,
		).encode()
		nf_gz = _gzip(nf)
		with open(os.path.join(tmp, "404.html.gz"), "wb") as f:
			f.write(nf_gz)
		snapshot_gz = _gzip(json.dumps(snap, sort_keys=True, default=str).encode())
		with open(os.path.join(tmp, "snapshot.json.gz"), "wb") as f:
			f.write(snapshot_gz)
		reg = get_registry()
		manifest = {
			"format": 1,
			"website": website["name"],
			"seq": seq,
			"publication": publication,
			"engine_version": ENGINE_VERSION,
			"app_version": frappe.get_attr("abenext_studio.__version__"),
			"components": {c.id: c.version for c in ctx.used_components.values()},
			"presets": {pid: reg.preset(pid).version for pid in sorted(ctx.used_presets)},
			"routes": routes,
			"redirects": redirects.resolve(snap.get("redirects") or [])[0],
			"robots_txt": website.get("robots_txt") or "",
			"not_found": {"file": "404.html.gz", "sha256": _sha(nf), "gz_sha256": _sha(nf_gz)},
			"snapshot": {"file": "snapshot.json.gz", "gz_sha256": _sha(snapshot_gz)},
			"bundle": {"css": css_url, "js": js_url},
			"assets": sorted(ctx.assets.records.values(), key=lambda a: a["url"]),
			"csp_script_hashes": [head_script_hash(), *analytics_hashes],
			"csp_sources": engage.merge(analytics_sources, engage_sources),
			"analytics": tracking["provider"] if analytics_sources else analytics.NONE,
			"analytics_consent": bool(consent[0]),
			"engage": bool(engage_tag),
			"language": ctx.lang.name,
			"erp": snap.get("erp"),
			"captured_revs": snap["captured_revs"],
		}
		manifest_bytes = json.dumps(manifest, sort_keys=True, indent=1).encode()
		with open(os.path.join(tmp, "manifest.json"), "wb") as f:
			f.write(manifest_bytes)
		for folder, _dirs, files in os.walk(tmp):
			for name in files:
				os.chmod(os.path.join(folder, name), 0o444)
		_hook("before_finalize", publication)
		os.rename(tmp, final)
	except BaseException:
		shutil.rmtree(tmp, ignore_errors=True)
		raise
	return {
		"manifest": manifest,
		"manifest_sha": _sha(manifest_bytes),
		"size": size + len(nf_gz) + len(snapshot_gz) + len(manifest_bytes),
		"assets": list(ctx.assets.records.values()),
	}


# ---------------------------------------------------------------- integrity


def read_manifest(pub) -> dict:
	path = os.path.join(publication_dir(pub.website, pub.seq), "manifest.json")
	with open(path, "rb") as f:
		data = f.read()
	if _sha(data) != pub.manifest_sha:
		raise PublicationIntegrityError(
			_("Publication {0}: the manifest checksum doesn't match.").format(pub.seq)
		)
	return json.loads(data)


def verify_integrity(pub) -> list[str]:
	"""Every file the publication needs exists and matches its checksum. Returns the problems found."""
	problems = []
	folder = publication_dir(pub.website, pub.seq)
	try:
		manifest = read_manifest(pub)
	except (OSError, PublicationIntegrityError) as e:
		return [
			str(e)
			if isinstance(e, PublicationIntegrityError)
			else _("Publication {0}: the manifest is missing.").format(pub.seq)
		]
	entries = [*manifest["routes"].values(), manifest["not_found"]]
	for entry in entries:
		path = os.path.join(folder, entry["file"])
		try:
			with open(path, "rb") as f:
				gz = f.read()
		except OSError:
			problems.append(_("{0} is missing.").format(entry["file"]))
			continue
		if _sha(gz) != entry["gz_sha256"] or _sha(gzip.decompress(gz)) != entry["sha256"]:
			problems.append(_("{0} doesn't match its checksum.").format(entry["file"]))
	for asset in manifest["assets"]:
		if not verify_asset(asset["url"], asset["sha256"]):
			problems.append(_("The public file {0} is missing or changed.").format(asset["url"]))
	return problems


# ---------------------------------------------------------------- switch, logs


def _log(website, action, result, publication=None, from_publication=None, message=None):
	frappe.get_doc(
		{
			"doctype": "Studio Publish Log",
			"website": website,
			"action": action,
			"result": result,
			"publication": publication,
			"from_publication": from_publication,
			"user": frappe.session.user,
			"message": (message or "")[:2000],
		}
	).insert(ignore_permissions=True)


def invalidate_live_cache():
	frappe.cache.delete_value("studio:live")
	frappe.cache.delete_value("website_404")


def _switch(website: str, new_pub: str, new_seq: int, base: str | None, fence: int, lease) -> bool:
	"""Compare-and-swap the live pointer. False when another publish or rollback got there first."""
	if not lease.held():
		return False
	frappe.db.sql(
		"""update `tabStudio Website` set live_publication = %s, live_seq = %s, status = 'Live'
		where name = %s and live_publication <=> %s and publish_fence = %s""",
		(new_pub, new_seq, website, base, fence),
	)
	return frappe.db._cursor.rowcount == 1


def _mark_published_revs(captured_revs: dict):
	for key, rev in (captured_revs or {}).items():
		doctype, _sep, name = key.partition(":")
		if frappe.db.exists(doctype, name):
			frappe.db.set_value(doctype, name, "published_rev", rev, update_modified=False)


# ---------------------------------------------------------------- publish


def new_publication(website: str, note: str | None, status: str, **values):
	"""The record of a publication that starts now or waits for a background worker. The caller commits."""
	frappe.db.sql(
		"update `tabStudio Website` set publication_seq = coalesce(publication_seq, 0) + 1 where name = %s", website
	)
	seq = frappe.db.sql("select publication_seq from `tabStudio Website` where name = %s", website)[0][0]
	return frappe.get_doc(
		{
			"doctype": "Studio Publication",
			"website": website,
			"seq": seq,
			"title": f"#{seq}" + (f" · {note}" if note else ""),
			"status": status,
			"note": (note or "")[:140],
			"published_by": frappe.session.user,
			"started_at": now_datetime(),
			"engine_version": ENGINE_VERSION,
			"app_version": frappe.get_attr("abenext_studio.__version__"),
			**values,
		}
	).insert(ignore_permissions=True)


@licensed
def publish(website: str, note: str | None = None, waiting: str | None = None) -> str:
	"""Publish the website's current drafts. Returns the new live publication's name.

	`waiting` is the publication a background worker takes over (engine/publish_queue.py)."""
	from abenext_studio.engine.publish_queue import Progress

	lease = leases.acquire(website, "publish")
	pub_name, base = waiting, None
	try:
		fence = leases.take_fence(website)
		base = frappe.db.sql("select live_publication from `tabStudio Website` where name = %s", website)[0][0]
		if waiting:
			_set(waiting, status="Capturing", base_publication=base, fence=fence)
		else:
			pub_name = new_publication(website, note, "Capturing", base_publication=base, fence=fence).name
		seq = frappe.db.get_value("Studio Publication", pub_name, "seq")
		frappe.db.commit()

		snap = capture(website)  # one consistent read; nothing is committed until it's done
		_set(pub_name, status="Validating", captured_revs=json.dumps(snap["captured_revs"]))
		frappe.db.commit()

		report = validate_snapshot(snap)
		_set(pub_name, validation_report=json.dumps(report))
		frappe.db.commit()
		if not report["ok"]:
			frappe.local.response["studio_publish_report"] = report
			raise PublishValidationError(
				_("{0} problem(s) must be fixed before publishing. The live website hasn't changed.").format(
					len(report["errors"])
				)
			)
		_set(pub_name, status="Rendering")
		frappe.db.commit()
		lease.renew()

		progress = Progress(pub_name, lease)
		result = render_snapshot(snap, seq, pub_name, progress.tick)
		lease.renew()
		for asset in result["assets"]:
			frappe.get_doc({"doctype": "Studio Publication Asset", "publication": pub_name, **asset}).insert(
				ignore_permissions=True
			)
		_set(
			pub_name,
			status="Ready",
			route_count=len(result["manifest"]["routes"]),
			size_bytes=result["size"],
			manifest_sha=result["manifest_sha"],
		)
		frappe.db.commit()
		_hook("before_switch", pub_name)

		if not _switch(website, pub_name, seq, base, fence, lease):
			frappe.db.rollback()
			raise PublishError(
				_(
					"Another publish or rollback finished first, so this publication didn't go live. The live website is unchanged."
				)
			)
		_set(pub_name, status="Live", went_live_at=now_datetime(), finished_at=now_datetime())
		if base:
			_set(base, status="Superseded")
		keep_published(snap["captured_revs"])
		_mark_published_revs(snap["captured_revs"])
		_log(website, "Publish", "Success", pub_name, base, note)
		frappe.db.commit()
		invalidate_live_cache()
		return pub_name
	except Exception as e:
		frappe.db.rollback()
		if pub_name:
			message = str(e) if isinstance(e, frappe.ValidationError) else f"{type(e).__name__}: {e}"
			_set(pub_name, status="Failed", finished_at=now_datetime(), error=message[:2000])
			_log(website, "Publish", "Failed", pub_name, base, message)
			frappe.db.commit()
			if not isinstance(e, frappe.ValidationError):
				frappe.log_error(title=f"Studio publish {pub_name} failed", message=traceback.format_exc())
				raise PublishError(
					_(
						"Publishing failed while building the website ({0}). The live website hasn't changed."
					).format(type(e).__name__)
				) from e
		raise
	finally:
		lease.release()


def _set(name: str, **values):
	frappe.db.set_value("Studio Publication", name, values, update_modified=False)


# ---------------------------------------------------------------- rollback, pin


@licensed
def rollback(website: str, target: str, base: str | None) -> str:
	"""Make a retained publication live again, without re-rendering it."""
	pub = frappe.get_doc("Studio Publication", target)
	if pub.website != website:
		frappe.throw(_("That publication belongs to another website."))
	if pub.status not in ("Superseded",):
		frappe.throw(
			_("Only an earlier publication that went live can be restored (this one is {0}).").format(
				pub.status
			)
		)
	lease = leases.acquire(website, "rollback")
	try:
		fence = leases.take_fence(website)
		current = frappe.db.get_value("Studio Website", website, "live_publication")
		if (base or None) != (current or None):
			frappe.throw(
				_("The live website changed since you opened this page. Reload and try again."),
				PublishError,
			)
		problems = verify_integrity(pub)
		if problems:
			_log(website, "Rollback", "Refused", target, current, "; ".join(problems))
			frappe.db.commit()
			frappe.throw(
				_(
					"Publication #{0} can't be restored because its files failed the integrity check: {1}"
				).format(pub.seq, "; ".join(problems[:3])),
				PublicationIntegrityError,
			)
		if not _switch(website, target, pub.seq, current, fence, lease):
			frappe.db.rollback()
			frappe.throw(_("Another publish or rollback finished first. Nothing was changed."), PublishError)
		_set(target, status="Live", went_live_at=now_datetime())
		if current:
			_set(current, status="Superseded")
		_mark_published_revs(json.loads(pub.captured_revs or "{}"))
		_log(website, "Rollback", "Success", target, current)
		frappe.db.commit()
		invalidate_live_cache()
		return target
	finally:
		lease.release()


def set_pinned(publication: str, pinned: bool):
	pub = frappe.get_doc("Studio Publication", publication)
	_set(publication, pinned=1 if pinned else 0)
	_log(pub.website, "Pin" if pinned else "Unpin", "Success", publication)
