"""Sign-up for new customers (engine/signup.py). Open to everyone, but only on the site set up for it."""

import functools

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from abenext_studio.engine import signup


def explained(fn):
	"""Send the reason along with a refusal, so the page can show it."""

	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		try:
			return fn(*args, **kwargs)
		except signup.SignupError as e:
			frappe.throw(str(e), signup.SignupError)

	return wrapper


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=200, seconds=60 * 60)
@explained
def check_address(address: str) -> dict:
	signup.require_open()
	try:
		address = signup.clean_address(address)
	except signup.SignupError as e:
		return {"free": False, "message": str(e)}
	free = signup.is_free(address)
	return {"free": free, "message": None if free else _("This address is taken. Choose another one.")}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
@explained
def request(business: str, person: str, email: str, address: str, agree: int = 0, time_zone: str | None = None, website: str | None = None) -> dict:
	"""`website` is a field people don't see; only programs fill it in."""
	signup.require_open()
	if website:
		return {"sent": True}
	if not frappe.utils.cint(agree):
		raise signup.SignupError(_("Agree to the privacy policy to continue."))
	signup.request(business, person, email, address, time_zone)
	return {"sent": True}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
@explained
def confirm(token: str, address: str) -> dict:
	return signup.describe(signup.confirm(token, address))


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
@explained
def create(token: str, code: str | None = None) -> dict:
	return signup.create(token, code)
