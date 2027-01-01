"""Signing in on a website from the Studio console of its account (engine/accounts.py, R104).

The console asks the website, in a process of its own, for a link (signup_site.login_link). The link works once,
within two minutes, and only for a login that has Studio roles and no Desk roles."""

import hashlib

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from abenext_studio.permissions import STUDIO_ROLES


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=30, seconds=60 * 60)
def enter(token: str | None = None):
	key = f"studio_login:{hashlib.sha256(str(token or '').encode()).hexdigest()}"
	email = frappe.cache.get_value(key) if token else None
	frappe.cache.delete_value(key)  # once only, whatever happens next
	roles = set(frappe.get_roles(email)) if email and frappe.db.exists("User", {"name": email, "enabled": 1}) else set()
	if not email or not roles & set(STUDIO_ROLES) or roles & {"System Manager", "Administrator"}:
		frappe.local.response["type"] = "redirect"
		frappe.local.response["location"] = "/login?redirect-to=/studio"
		frappe.msgprint(_("This link has expired. Open the website again from your Studio console."))
		return
	frappe.local.login_manager.login_as(email)
	frappe.local.response["type"] = "redirect"
	frappe.local.response["location"] = "/studio"


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=30, seconds=60 * 60)
def from_abenext(t: str | None = None):
	"""One login (R109): the customer's Abenext account sends them here with a signed ticket; they land in the console."""
	from abenext_studio.engine import handoff

	try:
		user = handoff.enter(t)
	except handoff.HandoffError as e:
		frappe.db.rollback()
		frappe.respond_as_web_page(_("Couldn't open the Studio console"), str(e), http_status_code=400, indicator_color="red")
		return
	frappe.db.commit()  # nosemgrep: the account and its licence are kept before the login
	frappe.local.login_manager.login_as(user)
	frappe.local.response["type"] = "redirect"
	frappe.local.response["location"] = "/studio-account"
