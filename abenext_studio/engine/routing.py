"""Route rules and reserved routes (architecture §17.2).

Studio never captures a route that belongs to Frappe, ERPNext or any other installed app.
"""

import os
import re

import frappe
from frappe import _

# Prefixes owned by Frappe itself. A Studio route may not equal these or live below them.
STATIC_RESERVED = (
	"/app",
	"/api",
	"/assets",
	"/files",
	"/private",
	"/login",
	"/logout",
	"/update-password",
	"/me",
	"/desk",
	"/socket.io",
	"/website_script.js",
	"/studio",
	"/studio-preview",
	"/studio-review",
	"/printview",
	"/print",
	"/unsubscribe",
	"/robots.txt",
	"/sitemap.xml",
	"/favicon.ico",
)

_SEGMENT = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_ROUTE_LENGTH = 140


class RouteError(frappe.ValidationError):
	pass


# Frappe has a standard page at these addresses. A business wants its own there, so Studio may use them; when an
# installed app serves one of them itself, that app keeps it.
FRAPPE_GIVES_WAY = ("/about", "/contact")


def normalize_route(route: str | None) -> str:
	"""Trim, lowercase and add the leading slash. '' and '/' both mean the home page."""
	route = (route or "").strip().lower()
	if not route or route == "/":
		return "/"
	if not route.startswith("/"):
		route = "/" + route
	return route.rstrip("/") or "/"


def validate_route_format(route: str) -> None:
	if route == "/":
		return
	if len(route) > MAX_ROUTE_LENGTH:
		raise RouteError(_("Routes can be at most {0} characters long.").format(MAX_ROUTE_LENGTH))
	for segment in route.strip("/").split("/"):
		if not _SEGMENT.match(segment):
			raise RouteError(
				_(
					"Use only lowercase letters, numbers and single hyphens in routes, for example /about-us. '{0}' isn't allowed."
				).format(segment)
			)


# Arabic and Urdu letters in Latin ones, only to suggest an address; the same list is in the shell (lib/format.js).
LATIN = {
	"ا": "a", "أ": "a", "إ": "i", "آ": "a", "ب": "b", "پ": "p", "ت": "t", "ٹ": "t", "ث": "th", "ج": "j", "چ": "ch", "ح": "h",
	"خ": "kh", "د": "d", "ڈ": "d", "ذ": "dh", "ر": "r", "ڑ": "r", "ز": "z", "ژ": "zh", "س": "s", "ش": "sh", "ص": "s", "ض": "d",
	"ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q", "ك": "k", "ک": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n",
	"ں": "n", "ه": "h", "ہ": "h", "ھ": "h", "ة": "a", "و": "w", "ؤ": "w", "ي": "y", "ی": "y", "ى": "a", "ئ": "y", "ے": "e",
}  # fmt: skip
_MARKS = re.compile("[\u0621\u0640\u064b-\u0655\u0670]")  # vowel signs, hamza and the stretching line


def slugify(text: str) -> str:
	text = "".join(LATIN.get(c, c) for c in _MARKS.sub("", (text or "").lower()))
	text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
	return re.sub(r"-{2,}", "-", text)[:80] or "page"


def _www_routes(app: str) -> set[str]:
	"""Routes served by an app's www folder (index files map to their folder)."""
	routes = set()
	try:
		base = frappe.get_app_path(app, "www")
	except Exception:
		return routes
	if not os.path.isdir(base):
		return routes
	for folder, _dirs, files in os.walk(base):
		for name in files:
			stem, ext = os.path.splitext(name)
			if ext not in (".html", ".md", ".py") or stem.startswith("_") or stem == "__init__":
				continue
			rel = os.path.relpath(os.path.join(folder, stem), base).replace(os.sep, "/")
			if rel.endswith("/index") or rel == "index":
				rel = rel[: -len("index")].rstrip("/")
			routes.add(normalize_route(rel.replace("_", "-")))
			routes.add(normalize_route(rel))
	return routes


def get_reserved_routes() -> dict[str, str]:
	"""Route -> owner. Static Frappe routes plus routes discovered from installed apps."""
	reserved = {r: "frappe" for r in STATIC_RESERVED}
	for app in frappe.get_installed_apps():
		if app == "abenext_studio":
			continue
		for r in _www_routes(app):
			if r != "/" and not (app == "frappe" and r in FRAPPE_GIVES_WAY):
				reserved.setdefault(r, app)
		for rule in frappe.get_hooks("website_route_rules", app_name=app) or []:
			prefix = (rule.get("from_route") or "").split("<")[0]
			prefix = normalize_route(prefix)
			if prefix != "/":
				reserved.setdefault(prefix, app)
		for item in frappe.get_hooks("standard_portal_menu_items", app_name=app) or []:
			if item.get("route"):
				reserved.setdefault(normalize_route(item["route"]), app)
	return reserved


def reserved_owner(route: str) -> str | None:
	"""The app that owns this route (or a parent of it), or None if Studio may use it."""
	if route == "/":
		return None
	reserved = get_reserved_routes()
	parts = route.strip("/").split("/")
	for i in range(len(parts), 0, -1):
		candidate = "/" + "/".join(parts[:i])
		if candidate in reserved:
			return reserved[candidate]
	return None


# Website records other apps (or Desk users) publish at a route of their own.
DOC_ROUTE_DOCTYPES = (("Web Page", "published", "title"), ("Web Form", "published", "title"))


def doc_route_owner(route: str) -> str | None:
	"""A published Web Page or Web Form already answering this route, as "Web Page “Title”"."""
	if route == "/":
		return None
	plain = route.strip("/")
	for doctype, flag, title_field in DOC_ROUTE_DOCTYPES:
		if not frappe.db.table_exists(doctype):
			continue
		row = frappe.db.get_value(doctype, {"route": plain, flag: 1}, ["name", title_field], as_dict=True)
		if row:
			return f"{doctype} “{row.get(title_field) or row.name}”"
	return None


def check_route(route: str) -> str:
	"""Normalize, validate format and refuse reserved routes. Returns the normalized route."""
	route = normalize_route(route)
	validate_route_format(route)
	owner = reserved_owner(route)
	if owner:
		raise RouteError(
			_("The route {0} belongs to {1} and can't be used for a Studio page.").format(route, owner)
		)
	doc_owner = doc_route_owner(route)
	if doc_owner:
		raise RouteError(
			_(
				"The route {0} is already used by the published {1}. Unpublish it or choose another route."
			).format(route, doc_owner)
		)
	return route


def registered_owner(website: str, route: str, doctype: str | None = None, name: str | None = None) -> str | None:
	"""What already uses this address on the website, in words; None if it's free or used by the given record."""
	row = frappe.db.get_value(
		"Studio Route", {"website": website, "route": route}, ["ref_doctype", "ref_name"], as_dict=True
	)
	if not row or (row.ref_doctype == doctype and row.ref_name == name):
		return None
	if row.ref_doctype == "Studio Redirect":
		target = frappe.db.get_value("Studio Redirect", row.ref_name, "to_path")
		return _("the redirect to {0}").format(target)
	title = frappe.db.get_value(row.ref_doctype, row.ref_name, "title") if row.ref_doctype == "Studio Page" else None
	return title or row.ref_name


def register(doc, route: str, kind: str) -> None:
	"""Keep the one registry row of a page or redirect up to date."""
	row = frappe.db.get_value("Studio Route", {"ref_doctype": doc.doctype, "ref_name": doc.name}, "name")
	values = {"route": route, "website": doc.website, "kind": kind}
	if row:
		frappe.db.set_value("Studio Route", row, values, update_modified=False)
	else:
		frappe.get_doc(
			{"doctype": "Studio Route", "ref_doctype": doc.doctype, "ref_name": doc.name, **values}
		).insert(ignore_permissions=True)


def unregister(doc) -> None:
	frappe.db.delete("Studio Route", {"ref_doctype": doc.doctype, "ref_name": doc.name})


DETAIL_SUFFIX = "/{slug}"


def check_detail_route(route: str) -> str:
	"""A collection detail page's route pattern: an allowed route followed by /{slug}, e.g. /work/{slug}."""
	route = (route or "").strip().lower()
	if not route.startswith("/"):
		route = "/" + route
	route = route.rstrip("/")
	if not route.endswith(DETAIL_SUFFIX):
		raise RouteError(
			_("A collection detail page's route ends with /{slug}, for example /services/{slug}.")
		)
	prefix = route[: -len(DETAIL_SUFFIX)] or "/"
	if prefix == "/":
		raise RouteError(
			_("Put collection detail pages below a route of their own, for example /services/{slug}.")
		)
	return check_route(prefix) + DETAIL_SUFFIX


def detail_route(pattern: str, slug: str) -> str:
	return pattern.replace("{slug}", slug)
