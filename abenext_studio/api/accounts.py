"""The Studio console for accounts with several websites (engine/accounts.py, R104). Only on the sign-up desk,
only for the signed-in owner of an account."""

import functools

import frappe
from frappe.rate_limiter import rate_limit

from abenext_studio.engine import accounts


def explained(fn):
	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		try:
			return fn(*args, **kwargs)
		except accounts.AccountError as e:
			frappe.throw(str(e), accounts.AccountError)

	return wrapper


@frappe.whitelist(methods=["GET"])
def overview() -> dict:
	return accounts.describe(accounts.for_user())


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
@explained
def activate(code: str) -> dict:
	account = accounts.for_user()
	accounts.require_active(account)
	if account.licence_id:
		raise accounts.AccountError(frappe._("This account's licence is already activated."))
	accounts.activate(account, code)
	return accounts.describe(account.reload() or account)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
@explained
def refresh() -> dict:
	account = accounts.for_user()
	accounts.sync(account)
	return accounts.describe(account.reload() or account)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
@explained
def new_website(client: str, address: str, domain: str | None = None) -> dict:
	return accounts.new_website(accounts.for_user(), client, address, domain or None)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
@explained
def finish(website: str) -> dict:
	return accounts.finish(accounts.for_user(), website)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=120, seconds=60 * 60)
@explained
def open_website(website: str) -> dict:
	return accounts.open_website(accounts.for_user(), website)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
@explained
def remove_website(website: str) -> dict:
	return accounts.remove_website(accounts.for_user(), website)
