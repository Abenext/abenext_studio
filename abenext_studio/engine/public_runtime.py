"""Public website runtime (architecture §14): serves the live publication's pre-rendered pages.

* It answers only routes listed in the live publication's manifest, and only as the website's
  "Serve the published website" setting allows (home page `/` only when explicitly enabled), so Frappe,
  ERPNext and other apps keep every other route.
* Prices and stock from ERPNext are the only part that isn't fixed: marked spots are filled in with values at most a
  minute old, for the items and price list pinned in the manifest (engine/erp_products.py).
* Redirects come from the same manifest, for addresses no published page uses (engine/redirects.py).
* It never reads drafts. The live pointer is cached for at most 10 s and dropped on every switch;
  page HTML is cached under a key that includes the publication number, so a stale entry can never
  mix two versions.
* Pages read from disk are checked against their SHA-256. A missing or changed file is never replaced
  by anything else: the last good copy is served if one is cached, otherwise a maintenance page (503),
  and administrators get an error log entry.
"""

import gzip
import hashlib
import os

import frappe
from werkzeug.wrappers import Response

from abenext_studio.engine import erp_products, language, redirects, seo
from abenext_studio.engine.publish import publication_dir, read_manifest

# Search engine files Studio answers on a site where no installed app replaces Frappe's own (engine/seo.py).
SEO_FILES = {"/sitemap.xml": "sitemap.xml", "/robots.txt": "robots.txt"}

# Never answered here, whatever a manifest says. Whole path segments: /app and /app/x, but not /apparel.
NEVER_SERVED = ("studio", "studio-preview", "studio-review", "api", "app", "assets", "files", "private")

LIVE_TTL = 10
HTML_TTL = 3600
GOOD_TTL = 24 * 3600

MAINTENANCE = (
	"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
	"<meta name=robots content=noindex><title>Back soon</title></head><body style='font-family:system-ui,sans-serif;"
	"display:grid;place-items:center;min-height:90vh;margin:0;color:#1f2937'><main style='text-align:center;padding:24px'>"
	"<h1 style='font-size:28px'>This page is temporarily unavailable</h1><p>Please try again in a few minutes.</p></main></body></html>"
)


def public_csp(script_hashes, sources=None) -> str:
	"""Policy for published pages. `sources` adds the analytics provider's hosts (R46) and nothing else;
	previews leave it out, so they never send analytics."""
	extra = {k: " " + " ".join(v) for k, v in (sources or {}).items() if v}
	return (
		"default-src 'self'; "
		f"script-src 'self' {' '.join(script_hashes)}{extra.get('script-src', '')}; style-src 'self'; "
		f"img-src 'self' data:{extra.get('img-src', '')}; font-src 'self'; "
		f"connect-src 'self'{extra.get('connect-src', '')}; object-src 'none'; base-uri 'self'; "
		"form-action 'self'; frame-ancestors 'none'"
	)


def live_info() -> dict:
	"""The live publication's route map and serving settings, cached for LIVE_TTL seconds."""
	data = frappe.cache.get_value("studio:live")
	if data is not None:
		return data
	data = {"none": True}
	if frappe.db.table_exists("Studio Publication"):
		row = frappe.db.get_value(
			"Studio Website", {}, ["name", "live_publication", "public_routing", "primary_domain"], as_dict=True
		)
		if row and row.live_publication:
			pub = frappe.get_doc("Studio Publication", row.live_publication)
			try:
				manifest = read_manifest(pub)
				data = {
					"website": row.name,
					"publication": pub.name,
					"seq": pub.seq,
					"routing": row.public_routing or "Studio pages",
					"dir": publication_dir(pub.website, pub.seq),
					"routes": manifest["routes"],
					"redirects": manifest.get("redirects") or {},
					"erp": manifest.get("erp"),
					"language": manifest.get("language"),
					"robots_txt": manifest.get("robots_txt") or "",
					"published_on": str(pub.finished_at or pub.creation)[:10],
					"domain": (row.primary_domain or "").strip().lower(),
					"csp": public_csp(manifest.get("csp_script_hashes") or [], manifest.get("csp_sources")),
				}
			except Exception:
				frappe.log_error(title=f"Studio: live publication {pub.name} can't be read")
				data = {"none": True, "broken": pub.name}
	frappe.cache.set_value("studio:live", data, expires_in_sec=LIVE_TTL)
	return data


def _request_route() -> str | None:
	req = getattr(frappe.local, "request", None)
	if req is None or req.method not in ("GET", "HEAD"):
		return None
	path = req.path or "/"
	if path != "/" and path.endswith("/"):
		path = path.rstrip("/")
	return path


PAUSED = (
	"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
	"<meta name=robots content=noindex><title>This website is paused</title></head><body style='font-family:system-ui,sans-serif;"
	"display:grid;place-items:center;min-height:90vh;margin:0;color:#1f2937'><main style='text-align:center;padding:24px'>"
	"<h1 style='font-size:28px'>This website is paused</h1><p>It isn't available at the moment.</p></main></body></html>"
)
# Signing in and Studio itself stay reachable on a paused website (R107).
PAUSED_OPEN = ("login", "update-password", "logout")


class StudioPausedRenderer:
	"""Every public page of a website whose account stopped paying (R107): `studio_paused` in its site_config.json,
	written by the sign-up desk (engine/lapse.py)."""

	def __init__(self, path=None, http_status_code=None):
		self.path = path
		self.http_status_code = http_status_code

	def can_render(self) -> bool:
		if not frappe.conf.get("studio_paused"):
			return False
		route = _request_route()
		if not route:
			return False
		first = route.split("/")[1]
		return first not in NEVER_SERVED and first not in PAUSED_OPEN

	def render(self) -> Response:
		return Response(PAUSED, status=503, content_type="text/html; charset=utf-8", headers={"Cache-Control": "no-store", "Retry-After": "86400"})


class StudioPublicRenderer:
	def __init__(self, path=None, http_status_code=None):
		self.path = path
		self.http_status_code = http_status_code
		self.info = None
		self.route = None
		self.redirect = None

	def can_render(self) -> bool:
		if self.http_status_code not in (None, 200):
			return False
		route = _request_route()
		if not route or route.split("/")[1] in NEVER_SERVED:
			return False
		info = live_info()
		if route in SEO_FILES:
			# Only where Frappe's own page would answer; another app's sitemap or robots.txt stays theirs.
			if info.get("none") or info["routing"] == "Off" or not seo.frappe_owns(SEO_FILES[route]):
				return False
			self.info, self.route = info, route
			return True
		if info.get("none") or info["routing"] == "Off":
			return False
		if route not in info["routes"]:
			self.redirect = (info.get("redirects") or {}).get(redirects.address_key(route))
			self.info, self.route = info, route
			return self.redirect is not None
		if route == "/" and info["routing"] != "Studio pages and home page":
			return False
		self.info, self.route = info, route
		return True

	def render(self) -> Response:
		if self.redirect:
			# no-cache: browsers would otherwise keep a 301 for good, and a rollback couldn't take it back.
			return Response(
				status=self.redirect["status"],
				headers={
					"Location": redirects.location(self.redirect["to"], frappe.local.request.query_string),
					"Cache-Control": "no-cache",
					"X-Studio-Publication": str(self.info["seq"]),
				},
			)
		if self.route in SEO_FILES:
			if self.route == "/sitemap.xml":
				body, mimetype = seo.sitemap_xml(self.info), "application/xml"
			else:
				body, mimetype = seo.robots_txt(self.info), "text/plain"
			return Response(
				body,
				status=200,
				mimetype=mimetype,
				headers={"Cache-Control": "public, max-age=3600", "X-Content-Type-Options": "nosniff"},
			)
		info, entry = self.info, self.info["routes"][self.route]
		key = f"studio:html:{info['publication']}:{self.route}"
		gz = frappe.cache.get_value(key)
		if gz is None:
			gz = _read_verified(os.path.join(info["dir"], entry["file"]), entry["gz_sha256"])
			if gz is None:
				gz = frappe.cache.get_value(f"studio:html-good:{info['publication']}:{self.route}")
				if gz is None:
					frappe.log_error(
						title=f"Studio: publication #{info['seq']} file for {self.route} is missing or changed"
					)
					return Response(
						MAINTENANCE,
						status=503,
						mimetype="text/html",
						headers={"Retry-After": "120", "Cache-Control": "no-store"},
					)
			else:
				frappe.cache.set_value(
					f"studio:html-good:{info['publication']}:{self.route}", gz, expires_in_sec=GOOD_TTL
				)
			frappe.cache.set_value(key, gz, expires_in_sec=HTML_TTL)

		sha = entry["sha256"]
		if entry.get("live"):  # the page is as published; only the marked prices and stock are today's
			html = erp_products.fill(
				gzip.decompress(gz).decode(),
				info.get("erp"),
				erp_products.fresh(info["publication"], info["erp"]) if info.get("erp") else None,
				language.LANGUAGES.get(info.get("language"), language.ENGLISH),
			).encode()
			gz, sha = gzip.compress(html, 5, mtime=0), hashlib.sha256(html).hexdigest()
		etag = f'"{sha}"'
		headers = {
			"ETag": etag,
			"Cache-Control": "no-cache",
			"Vary": "Accept-Encoding",
			"Content-Security-Policy": info["csp"],
			"X-Content-Type-Options": "nosniff",
			"Referrer-Policy": "strict-origin-when-cross-origin",
			"X-Frame-Options": "DENY",
			"X-Studio-Publication": str(info["seq"]),
		}
		req = frappe.local.request
		if etag in (req.headers.get("If-None-Match") or ""):
			return Response(status=304, headers=headers)
		if "gzip" in (req.headers.get("Accept-Encoding") or ""):
			headers["Content-Encoding"] = "gzip"
			body = gz
		else:
			body = gzip.decompress(gz)
		return Response(body, status=200, mimetype="text/html", headers=headers)


def _read_verified(path: str, gz_sha: str) -> bytes | None:
	try:
		with open(path, "rb") as f:
			data = f.read()
	except OSError:
		return None
	return data if hashlib.sha256(data).hexdigest() == gz_sha else None


def read_publication_page(pub, route: str) -> bytes | None:
	"""Uncompressed HTML of one route of any retained publication (for publication previews)."""
	manifest = read_manifest(pub)
	entry = manifest["routes"].get(route) or (manifest["not_found"] if route == "__404__" else None)
	if not entry:
		return None
	gz = _read_verified(
		os.path.join(publication_dir(pub.website, pub.seq), entry["file"]), entry["gz_sha256"]
	)
	if gz is None:
		return None
	html = gzip.decompress(gz)
	return erp_products.fill(html.decode(), None, None, language.ENGLISH).encode() if entry.get("live") else html
