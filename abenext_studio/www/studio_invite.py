"""/studio-invite/<token>: accept an invitation to Studio. The button, not opening the page, uses it: mail programs
open links on their own."""

import frappe

from abenext_studio.engine import people

no_cache = 1


def get_context(context):
	token = str(frappe.form_dict.get("token") or "")
	if not token:
		raise frappe.PageDoesNotExistError
	context.no_cache = 1
	context.csrf_token = frappe.sessions.get_csrf_token() if frappe.session.user != "Guest" else ""
	context.token, context.problem, context.person = token, None, None
	try:
		context.person = people.by_token(token).full_name
		context.website = people._website()
	except people.PeopleError as e:
		context.problem = str(e)
	return context
