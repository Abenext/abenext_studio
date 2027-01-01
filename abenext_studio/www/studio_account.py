"""The Studio console at /studio-account: an account's websites (engine/accounts.py, R104). Only on the desk."""

import frappe

from abenext_studio.engine import accounts

no_cache = 1


def get_context(context):
	if not accounts.enabled():
		raise frappe.PageDoesNotExistError
	context.no_cache = 1
	from abenext_studio.engine import signup

	context.privacy_url = signup.settings().privacy_url
	if frappe.session.user == "Guest":
		# Software houses arrive here from their abenext.com portal: sign in, or open the account the first time.
		context.guest, context.problem, context.state = True, None, None
		# One login (R109): customers open the console from their Abenext account; no separate sign-up.
		context.handoff = len(frappe.conf.get("studio_handoff_secret") or "") >= 32
		from abenext_studio.licensing import licence

		context.portal = licence.PORTAL
		return context
	context.guest = False
	context.csrf_token = frappe.sessions.get_csrf_token()
	try:
		account = accounts.for_user()
	except frappe.PermissionError as e:
		context.problem, context.state = str(e), None
		return context
	context.problem = None
	context.state = accounts.describe(account)
	return context
