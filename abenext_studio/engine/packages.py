"""Declarative template packages (architecture §12): validate, report compatibility, create a website.

A package is data only: manifest, theme, website details, menus, pages with sections and props, and sample
collection records. It never contains or runs code; components and presets come from installed apps.

Package folder (shipped inside an app, ``<app>/packages/<id>/``)::

    manifest.json   id, name, version, status (production | concept), engine range, requirements, page keys
    theme.json      theme name + token overrides on the engine defaults
    website.json    sample business details (fictional)
    menus.json      Header / Footer items; "@page" references, optional anchor, icon, description, children
    pages/<key>.json        title, route (detail pages: /prefix/{slug}), status, SEO, sections
    content/<type>.json     sample records for each collection (installed with is_sample = 1)
    media.json + media/     optional pictures, referenced anywhere as "media:<file>"; imported into the media
                            library on install. media.json gives each file's alt text and title.

A package with "kind": "site" (default "template") carries one real website's data rather than a template:
its records install as real content (not samples), it isn't listed in the template library, and it is
installed from a folder path by an administrator (``create_website_from_folder``), so a business's own
content can live outside the product (C5).

A template can name its optional ``parts`` (pages, sections and collections someone may leave out) and what is
``sample`` text about the fictional business: its short name, its description, and ``claims`` such as "120+ projects",
which must never end up beside a real business's name, and ``placeholders``, sample values such as a machine's size with
the request that takes their place ("Add your size"). The start wizard uses both (engine/start.py).

"Create website from package" works only on a site without a Studio website (one website per site, D6). It
runs step by step, records every created record, and on any failure removes what it created, so a failed
installation leaves the site as it was. Collections it adds are kept (they are empty schema).
"""

import copy
import hashlib
import json
import os
import re
import traceback

import frappe
from frappe import _
from frappe.utils import now_datetime

from abenext_studio.engine import content as collections
from abenext_studio.engine import schema as S
from abenext_studio.engine import semver
from abenext_studio.engine.ids import new_item_id, new_section_id
from abenext_studio.engine.registry import ENGINE_VERSION, get_registry
from abenext_studio.engine.theme import collect_errors, contrast_report, default_tokens
from abenext_studio.licensing.licence import licensed

FORMAT = "abenext-studio-template"
ID = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
KEY = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
MANIFEST_KEYS = {
	"format", "format_version", "id", "name", "version", "summary", "author", "licence", "categories",
	"motion_level", "status", "engine", "requires", "pages", "kind", "parts", "sample",
}
PART_KEYS = {"key", "label", "description", "pages", "sections", "content_types"}  # fmt: skip
KINDS = ("template", "site")
MEDIA_PREFIX = "media:"
MEDIA_TYPES = (".png", ".jpg", ".jpeg", ".webp")
MAX_MEDIA_FILES = 200
THUMBNAIL = "preview.webp"  # optional picture of the home page, 960 x 600, shown in the template library
MENU_ITEM_KEYS = {"label", "page", "anchor", "url", "icon", "description", "badge", "new_tab", "children", "heading"}
RECORD_KEYS = {"title", "slug", "studio_status", "sort_order", "values"}
WEBSITE_KEYS = {
	"website_name", "company_name", "tagline", "contact_email", "contact_phone", "whatsapp", "address",
	"social_links", "language", "title_suffix", "organization_logo",
}  # fmt: skip


class PackageError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- discovery and loading


def package_dirs() -> dict[str, str]:
	"""id -> folder, from every installed app's ``packages/`` folder."""
	out = {}
	for app in frappe.get_installed_apps():
		try:
			base = frappe.get_app_path(app, "packages")
		except Exception:
			continue
		if not os.path.isdir(base):
			continue
		for name in sorted(os.listdir(base)):
			folder = os.path.join(base, name)
			if os.path.isfile(os.path.join(folder, "manifest.json")):
				out.setdefault(name, folder)
	return out


def _read_json(path: str):
	with open(path, encoding="utf-8") as f:
		return json.load(f)


def load(package_id: str) -> dict:
	folder = package_dirs().get(package_id)
	if not folder:
		raise PackageError(_("The template {0} isn't installed on this site.").format(package_id))
	return load_folder(folder)


def load_folder(folder: str) -> dict:
	folder = os.path.realpath(folder)
	if not os.path.isfile(os.path.join(folder, "manifest.json")):
		raise PackageError(_("{0} isn't a Studio package folder (no manifest.json).").format(folder))
	manifest = _read_json(os.path.join(folder, "manifest.json"))
	pkg = {
		"folder": folder,
		"manifest": manifest,
		"theme": _read_json(os.path.join(folder, "theme.json")),
		"website": _read_json(os.path.join(folder, "website.json")),
		"menus": _read_json(os.path.join(folder, "menus.json")),
		"pages": {},
		"content": {},
		"media": _read_json(os.path.join(folder, "media.json")) if os.path.isfile(os.path.join(folder, "media.json")) else {},
	}
	for key in manifest.get("pages") or []:
		path = os.path.join(folder, "pages", f"{key}.json")
		pkg["pages"][key] = _read_json(path) if os.path.isfile(path) else None
	content_dir = os.path.join(folder, "content")
	if os.path.isdir(content_dir):
		for name in sorted(os.listdir(content_dir)):
			if name.endswith(".json"):
				pkg["content"][name[:-5]] = _read_json(os.path.join(content_dir, name))
	pkg["sha256"] = checksum(folder)
	return pkg


def checksum(folder: str) -> str:
	h = hashlib.sha256()
	for root, _dirs, files in sorted(os.walk(folder)):
		for name in sorted(files):
			path = os.path.join(root, name)
			h.update(os.path.relpath(path, folder).encode())
			with open(path, "rb") as f:
				h.update(f.read())
	return h.hexdigest()


def theme_tokens(pkg: dict) -> dict:
	tokens = default_tokens()
	theme = pkg["theme"]
	for group in ("colors",):
		tokens[group].update(theme.get(group) or {})
	for group, sub in (("shape", "radius"), ("shape", "shadow")):
		tokens[group][sub].update((theme.get(group) or {}).get(sub) or {})
	if theme.get("type", {}).get("families"):
		tokens["type"]["families"].update(theme["type"]["families"])
	if theme.get("type", {}).get("scale"):
		tokens["type"]["scale"].update(theme["type"]["scale"])
	for group in ("space", "motion", "details"):
		if isinstance(theme.get(group), dict):
			tokens.setdefault(group, {}).update(theme[group])
	return tokens


# ---------------------------------------------------------------- validation and compatibility


def _refs(value, found: set):
	if isinstance(value, dict):
		if isinstance(value.get("page"), str) and value["page"].startswith("@"):
			found.add(value["page"][1:])
		for v in value.values():
			_refs(v, found)
	elif isinstance(value, list):
		for v in value:
			_refs(v, found)


def _media_refs(value, found: set):
	if isinstance(value, dict):
		for v in value.values():
			_media_refs(v, found)
	elif isinstance(value, list):
		for v in value:
			_media_refs(v, found)
	elif isinstance(value, str) and value.startswith(MEDIA_PREFIX):
		found.add(value[len(MEDIA_PREFIX) :])


def _media_subst(value, assets: dict):
	if isinstance(value, dict):
		return {k: _media_subst(v, assets) for k, v in value.items()}
	if isinstance(value, list):
		return [_media_subst(v, assets) for v in value]
	if isinstance(value, str) and value.startswith(MEDIA_PREFIX):
		return assets.get(value[len(MEDIA_PREFIX) :], value)
	return value


class _MediaPlaceholder(dict):
	"""Stands in for imported assets while a package is checked (a valid asset name for every reference)."""

	def get(self, _key, _default=None):
		return "pkgmedia01"


def media_files(pkg: dict) -> set[str]:
	"""Every media file the package refers to."""
	found = set()
	_media_refs(pkg["pages"], found)
	_media_refs(pkg["content"], found)
	_media_refs(pkg["website"], found)
	return found


def _check_media(pkg: dict) -> list[str]:
	errors = []
	refs = media_files(pkg)
	if len(refs) > MAX_MEDIA_FILES:
		errors.append(_("A package can bring at most {0} pictures.").format(MAX_MEDIA_FILES))
	base = os.path.realpath(os.path.join(pkg["folder"], "media"))
	for ref in sorted(refs):
		path = os.path.realpath(os.path.join(base, ref))
		if not path.startswith(base + os.sep) or os.path.splitext(ref)[1].lower() not in MEDIA_TYPES:
			errors.append(_("media:{0} isn't a picture inside the package's media folder.").format(ref))
		elif not os.path.isfile(path):
			errors.append(_("media:{0} is missing from the media folder.").format(ref))
		elif "alt" not in (pkg["media"].get(ref) or {}):
			errors.append(_("media.json: give media:{0} alt text (an empty alt marks it decorative).").format(ref))
	return errors


def _resolve_refs(value, pages: dict):
	if isinstance(value, dict):
		out = {k: _resolve_refs(v, pages) for k, v in value.items()}
		if isinstance(out.get("page"), str) and out["page"].startswith("@"):
			out["page"] = pages.get(out["page"][1:], out["page"])
		return out
	if isinstance(value, list):
		return [_resolve_refs(v, pages) for v in value]
	return value


def _check_parts(m: dict, pkg: dict) -> list[str]:
	errors, seen = [], set()
	known = {f"{k}:{s.get('key')}" for k, p in pkg["pages"].items() for s in (p or {}).get("sections") or []}
	types = (m.get("requires") or {}).get("content_types") or []
	for part in m.get("parts") or []:
		key = part.get("key")
		if set(part) - PART_KEYS or not KEY.match(str(key or "")) or key in seen or not part.get("label"):
			errors.append(_("Every part needs its own key, a label and only known settings."))
		seen.add(key)
		wrong = [p for p in part.get("pages") or [] if p not in pkg["pages"] or p == "home"]
		wrong += [s for s in part.get("sections") or [] if s not in known]
		wrong += [t for t in part.get("content_types") or [] if t not in types]
		if wrong:
			errors.append(_("Part {0} names something the template doesn't have: {1}.").format(key, ", ".join(wrong)))
	for claim in (m.get("sample") or {}).get("claims") or []:
		page, section, prop = [*str(claim).split(":"), "", ""][:3]
		if page in pkg["pages"] and not any(
			s.get("key") == section and prop in (s.get("props") or {}) for s in (pkg["pages"][page] or {}).get("sections") or []
		):
			errors.append(_("The sample claim {0} isn't in the template.").format(claim))
	placeholders = (m.get("sample") or {}).get("placeholders") or {}
	if not isinstance(placeholders, dict) or not all(isinstance(v, str) and v for kv in placeholders.items() for v in kv):
		errors.append(_("Sample placeholders must pair a sample text with what replaces it."))
	return errors


def check(pkg: dict) -> dict:
	"""Problems that make a package invalid, and what this site is missing to install it."""
	m = pkg["manifest"]
	errors, missing = [], []
	unknown = set(m) - MANIFEST_KEYS
	if unknown:
		errors.append(_("Unknown manifest keys: {0}.").format(", ".join(sorted(unknown))))
	if m.get("format") != FORMAT or m.get("format_version") != 1:
		errors.append(_("This isn't an Abenext Studio template package (format version 1)."))
	if not ID.match(str(m.get("id") or "")):
		errors.append(_("The package id must be lowercase words joined by hyphens."))
	if not semver.is_version(m.get("version")):
		errors.append(_("The package version must look like 1.0.0."))
	if m.get("status") not in ("production", "concept"):
		errors.append(_("The status must be production or concept."))
	if m.get("kind", "template") not in KINDS:
		errors.append(_("The kind must be template or site."))
	errors += _check_media(pkg)
	try:
		semver.check_range(m.get("engine") or "")
		if not semver.satisfies(ENGINE_VERSION, m["engine"]):
			missing.append(_("Studio engine {0} (this site has {1}).").format(m["engine"], ENGINE_VERSION))
	except Exception:
		errors.append(_("The engine range isn't valid."))
	reg = get_registry()
	requires = m.get("requires") or {}
	for cid, spec in (requires.get("components") or {}).items():
		comp = reg.latest(cid)
		if not comp or not semver.satisfies(comp.version, spec):
			missing.append(_("Component {0} {1}.").format(cid, spec))
	for pid, spec in (requires.get("presets") or {}).items():
		preset = reg.preset(pid)
		if not preset or not semver.satisfies(preset.version, spec):
			missing.append(_("Animation {0} {1}.").format(pid, spec))
	standard = collections.standard_definitions()
	for key in requires.get("content_types") or []:
		if key not in standard and not collections.get(key):
			missing.append(_("Collection {0}.").format(key))

	token_errors = collect_errors(theme_tokens(pkg))
	errors += [_("Theme: {0}").format(e) for e in token_errors]
	if not token_errors:
		for c in contrast_report(theme_tokens(pkg))["checks"]:
			if c["blocking"] and not c["pass"]:
				errors.append(_("Theme contrast: {0} on {1} is {2}:1.").format(c["fg"], c["bg"], c["ratio"]))

	unknown = set(pkg["website"]) - WEBSITE_KEYS
	if unknown:
		errors.append(_("website.json: unknown keys {0}.").format(", ".join(sorted(unknown))))
	logo = pkg["website"].get("organization_logo")
	if logo is not None and not (isinstance(logo, str) and logo.startswith(MEDIA_PREFIX)):
		errors.append(_("website.json: organization_logo must be a picture from the package, for example media:logo.png."))

	page_keys = set(pkg["pages"])
	errors += _check_parts(m, pkg)
	if "home" not in page_keys:
		errors.append(_("The package needs a home page."))
	allowed_components = set(requires.get("components") or {})
	for key, page in pkg["pages"].items():
		if page is None:
			errors.append(_("pages/{0}.json is missing.").format(key))
			continue
		where = f"pages/{key}.json"
		if page.get("page_type", "Standard") == "Collection detail":
			if page.get("content_type") not in (requires.get("content_types") or []):
				errors.append(_("{0}: a detail page needs one of the required collections.").format(where))
			if not str(page.get("route", "")).endswith("/{slug}"):
				errors.append(_("{0}: a detail page's route ends with /{{slug}}.").format(where))
		seen = set()
		for s in page.get("sections") or []:
			skey = s.get("key")
			if not KEY.match(str(skey or "")) or skey in seen:
				errors.append(_("{0}: every section needs a unique key.").format(where))
			seen.add(skey)
			cid = s.get("component")
			if cid not in allowed_components:
				errors.append(_("{0}: {1} isn't listed in requires.components.").format(where, cid))
				continue
			comp = reg.latest(cid)
			if not comp:
				continue
			refs = set()
			_refs(s.get("props") or {}, refs)
			for r in refs - page_keys:
				errors.append(_("{0} ({1}): links to an unknown page @{2}.").format(where, skey, r))
			props = S.apply_defaults(
				_media_subst(
					_resolve_refs(copy.deepcopy(s.get("props") or {}), {k: "x" for k in page_keys}),
					_MediaPlaceholder(),
				),
				comp.props_schema,
			)
			for p in S.validate(props, comp.props_schema, "props", icons=None):
				errors.append(f"{where} ({skey}): {p}")
			if s.get("variant") and s["variant"] not in comp.variant_ids:
				errors.append(_("{0} ({1}): {2} has no layout {3}.").format(where, skey, cid, s["variant"]))
			for p in S.validate(s.get("style") or {}, comp.style_schema, "style"):
				errors.append(f"{where} ({skey}): {p}")

	def check_items(items, location, depth=0):
		for it in items:
			unknown = set(it) - MENU_ITEM_KEYS
			if unknown:
				errors.append(
					_("menus.json {0}: unknown keys {1}.").format(location, ", ".join(sorted(unknown)))
				)
			page = it.get("page")
			if page and (not page.startswith("@") or page[1:] not in page_keys):
				errors.append(
					_("menus.json {0}: “{1}” links to an unknown page.").format(location, it.get("label"))
				)
			if page and (pkg["pages"].get(page[1:]) or {}).get("page_type") == "Collection detail":
				errors.append(
					_("menus.json {0}: “{1}” can't link to a detail page.").format(location, it.get("label"))
				)
			sections = (pkg["pages"].get(page[1:]) or {}).get("sections") or [] if page else []
			if sections and it.get("anchor") and it["anchor"] not in {s.get("anchor") for s in sections}:
				errors.append(
					_("menus.json {0}: “{1}” points to #{2}, which isn't on that page.").format(
						location, it.get("label"), it["anchor"]
					)
				)
			if it.get("children"):
				if depth:
					errors.append(_("menus.json {0}: menus have one level of children.").format(location))
				check_items(it["children"], location, depth + 1)

	for location, items in pkg["menus"].items():
		if location not in ("Header", "Footer"):
			errors.append(_("menus.json: unknown menu {0}.").format(location))
		check_items(items, location)

	for key, records in pkg["content"].items():
		if key not in (requires.get("content_types") or []):
			errors.append(_("content/{0}.json: the collection isn't in requires.content_types.").format(key))
			continue
		definition = standard.get(key) or collections.get(key) or {"fields": []}
		fields = {f["fieldname"] for f in definition["fields"]}
		slugs = set()
		for r in records:
			unknown = set(r) - RECORD_KEYS
			bad = set(r.get("values") or {}) - fields
			if unknown or bad:
				errors.append(
					_("content/{0}.json “{1}”: unknown fields {2}.").format(
						key, r.get("title"), ", ".join(sorted(unknown | bad))
					)
				)
			if r.get("slug") in slugs:
				errors.append(_("content/{0}.json: slug {1} is used twice.").format(key, r.get("slug")))
			slugs.add(r.get("slug"))
	return {"errors": errors, "missing": missing, "ok": not errors and not missing}


def _segment_free(segment: str, taken: set) -> bool:
	from abenext_studio.engine import routing

	if segment in taken:
		return False
	try:
		routing.check_route("/" + segment)
		return True
	except routing.RouteError:
		return False


def plan_routes(pkg: dict) -> dict:
	"""Where each template page will live on this site. A page whose first path segment is already served by
	another app or a published Web Page moves, with every page below it, to a free segment (/work becomes
	/our-work, then /work-2…). Template links point at pages, not routes, so they follow (R48)."""
	from abenext_studio.engine import routing

	pages = {k: p for k, p in pkg["pages"].items() if p}
	firsts = {str(p.get("route", "/")).strip("/").split("/")[0] for k, p in pages.items() if k != "home"} - {""}
	moved, taken = {}, set(firsts)
	for seg in sorted(firsts):
		probe = "/" + seg
		try:
			routing.check_route(probe)
			continue
		except routing.RouteError as e:
			reason = str(e)
		for candidate in [f"our-{seg}", *[f"{seg}-{i}" for i in range(2, 10)]]:
			if _segment_free(candidate, taken):
				moved[seg] = (candidate, reason)
				taken.add(candidate)
				break
		else:
			moved[seg] = (None, reason)
	plan = {}
	for key, p in pages.items():
		wanted = str(p.get("route") or "/")
		seg = wanted.strip("/").split("/")[0]
		if key == "home" or seg not in moved:
			plan[key] = {"title": p.get("title"), "route": wanted, "wanted": wanted, "reason": None}
			continue
		new, reason = moved[seg]
		route = ("/" + new + wanted[len(seg) + 1 :]) if new else None
		plan[key] = {"title": p.get("title"), "route": route, "wanted": wanted, "reason": reason}
	return plan


def summary(pkg: dict) -> dict:
	m = pkg["manifest"]
	report = check(pkg)
	reg = get_registry()
	routes = plan_routes(pkg)
	blocked = [r["wanted"] for r in routes.values() if r["route"] is None]
	if blocked:
		report["missing"].append(_("A free address for {0}.").format(", ".join(blocked)))
		report["ok"] = False
	return {
		"id": m.get("id"),
		"name": m.get("name"),
		"version": m.get("version"),
		"summary": m.get("summary"),
		"thumbnail": f"/studio-preview/template-media/{m.get('id')}?file={THUMBNAIL}&v={pkg['sha256'][:8]}"
		if os.path.isfile(os.path.join(pkg["folder"], THUMBNAIL))
		else None,
		"status": m.get("status"),
		"motion_level": m.get("motion_level"),
		"categories": m.get("categories") or [],
		"author": (m.get("author") or {}).get("name"),
		"pages": [
			{"key": k, "title": (p or {}).get("title"), "route": (p or {}).get("route")}
			for k, p in pkg["pages"].items()
		],
		"route_plan": routes,
		"components": [
			{"id": cid, "wants": spec, "have": (reg.latest(cid).version if reg.latest(cid) else None)}
			for cid, spec in sorted(((m.get("requires") or {}).get("components") or {}).items())
		],
		"presets": [
			{"id": pid, "wants": spec, "have": (reg.preset(pid).version if reg.preset(pid) else None)}
			for pid, spec in sorted(((m.get("requires") or {}).get("presets") or {}).items())
		],
		"licence": m.get("licence") or {},
		"swatches": {
			k: v for k, v in theme_tokens(pkg)["colors"].items() if k in ("brand", "action", "ink", "surface-tint", "surface-dark")
		},
		"collections": {k: len(v) for k, v in pkg["content"].items()},
		"collection_labels": {
			k: ((collections.standard_definitions().get(k) or collections.get(k) or {}).get("label") or k)
			for k in pkg["content"]
		},
		"parts": [{k: p.get(k) for k in ("key", "label", "description")} for p in m.get("parts") or []],
		"sha256": pkg["sha256"],
		"errors": report["errors"],
		"missing": report["missing"],
		"installable": report["ok"] and (m.get("status") == "production" or bool(frappe.conf.developer_mode)),
	}


def list_packages() -> list[dict]:
	"""Templates in installed apps (site data packages aren't templates and aren't listed)."""
	out = []
	for pid in package_dirs():
		try:
			pkg = load(pid)
			if pkg["manifest"].get("kind", "template") != "template":
				continue
			out.append(summary(pkg))
		except Exception as e:
			out.append({"id": pid, "name": pid, "errors": [str(e)], "missing": [], "installable": False})
	return out


# ---------------------------------------------------------------- installation


class _Log:
	def __init__(self, inst):
		self.inst = inst
		self.steps = []
		self.created = []

	def step(self, name):
		self.steps.append({"step": name, "at": str(now_datetime())})
		self.save()

	def add(self, doctype, name):
		self.created.append([doctype, name])

	def save(self):
		frappe.db.set_value(
			"Studio Template Installation",
			self.inst,
			"step_log",
			json.dumps({"steps": self.steps, "created": self.created}, indent=1),
			update_modified=False,
		)


def create_website(package_id: str, idempotency_key: str | None = None) -> dict:
	"""Create this site's Studio website from a package, as drafts. Returns the installation."""
	from abenext_studio.permissions import require_capability

	require_capability("administer")
	pkg = load(package_id)
	if pkg["manifest"].get("kind", "template") != "template":
		raise PackageError(_("{0} is site data, not a template.").format(package_id))
	return _create(pkg, idempotency_key)


def create_website_from_folder(folder: str, idempotency_key: str | None = None) -> dict:
	"""Create this site's Studio website from a package folder on the server, such as a business's own site
	data kept outside the product (Studio Administrator; run from the bench)."""
	from abenext_studio.permissions import require_capability

	require_capability("administer")
	return _create(load_folder(folder), idempotency_key)


def create_from(pkg: dict, idempotency_key: str) -> dict:
	"""Create the website from a package already in memory: a template with someone's answers applied."""
	from abenext_studio.permissions import require_capability

	require_capability("administer")
	return _create(pkg, idempotency_key)


@licensed
def _create(pkg: dict, idempotency_key: str | None = None) -> dict:
	package_id = pkg["manifest"].get("id")
	info = summary(pkg)
	if info["errors"] or info["missing"]:
		raise PackageError(
			_("{0} can't be installed: {1}").format(
				info["name"], " ".join((info["errors"] + info["missing"])[:5])
			)
		)
	if pkg["manifest"]["status"] != "production" and not frappe.conf.developer_mode:
		raise PackageError(
			_("{0} is a concept: it can be previewed but not installed yet.").format(info["name"])
		)
	key = idempotency_key or f"{package_id}@{info['version']}:{pkg['sha256'][:16]}:create"
	existing = frappe.db.get_value(
		"Studio Template Installation", {"idempotency_key": key}, ["name", "status", "website"], as_dict=True
	)
	if existing and existing.status == "Installed":
		return {
			"installation": existing.name,
			"status": "Installed",
			"website": existing.website,
			"created": False,
		}
	if frappe.db.get_value("Studio Website", {}, "name"):
		raise PackageError(
			_(
				"This site already has a Studio website. A website can be created from a template only on a site without one."
			)
		)
	if existing:
		inst = frappe.get_doc("Studio Template Installation", existing.name)
		inst.db_set(
			{"status": "Installing", "error": None, "started_at": now_datetime(), "finished_at": None}
		)
	else:
		inst = frappe.get_doc(
			{
				"doctype": "Studio Template Installation",
				"template_id": package_id,
				"template_version": info["version"],
				"operation": "Create website",
				"status": "Installing",
				"idempotency_key": key,
				"package_sha256": pkg["sha256"],
				"installed_by": frappe.session.user,
				"started_at": now_datetime(),
			}
		).insert(ignore_permissions=True)
	frappe.db.commit()
	log = _Log(inst.name)
	try:
		website = _install(pkg, log)
		inst.db_set({"status": "Installed", "website": website, "finished_at": now_datetime()})
		log.save()
		frappe.db.commit()
		return {"installation": inst.name, "status": "Installed", "website": website, "created": True}
	except Exception as e:
		frappe.db.rollback()
		_cleanup(log)
		message = str(e) if isinstance(e, frappe.ValidationError) else f"{type(e).__name__}: {e}"
		inst.db_set({"status": "Failed", "error": message[:2000], "finished_at": now_datetime()})
		log.save()
		frappe.db.commit()
		if not isinstance(e, frappe.ValidationError):
			frappe.log_error(title=f"Studio template {package_id} failed", message=traceback.format_exc())
		raise PackageError(
			_("Installing {0} failed and was undone: {1}").format(info["name"], message)
		) from e


def _cleanup(log: _Log):
	frappe.flags.studio_deleting_website = True
	try:
		for doctype, name in reversed(log.created):
			if frappe.db.exists(doctype, name):
				frappe.delete_doc(doctype, name, force=True, ignore_permissions=True, delete_permanently=True)
		frappe.db.commit()
	finally:
		frappe.flags.studio_deleting_website = False


def _section_rows(pkg_id, page_key, sections, names, existing=None):
	rows = []
	for sec in sections:
		origin = f"{pkg_id}:{page_key}:{sec['key']}"
		rows.append(
			{
				"section_id": (existing or {}).get(origin) or new_section_id(),
				"origin_id": origin,
				"label": sec.get("label"),
				"component": sec["component"],
				"variant": sec.get("variant"),
				"anchor": sec.get("anchor"),
				"visibility": sec.get("visibility", "All"),
				"props": json.dumps(
					_resolve_refs(copy.deepcopy(sec.get("props") or {}), names), sort_keys=True
				),
				"style": json.dumps(sec["style"], sort_keys=True) if sec.get("style") else None,
				"animation": json.dumps(sec["animation"], sort_keys=True) if sec.get("animation") else None,
				"responsive": json.dumps(sec["responsive"], sort_keys=True)
				if sec.get("responsive")
				else None,
			}
		)
	return rows


def _shared_sections(pkg: dict) -> dict:
	"""{area: section} for the header and footer that every page having one has with the same settings."""
	from abenext_studio.engine import blocks

	out = {}
	for area in ("Header", "Footer"):
		found = [row for row in (blocks.edge_row(p["sections"], area) for p in pkg["pages"].values()) if row]
		settings = [json.dumps({**row, "key": None}, sort_keys=True) for row in found]
		if len(found) > 1 and len(set(settings)) == 1:
			out[area] = found[0]
	return out


def _install_blocks(pkg: dict, names: dict, website: str, log: _Log) -> dict:
	"""Create the shared header and footer. Returns {area: block name}."""
	pid, out = pkg["manifest"]["id"], {}
	for area, section in _shared_sections(pkg).items():
		row = _section_rows(pid, "shared", [section], names)[0]
		doc = frappe.get_doc(
			{
				"doctype": "Studio Block",
				"website": website,
				"title": _("Shared header") if area == "Header" else _("Shared footer"),
				"area": area,
				"origin_id": f"{pid}:shared:{area.lower()}",
				**{k: row.get(k) for k in ("component", "variant", "props", "style", "animation", "responsive")},
			}
		)
		doc.flags.ignore_studio_guard = True
		doc.insert(ignore_permissions=True)
		log.add("Studio Block", doc.name)
		out[area] = doc.name
	return out


def _install(pkg: dict, log: _Log) -> str:
	from abenext_studio.api import website as website_api
	from abenext_studio.engine.revisions import create_revision

	m = pkg["manifest"]
	pid = m["id"]

	log.step("collections")
	keys = m["requires"].get("content_types") or []
	collections.install_standard([k for k in keys if k in collections.standard_definitions()])

	log.step("website")
	data = pkg["website"]
	created = website_api.create_website(
		data["website_name"], idempotency_key=f"template:{pid}:{pkg['sha256'][:16]}"
	)
	website = frappe.get_doc("Studio Website", created["name"])
	log.add("Studio Website", website.name)
	frappe.flags.studio_template_install = True
	try:
		log.step("theme")
		theme = frappe.get_doc("Studio Theme", website.theme)
		theme.theme_name = pkg["theme"].get("theme_name") or m["name"]
		theme.tokens = json.dumps(theme_tokens(pkg), sort_keys=True)
		theme.origin_id = f"{pid}:theme"
		theme.flags.ignore_studio_guard = True
		theme.save(ignore_permissions=True)

		assets = {}
		if media_files(pkg):
			log.step("media")
			from abenext_studio.engine import media as media_engine

			for ref in sorted(media_files(pkg)):
				meta = pkg["media"].get(ref) or {}
				with open(os.path.join(pkg["folder"], "media", ref), "rb") as f:
					asset = media_engine.create_asset(
						f.read(), os.path.basename(ref), title=meta.get("title"), alt=meta.get("alt") or None, website=website.name
					)
				if meta.get("credit") and asset.meta.has_field("credit"):
					asset.db_set("credit", meta["credit"][:140])
				assets[ref] = asset.name
				log.add("Studio Asset", asset.name)
		pkg = {**pkg, "pages": _media_subst(pkg["pages"], assets), "content": _media_subst(pkg["content"], assets)}
		data = {**_media_subst(data, assets), **(pkg.get("details") or {})}  # details: the wizard's (engine/start.py)
		sample = 0 if m.get("kind") == "site" else 1

		log.step("pages")
		names = {}
		scaffold_home = website.home_page
		routes = plan_routes(pkg)
		for key, spec in pkg["pages"].items():
			if key == "home":
				names[key] = scaffold_home
				continue
			doc = frappe.get_doc(
				{
					"doctype": "Studio Page",
					"website": website.name,
					"title": spec["title"],
					"route": routes[key]["route"],
					"page_type": spec.get("page_type", "Standard"),
					"content_type": spec.get("content_type"),
					"status": "Draft",
					"origin_id": f"{pid}:{key}",
				}
			)
			doc.flags.ignore_studio_guard = True
			doc.insert(ignore_permissions=True)
			names[key] = doc.name
			log.add("Studio Page", doc.name)
		from abenext_studio.engine import blocks

		shared = _install_blocks(pkg, names, website.name, log)
		for key, spec in pkg["pages"].items():
			doc = frappe.get_doc("Studio Page", names[key])
			doc.title = spec["title"]
			doc.status = spec.get("status", "Draft")
			doc.seo_title = spec.get("seo_title")
			doc.seo_description = spec.get("seo_description")
			doc.origin_id = f"{pid}:{key}"
			doc.set("sections", _section_rows(pid, key, spec["sections"], names))
			for area, block in shared.items():
				edge = blocks.edge_row(doc.sections, area)
				if edge:
					blocks.reference(edge, block)
			doc.flags.ignore_studio_guard = True
			doc.save(ignore_permissions=True)
			create_revision(doc, "Template install")

		log.step("menus")
		for location, items in pkg["menus"].items():
			menu_name = frappe.db.get_value(
				"Studio Menu", {"website": website.name, "location": location}, "name"
			)
			menu = frappe.get_doc("Studio Menu", menu_name)
			menu.set("items", [])
			for it in items:
				parent = _menu_item(menu, it, names, None)
				for ch in it.get("children") or []:
					_menu_item(menu, ch, names, parent)
			menu.origin_id = f"{pid}:menu:{location.lower()}"
			menu.flags.ignore_studio_guard = True
			menu.save(ignore_permissions=True)
			create_revision(menu, "Template install")

		log.step("website details")
		for key, value in data.items():
			if key == "social_links":
				website.set("social_links", [])
				for link in value:
					website.append("social_links", link)
			elif key != "website_name":
				website.set(key, value)
		website.flags.ignore_studio_guard = True
		website.save(ignore_permissions=True)

		log.step("content")
		created_records = {}
		for key in keys:
			ct = collections.get(key)
			for r in pkg["content"].get(key, []):
				values = {}
				for f, v in (r.get("values") or {}).items():
					if isinstance(v, str) and v.startswith("@"):
						field = next((x for x in ct["fields"] if x["fieldname"] == f), None)
						if field and field["fieldtype"] == "Link":
							v = created_records.get((field["options"], v[1:]))
					values[f] = v
				doc = frappe.get_doc(
					{
						"doctype": ct["doctype"],
						"website": website.name,
						"title": r["title"],
						"slug": r["slug"],
						"studio_status": r.get("studio_status", "Draft"),
						"sort_order": r.get("sort_order", 0),
						"is_sample": sample,
						"origin_id": f"{pid}:{key}:{r['slug']}",
						**values,
					}
				)
				doc.insert(ignore_permissions=True)
				created_records[(key, r["slug"])] = doc.name
				log.add(ct["doctype"], doc.name)
	finally:
		frappe.flags.studio_template_install = False
	return website.name


def _menu_item(menu, it: dict, names: dict, parent_id):
	item_id = new_item_id()
	page = it.get("page")
	if it.get("heading"):
		link_type, url = "Heading", None
	elif page:
		link_type, url = "Page", None
	elif it.get("url"):
		link_type, url = "External URL", it["url"]
	elif it.get("anchor"):
		link_type, url = "Anchor", None
	else:
		link_type, url = "Page", None
	menu.append(
		"items",
		{
			"item_id": item_id,
			"label": it["label"],
			"link_type": link_type,
			"page": names.get(page[1:]) if page else (names.get("home") if link_type == "Page" else None),
			"anchor": it.get("anchor"),
			"url": url,
			"parent_item_id": parent_id,
			"description": it.get("description"),
			"badge_text": it.get("badge"),
			"icon": it.get("icon"),
			"opens_new_tab": 1 if it.get("new_tab") else 0,
		},
	)
	return item_id
