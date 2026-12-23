"""Search engine details of a published site: titles, structured data, sitemap and robots.txt (R57–R59).

Titles: a page's own search engine title, or its title followed by the website's title ending.
Structured data: every published page of a website with a primary domain carries an Organization (business name,
home page, logo, social links) and, below the home page, a BreadcrumbList built from the routes above it that are
published. A case study's page adds a CreativeWork (R65). Components add their own types (FAQPage, Service,
SoftwareApplication).
Sitemap and robots.txt: Studio serves them only where Frappe's own pages would; when another app owns them (the
abenext.com website app does), Studio leaves them alone and that app lists the routes itself.
"""

import html
import json
import re
from xml.sax.saxutils import escape as xml_escape

import frappe


def title_suffix(website) -> str:
	return website.get("title_suffix") or f" · {website.get('website_name')}"


def page_title(page, website) -> str:
	if page.get("seo_title"):
		return page["seo_title"]
	if page.get("route") == "/":
		return website.get("website_name") + (f" · {website.get('tagline')}" if website.get("tagline") else "")
	return f"{page['title']}{title_suffix(website)}"


def record_seo(record: dict, page: dict, website) -> tuple[str, str | None]:
	"""Title and description of a collection record's detail page."""
	values = record.get("values") or {}
	title = (values.get("seo_title") or "").strip() or f"{record['title']}{title_suffix(website)}"
	description = (
		(values.get("seo_description") or "").strip()
		or values.get("summary")
		or page.get("seo_description")
		or None
	)
	return title, description


def _ld(data: dict) -> str:
	text = json.dumps({"@context": "https://schema.org", **data}, ensure_ascii=False, separators=(",", ":"))
	return '<script type="application/ld+json">' + text.replace("</", "<\\/") + "</script>"


def organization(website, base: str, logo_url: str | None) -> str:
	org = {"@type": "Organization", "name": website.get("company_name") or website.get("website_name"), "url": base + "/"}
	if logo_url:
		org["logo"] = base + logo_url if logo_url.startswith("/") else logo_url
	same = [s["url"] for s in website.get("social_links") or [] if (s.get("url") or "").startswith("https://")]
	if same:
		org["sameAs"] = same
	return _ld(org)


def breadcrumbs(route: str, titles: dict, base: str) -> str:
	"""Home, then each published route above this one, then this page. Empty for the home page."""
	if route == "/" or not route:
		return ""
	items = [("Home", "/")]
	parts = route.strip("/").split("/")
	for i in range(1, len(parts)):
		parent = "/" + "/".join(parts[:i])
		if parent in titles:
			items.append((titles[parent], parent))
	items.append((titles.get(route) or parts[-1], route))
	return _ld(
		{
			"@type": "BreadcrumbList",
			"itemListElement": [
				{"@type": "ListItem", "position": n, "name": name, "item": base + ("/" if path == "/" else path)}
				for n, (name, path) in enumerate(items, 1)
			],
		}
	)


CASE_STUDY = "studio.case-study"
MAX_LD_IMAGES = 6


def _page_text(body: str) -> str:
	"""The words a visitor can read in rendered sections."""
	body = re.sub(r"<(script|style)\b.*?</\1\s*>", " ", str(body), flags=re.S | re.I)
	return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())


def case_study(item: dict, body: str, url: str, website, base: str) -> str:
	"""CreativeWork for a case study's page, made by the website's business (R65).

	Search engines only accept details that visitors can see, so the summary, year, industry and pictures are left
	out when the page doesn't show them. The client is never named here: it's often a description ("Textile
	manufacturer"), which would be wrong as the name of an organisation. Illustrative pictures are left out too."""
	text = _page_text(body)

	def shown(value) -> str | None:
		value = " ".join(str(value or "").split())
		return value if value and re.search(rf"(?<!\w){re.escape(value)}(?!\w)", text) else None

	fields = {f["name"]: f.get("value") for f in item.get("fields") or []}
	work = {
		"@type": "CreativeWork",
		"name": item["title"],
		"url": url,
		"mainEntityOfPage": url,
		"creator": {
			"@type": "Organization",
			"name": website.get("company_name") or website.get("website_name"),
			"url": base + "/",
		},
	}
	description = shown(item.get("summary")) or shown((item.get("values") or {}).get("seo_description"))
	if description:
		work["description"] = description
	if shown(fields.get("year")) and 1900 <= int(fields["year"]) <= 2999:
		work["dateCreated"] = str(fields["year"])
	topics = [t for t in dict.fromkeys(shown(fields.get(n)) for n in ("industry", "sector")) if t]
	if topics:
		work["about"] = [{"@type": "Thing", "name": t} for t in topics]
	pictures = [fields.get("cover_image")] + [p.get("image") for p in fields.get("gallery") or []]
	images = []
	for p in pictures:
		src = p.get("src") if isinstance(p, dict) and not p.get("illustrative") else None
		if src and src in body and base + src not in images:
			images.append(base + src)
	if images:
		work["image"] = images[:MAX_LD_IMAGES]
	return _ld(work)


# ---------------------------------------------------------------- sitemap and robots.txt


# The Desk, but not pages whose address only starts with the same letters (/apparel).
DEFAULT_ROBOTS = "User-agent: *\nDisallow: /app$\nDisallow: /app/"


def frappe_owns(page_name: str) -> bool:
	"""True when Frappe's own www page answers this address (no installed app replaces it)."""
	from frappe.website.page_renderers.template_page import TemplatePage

	page = TemplatePage(page_name)
	return getattr(page, "app", None) == "frappe"


def other_owner(page_name: str) -> str | None:
	"""The installed app that answers this address instead of Studio, if any."""
	from frappe.website.page_renderers.template_page import TemplatePage

	app = getattr(TemplatePage(page_name), "app", None)
	return app if app and app != "frappe" else None


def sitemap_routes(info: dict) -> list[str]:
	"""Indexable routes of the live publication (the home page only when Studio serves it)."""
	out = []
	for route, entry in sorted(info["routes"].items()):
		if entry.get("noindex"):
			continue
		if route == "/" and info["routing"] != "Studio pages and home page":
			continue
		out.append(route)
	return out


def sitemap_xml(info: dict) -> str:
	from frappe.www import sitemap as frappe_sitemap

	from frappe.utils import get_url

	links, own = {}, get_url("").rstrip("/")
	for link in frappe_sitemap.get_context(frappe._dict())["links"]:
		loc = link["loc"]
		if loc.startswith(own):  # one host per sitemap: Frappe's pages on the primary domain too
			loc = site_url(info, loc[len(own) :] or "/")
		links[loc] = link.get("lastmod")
	lastmod = info.get("published_on") or frappe.utils.nowdate()
	for route in sitemap_routes(info):
		links[site_url(info, route)] = lastmod
	rows = "".join(
		f"<url><loc>{xml_escape(loc)}</loc>" + (f"<lastmod>{xml_escape(str(mod))}</lastmod>" if mod else "") + "</url>"
		for loc, mod in sorted(links.items())
	)
	return (
		'<?xml version="1.0" encoding="UTF-8"?>'
		f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>'
	)


def site_url(info: dict, path: str) -> str:
	"""Address on the website's primary domain (as in canonical links), else the site's own address."""
	from frappe.utils import get_url

	return f"https://{info['domain']}{path}" if info.get("domain") else get_url(path)


def robots_txt(info: dict) -> str:
	"""The website's own text as published (R64), else the one in Website Settings, else the standard rules;
	always with the sitemap."""
	text = (info.get("robots_txt") or frappe.get_single_value("Website Settings", "robots_txt") or "").strip()
	text = text or DEFAULT_ROBOTS
	if not re.search(r"^\s*sitemap\s*:", text, re.I | re.M):
		text += f"\n\nSitemap: {site_url(info, '/sitemap.xml')}"
	return text + "\n"
