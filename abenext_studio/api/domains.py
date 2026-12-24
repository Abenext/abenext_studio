"""Domain check API (§17.4, R62). Studio looks and explains; it never changes DNS, nginx or certificates."""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from abenext_studio.api._util import get_website_name
from abenext_studio.engine import domains, own_domain
from abenext_studio.licensing.licence import licensed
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
	if wanted not in (primary, domains.variant(primary), *own_domain.connected()):
		raise frappe.PermissionError(_("Only the website's own domain can be checked. Change the domain in Settings first."))
	return domains.check(wanted)


@frappe.whitelist(methods=["GET"])
def get_state() -> dict:
	"""The website's addresses, and the domain it's waiting for."""
	require_capability("publish")
	return own_domain.state()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
@licensed
def ask(domain: str) -> dict:
	"""Ask the server's owner to connect a domain."""
	require_capability("administer")
	try:
		doc = own_domain.ask(domain)
	except (domains.DomainError, own_domain.OwnDomainError) as e:
		frappe.throw(str(e), type(e))
	return {"names": own_domain.look(doc), **own_domain.state()}


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
def look() -> dict:
	"""Look at the DNS of the domain that was asked for."""
	require_capability("administer")
	doc = own_domain.open_request()
	return {"names": own_domain.look(doc) if doc else [], **own_domain.state()}


@frappe.whitelist(methods=["POST"])
def withdraw() -> dict:
	require_capability("administer")
	own_domain.withdraw()
	return own_domain.state()
