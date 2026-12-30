"""The Studio console at /studio-account: an account's websites (engine/accounts.py, R104). Only on the desk."""

import frappe

from abenext_studio.engine import accounts

no_cache = 1


def get_context(context):
	if not accounts.enabled():
		raise frappe.PageDoesNotExistError
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/studio-account"
		raise frappe.Redirect
	context.no_cache = 1
	context.csrf_token = frappe.sessions.get_csrf_token()
	try:
		account = accounts.for_user()
	except frappe.PermissionError as e:
		context.problem, context.state = str(e), None
		return context
	context.problem = None
	context.state = accounts.describe(account)
	return context
