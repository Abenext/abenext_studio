"""Domain check API (§17.4, R62). Studio looks and explains; it never changes DNS, nginx or certificates."""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from abenext_studio.api._util import get_website_name
from abenext_studio.engine import domains
from abenext_studio.permissions import require_capability


@frappe.whitelist(allow_guest=True, methods=["GET"])
def whoami() -> dict:
	"""Answers a domain check: proves a domain reaches this site. Reveals nothing about the site."""
	frappe.local.response["http_status_code"] = 200
	return {"studio": domains.fingerprint()}


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
def check(domain: str | None = None) -> dict:
	"""Check the website's primary domain (or its www / bare variant)."""
	require_capability("publish")
	website = get_website_name()
	primary = frappe.db.get_value("Studio Website", website, "primary_domain") or frappe.local.site
	primary = domains.normalise(primary)
	wanted = domains.normalise(domain) if domain else primary
	if wanted not in (primary, domains.variant(primary)):
		raise frappe.PermissionError(_("Only the website's own domain can be checked. Change the domain in Settings first."))
	return domains.check(wanted)
