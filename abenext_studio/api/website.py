"""Website-level Studio API: overview, creation and business details."""

import re
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.utils import get_fullname

from abenext_studio.api import enquiries
from abenext_studio.api._util import get_website_name, only_keys, parse, plain
from abenext_studio.engine import analytics, language, robots, seo
from abenext_studio.engine.revisions import cas_save
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

WEBSITE_FIELDS = (
	"website_name", "company_name", "tagline", "country", "contact_email", "contact_phone", "whatsapp",
	"address", "social_links", "theme", "home_page", "primary_domain",
	"language",
	"title_suffix",
)  # fmt: skip


def website_payload(doc) -> dict:
	theme_name = frappe.db.get_value("Studio Theme", doc.theme, "theme_name") if doc.theme else None
	return {
		"name": doc.name,
		"website_name": doc.website_name,
		"slug": doc.slug,
		"status": doc.status,
		"primary_domain": doc.primary_domain or frappe.local.site,
		"theme": doc.theme,
		"theme_name": theme_name,
		"home_page": doc.home_page,
		"company_name": doc.company_name,
		"tagline": doc.tagline,
		"country": doc.country,
		"contact_email": doc.contact_email,
		"contact_phone": doc.contact_phone,
		"whatsapp": doc.whatsapp,
		"address": doc.address,
		"language": doc.language or language.DEFAULT,
		"title_suffix": doc.title_suffix,
		"social_links": [{"network": r.network, "url": r.url} for r in doc.social_links],
		"draft_rev": doc.draft_rev,
		"live_publication": doc.get("live_publication"),
		"live_seq": doc.get("live_seq") or 0,
		"public_routing": doc.get("public_routing") or "Studio pages",
		"modified": str(doc.modified),
		"modified_by_name": get_fullname(doc.modified_by),
	}


def checklist(doc) -> list[dict]:
	"""Launch checklist computed from real records. 'later' marks steps that aren't built yet."""
	items = [
		{"key": "website", "label": _("Create your website"), "state": "done", "detail": doc.website_name}
	]
	contrast = (
		frappe.db.get_value("Studio Theme", doc.theme, ["contrast_ok", "contrast_report"], as_dict=True)
		if doc.theme
		else None
	)
	if not contrast:
		items.append(
			{
				"key": "theme",
				"label": _("Set up your brand"),
				"state": "todo",
				"detail": _("No theme selected"),
			}
		)
	else:
		report = frappe.parse_json(contrast.contrast_report or "{}")
		items.append(
			{
				"key": "theme",
				"label": _("Set up your brand"),
				"state": "done" if contrast.contrast_ok else "todo",
				"detail": _("Text is readable on every background")
				if contrast.contrast_ok
				else _("{0} text colour pairs are hard to read").format(report.get("failures", "?")),
			}
		)
	home_sections = (
		frappe.db.count("Studio Page Section", {"parent": doc.home_page, "parenttype": "Studio Page"})
		if doc.home_page
		else 0
	)
	items.append(
		{
			"key": "content",
			"label": _("Add content to your home page"),
			"state": "done" if home_sections else "todo",
			"detail": (_("1 section") if home_sections == 1 else _("{0} sections").format(home_sections))
			if home_sections
			else _("The home page has no sections yet"),
		}
	)
	header_items = frappe.db.sql(
		"""select count(*) from `tabStudio Menu Item` i join `tabStudio Menu` m on m.name = i.parent
		where m.website = %s and m.location = 'Header' and i.parenttype = 'Studio Menu'""",
		doc.name,
	)[0][0]
	items.append(
		{
			"key": "navigation",
			"label": _("Set up navigation"),
			"state": "done" if header_items else "todo",
			"detail": (
				_("1 item in the main menu")
				if header_items == 1
				else _("{0} items in the main menu").format(header_items)
			)
			if header_items
			else _("The main menu is empty"),
		}
	)
	has_details = bool(doc.company_name and doc.contact_email)
	items.append(
		{
			"key": "details",
			"label": _("Add your business details"),
			"state": "done" if has_details else "todo",
			"detail": _("Company name and contact email set")
			if has_details
			else _("Add your company name and contact email"),
		}
	)
	live_seq = doc.get("live_seq")
	items.append(
		{
			"key": "publish",
			"label": _("Publish your website"),
			"state": "done" if doc.get("live_publication") else "todo",
			"detail": _("Publication #{0} is live").format(live_seq)
			if doc.get("live_publication")
			else _("Check and publish from Publish & domains"),
		}
	)
	return items


@frappe.whitelist(methods=["GET"])
def get_overview() -> dict:
	require_capability("open_studio")
	name = get_website_name(required=False)
	if not name:
		return {"website": None}
	doc = frappe.get_doc("Studio Website", name)
	doc.check_permission("read")
	pages = frappe.get_all("Studio Page", filters={"website": name}, fields=["status"])
	return {
		"website": website_payload(doc),
		"counts": {
			"pages": len(pages),
			"included_pages": sum(1 for p in pages if p.status == "Included"),
			"sections": frappe.db.sql(
				"""select count(*) from `tabStudio Page Section` s join `tabStudio Page` p on p.name = s.parent
				where p.website = %s and s.parenttype = 'Studio Page'""",
				name,
			)[0][0],
			"menus": frappe.db.count("Studio Menu", {"website": name}),
		},
		"checklist": checklist(doc),
		"enquiries": enquiries.summary() if has_capability("view_analytics") or has_capability("manage_enquiries") else None,
		"analytics": analytics.describe(analytics.settings_of(doc)),
	}


@frappe.whitelist(methods=["POST"])
@licensed
def create_website(website_name: str, slug: str | None = None, idempotency_key: str | None = None) -> dict:
	"""Create the site's website with a starting theme, home page and menus (Studio Administrator).

	The idempotency key makes a retried request return the website it already created (C1/C7).
	"""
	require_capability("administer")
	from abenext_studio.engine.routing import slugify

	if idempotency_key:
		existing = frappe.db.get_value("Studio Website", {"idempotency_key": idempotency_key}, "name")
		if existing:
			return {"name": existing, "created": False}
	doc = frappe.get_doc(
		{
			"doctype": "Studio Website",
			"website_name": website_name,
			"slug": slugify(slug or website_name),
			"company_name": website_name,
			"primary_domain": frappe.local.site,
			"idempotency_key": idempotency_key or None,
		}
	).insert()
	return {"name": doc.name, "created": True}


def _social_links(rows) -> list[dict]:
	"""One link per network, each a web address."""
	out, seen = [], set()
	for row in rows or []:
		network, url = (row.get("network") or "").strip(), (row.get("url") or "").strip()
		if not url:
			frappe.throw(_("{0}: enter the address of the profile, or remove the row.").format(network or _("Social link")))
		parts = urlsplit(url)
		if parts.scheme not in ("https", "http") or "." not in (parts.hostname or "") or re.search(r"\s", url):
			frappe.throw(_("{0}: enter a full web address that starts with https://.").format(network))
		if network in seen and network != "Other":
			frappe.throw(_("{0} is listed twice.").format(network))
		seen.add(network)
		out.append({"network": network, "url": url})
	return out


def _domain(value) -> str | None:
	"""A plain host name. The site's own name is always fine, so test sites work too."""
	value = (value or "").strip().lower()
	value = re.sub(r"^https?://", "", value).rstrip("/")
	if value and value != frappe.local.site and not analytics._DOMAIN.match(value):
		frappe.throw(_("Enter a domain such as example.com, without a path."))
	return value or None


@frappe.whitelist(methods=["POST"])
@licensed
def save_website(base_rev: int | None, changes) -> dict:
	"""Save business details (content) or theme/home page/domain (design; checked by the controller)."""
	require_capability("edit_content")
	name = get_website_name()
	changes = only_keys(parse(changes, {}), WEBSITE_FIELDS, _("Website settings"))
	if "social_links" in changes:
		changes["social_links"] = _social_links(changes["social_links"])
	if "primary_domain" in changes:
		changes["primary_domain"] = _domain(changes["primary_domain"])

	def apply(doc):
		for key, value in changes.items():
			if key == "social_links":
				doc.set("social_links", [])
				for row in value or []:
					doc.append("social_links", {"network": row.get("network"), "url": row.get("url")})
			else:
				doc.set(key, value)

	doc = cas_save("Studio Website", name, base_rev, apply)
	return website_payload(doc)


@frappe.whitelist(methods=["GET"])
def get_analytics() -> dict:
	"""The analytics settings and what the shell shows for them (Studio Administrator)."""
	require_capability("administer")
	doc = frappe.get_doc("Studio Website", get_website_name())
	return {
		**analytics.settings_of(doc),
		**analytics.describe(analytics.settings_of(doc)),
		"providers": list(analytics.PROVIDERS),
		"consent_default": analytics.CONSENT_TEXT,
		"consent_max": analytics.CONSENT_TEXT_MAX,
		"pages": frappe.get_all(
			"Studio Page",
			filters={"website": doc.name, "page_type": ["!=", "Collection detail"]},
			fields=["name", "title", "route", "status"],
			order_by="title asc",
		),
		"draft_rev": doc.draft_rev,
	}


@frappe.whitelist(methods=["POST"])
@licensed
def save_analytics(
	base_rev: int | None,
	provider: str,
	domain: str | None = None,
	host: str | None = None,
	measurement_id: str | None = None,
	consent_text: str | None = None,
	consent_page: str | None = None,
) -> dict:
	"""Turn analytics on, change it or turn it off (Studio Administrator). Takes effect with the next publication;
	fields for other providers are cleared so nothing unused stays stored."""
	require_capability("administer")
	settings = {
		"provider": provider or analytics.NONE,
		"domain": (domain or "").strip().lower(),
		"host": (host or "").strip().rstrip("/"),
		"id": (measurement_id or "").strip().upper(),
		"consent_text": " ".join(plain(consent_text or "").split()),
		"consent_page": consent_page or None,
	}
	errors = analytics.validate(settings)
	if errors:
		frappe.throw("<br>".join(errors), title=_("Analytics settings"))
	plausible = settings["provider"] == analytics.PLAUSIBLE
	ga = settings["provider"] == analytics.GA4

	def apply(doc):
		doc.analytics_provider = settings["provider"]
		doc.analytics_domain = settings["domain"] if plausible else None
		doc.analytics_host = settings["host"] if plausible and settings["host"] else None
		doc.analytics_id = settings["id"] if ga else None
		doc.consent_text = settings["consent_text"] or None if ga else None
		doc.consent_page = settings["consent_page"] if ga else None

	cas_save("Studio Website", get_website_name(), base_rev, apply)
	return get_analytics()



def _indexable_routes(website: str) -> list[str]:
	"""Addresses of the pages that will be published and aren't hidden from search engines."""
	return frappe.get_all(
		"Studio Page",
		filters={"website": website, "status": "Included", "noindex": 0, "page_type": ["!=", "Collection detail"]},
		pluck="route",
		order_by="route asc",
	)


@frappe.whitelist(methods=["GET"])
def get_robots() -> dict:
	"""The website's own robots.txt text, the standard text it replaces and what visitors get after publishing."""
	require_capability("administer")
	doc = frappe.get_doc("Studio Website", get_website_name())
	text = doc.robots_txt or ""
	info = {"domain": (doc.primary_domain or "").strip().lower()}
	return {
		"text": text,
		"standard": seo.robots_txt(info),
		"result": seo.robots_txt({**info, "robots_txt": text}),
		"warnings": robots.warnings(text, _indexable_routes(doc.name)),
		"other_app": seo.other_owner("robots.txt"),
		"draft_rev": doc.draft_rev,
	}


@frappe.whitelist(methods=["POST"])
@licensed
def save_robots(base_rev: int | None, text: str | None = None) -> dict:
	"""Save the website's own robots.txt text; empty goes back to the standard text. Takes effect with the next
	publication (Studio Administrator)."""
	require_capability("administer")
	cas_save("Studio Website", get_website_name(), base_rev, lambda doc: doc.set("robots_txt", text or None))
	return get_robots()
