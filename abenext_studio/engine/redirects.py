"""Redirects of a published site (architecture §6.3, §14, §17.5; R63).

A redirect sends visitors from an old address to a page, a file or another website. Redirects are drafts like
everything else: they're captured into a publication, checked with it, served from its manifest and restored by a
rollback. An address belongs to one page or one redirect, never both (Studio Route registry).

Matching is on the whole address, without capitals, a trailing slash or a ".html" ending: servers set up by bench
already remove the last two before a request reaches the site, so "/About.html" has to match as "/about".
"""

import re
import unicodedata
from urllib.parse import quote, unquote, urlsplit

import frappe
from frappe import _

from abenext_studio.engine import domains
from abenext_studio.engine.routing import MAX_ROUTE_LENGTH, RouteError, doc_route_owner, reserved_owner

STATUS_CODES = ("301", "302")
MAX_TARGET_LENGTH = 500

_BAD_SOURCE = re.compile(r"[\x00-\x1f\x7f<>\"'\\|^`{}*]")
_BAD_TARGET = re.compile(r"[\x00-\x1f\x7f<>\"\\|^`{}]")
_TARGET_PATH = re.compile(
	r"^/[A-Za-z0-9._~%/-]*(?:\?[A-Za-z0-9._~%=&+-]*)?(?:#[A-Za-z][A-Za-z0-9_.-]{0,62})?$"
)
_TARGET_URL = re.compile(r"^https?://[^\s<>\"'\\]+$", re.I)
_NEVER_TARGETS = ("/api", "/private")


def address_key(path: str) -> str:
	"""The form addresses are compared in: decoded, lowercase, no trailing slash, no .html ending."""
	key = unicodedata.normalize("NFC", unquote(path or "")).lower()
	key = key.rstrip("/")
	if key.endswith("/index.html"):
		key = key[: -len("/index.html")]
	elif key.endswith(".html"):
		key = key[: -len(".html")]
	return key.rstrip("/") or "/"


def check_source(value: str | None) -> str:
	"""Validate and normalise the old address. Raises RouteError with a plain reason."""
	raw = (value or "").strip()
	if not raw:
		raise RouteError(_("Enter the old address, for example /old-page."))
	if "://" in raw or raw.startswith("//"):
		raise RouteError(_("Enter only the part after the domain, for example /old-page."))
	if "?" in raw or "#" in raw:
		raise RouteError(_("The old address can't contain ? or #. Redirects match the address before them."))
	if "*" in raw:
		raise RouteError(_("Add one redirect for each address. Patterns with * aren't supported."))
	source = address_key(raw if raw.startswith("/") else "/" + raw)
	if source == "/":
		raise RouteError(_("The home page can't be redirected."))
	if _BAD_SOURCE.search(source):
		raise RouteError(_("The old address contains characters that can't be used in an address."))
	if any(part in ("", ".", "..") for part in source[1:].split("/")):
		raise RouteError(_("The old address has an empty or invalid part between slashes."))
	if len(source) > MAX_ROUTE_LENGTH:
		raise RouteError(_("Addresses can be at most {0} characters long.").format(MAX_ROUTE_LENGTH))
	owner = reserved_owner(source)
	if owner:
		raise RouteError(_("The address {0} belongs to {1} and can't be redirected.").format(source, owner))
	doc_owner = doc_route_owner(source)
	if doc_owner:
		raise RouteError(_("The address {0} is used by the published {1}.").format(source, doc_owner))
	return source


def _own_hosts(domain: str | None) -> set:
	domain = (domain or "").strip().lower()
	return {domain, domains.variant(domain)} if domain else set()


def check_target(value: str | None, domain: str | None = None) -> str:
	"""Validate the new address: a path on this site or a full web address. A full address on the website's own
	domain becomes a path, so it's checked like one."""
	target = (value or "").strip()
	if not target:
		raise RouteError(_("Enter the new address, for example /new-page."))
	if len(target) > MAX_TARGET_LENGTH:
		raise RouteError(_("The new address is too long."))
	if _TARGET_URL.match(target):
		try:
			parts = urlsplit(target)
			host = (parts.hostname or "").lower()
			_port = parts.port
		except ValueError:
			host = ""
		if not host or parts.username or parts.password:
			raise RouteError(_("The new address isn't a valid web address."))
		if host not in _own_hosts(domain):
			return target
		target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
		target += f"#{parts.fragment}" if parts.fragment else ""
	elif "://" in target or target.startswith("//") or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
		raise RouteError(_("Enter a path such as /new-page, or a full address starting with https://."))
	if not target.startswith("/"):
		target = "/" + target
	path, _sep, rest = target.partition("?") if "?" in target else target.partition("#")
	target = quote(path, safe="/%~") + (_sep + rest if _sep else "")
	if _BAD_TARGET.search(path) or not _TARGET_PATH.match(target) or "//" in path or ".." in unquote(path).split("/"):
		raise RouteError(_("The new address contains characters that can't be used in an address."))
	if any(address_key(path) == p or address_key(path).startswith(p + "/") for p in _NEVER_TARGETS):
		raise RouteError(_("Visitors can't be sent to {0}.").format(path))
	return target


def is_external(target: str) -> bool:
	return not target.startswith("/")


def target_key(target: str) -> str | None:
	"""The page address a target leads to, in the form addresses are compared in. None for other websites."""
	return None if is_external(target) else address_key(re.split(r"[?#]", target, maxsplit=1)[0])


def resolve(rows: list) -> tuple[dict, list]:
	"""The published map {old address: {"to", "status"}} and the addresses that go round in a circle.

	A redirect to an address that is itself redirected goes straight to the last one, so visitors and search
	engines make one hop. It's permanent only when every step is."""
	by_source = {r["from_path"]: r for r in rows}
	out, loops = {}, []
	for source, row in by_source.items():
		seen, status, current = {source}, str(row.get("status_code") or "301"), row
		while True:
			key = target_key(current["to_path"])
			if key in seen:
				loops.append(source)
				break
			following = by_source.get(key) if key else None
			if not following:
				out[source] = {"to": current["to_path"], "status": int(status)}
				break
			seen.add(key)
			current = following
			if str(current.get("status_code") or "301") == "302":
				status = "302"
	return out, loops


def location(target: str, query_string: bytes | str = b"") -> str:
	"""The Location header. The visitor's query (campaign tags, for example) is kept for addresses on this site
	that don't set their own."""
	if isinstance(query_string, bytes):
		query_string = query_string.decode("latin-1")
	query = quote(query_string or "", safe="=&%+-._~:/?@!$,;")
	if not query or is_external(target) or "?" in target:
		return target
	path, sep, fragment = target.partition("#")
	return f"{path}?{query}{sep}{fragment}"


def active_rows(website: str) -> list[dict]:
	return frappe.get_all(
		"Studio Redirect",
		filters={"website": website, "enabled": 1},
		fields=["name", "from_path", "to_path", "status_code", "draft_rev"],
		order_by="from_path asc",
	)


def check_rows(rows: list, published: dict, website: str) -> tuple[list, list]:
	"""Errors and warnings before publishing. `published` maps every route of the publication to its owner."""
	errors, warnings = [], []
	resolved, loops = resolve(rows)
	for source in loops:
		errors.append(_("The redirect from {0} leads back to itself.").format(source))
	for r in rows:
		source = r["from_path"]
		try:
			check_source(source)
		except RouteError as e:
			errors.append(_("Redirect from {0}: {1}").format(source, str(e)))
			continue
		if source in published:
			errors.append(
				_("The address {0} is redirected, but it's also used by {1}.").format(source, published[source])
			)
		key = target_key(r["to_path"])
		if source not in resolved or key is None or key == "/" or key in published or key in resolved:
			continue
		page = frappe.db.get_value(
			"Studio Route", {"website": website, "route": key, "ref_doctype": "Studio Page"}, "ref_name"
		)
		if page:
			errors.append(
				_("The redirect from {0} leads to “{1}”, which isn't included in the website.").format(
					source, frappe.db.get_value("Studio Page", page, "title") or key
				)
			)
		elif not reserved_owner(key) and not doc_route_owner(key):
			warnings.append(
				_("The redirect from {0} leads to {1}, which isn't a page of this website. Check that it works.").format(
					source, key
				)
			)
	return errors, warnings
