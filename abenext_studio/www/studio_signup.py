"""Sign-up page for new customers at /studio-signup, and /studio-signup/<token> from their email. Only on the desk."""

import frappe

from abenext_studio.engine import signup

no_cache = 1


def get_context(context):
	if not signup.is_desk():
		raise frappe.PageDoesNotExistError
	s = signup.settings()
	context.no_cache = 1
	context.csrf_token = frappe.sessions.get_csrf_token() if frappe.session.user != "Guest" else ""
	context.closed = bool(signup.problems())
	context.base_domain = s.base_domain
	context.privacy_url, context.terms_url = s.privacy_url, s.terms_url
	context.token = str(frappe.form_dict.get("token") or "")
	context.state = context.problem = None
	if context.token and not context.closed:
		try:
			context.state = signup.describe(signup.by_token(context.token))
		except signup.SignupError as e:
			context.problem = str(e)
	return context
