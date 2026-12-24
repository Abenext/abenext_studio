"""People who work in Studio (engine/people.py). Works without a licence too: access can always be managed."""

import frappe
from frappe.rate_limiter import rate_limit

from abenext_studio.api._util import parse
from abenext_studio.engine import mail, people
from abenext_studio.permissions import ROLE_DESCRIPTIONS, STUDIO_ROLES, require_capability


def _state(**more) -> dict:
	return {
		"people": people.listing(),
		"roles": [{"role": r, "text": ROLE_DESCRIPTIONS[r]} for r in STUDIO_ROLES],
		"can_create": people.may_create_logins(),
		"can_mail": mail.can_send(),
		**more,
	}


def _do(fn, *args) -> dict:
	"""Refusals carry their reason to the screen."""
	require_capability("administer")
	try:
		result = fn(*args)
	except (people.PeopleError, mail.MailError) as e:
		frappe.throw(str(e), type(e))
	return _state(result=result)


@frappe.whitelist(methods=["GET"])
def get_people() -> dict:
	require_capability("administer")
	return _state()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
def invite(email: str, name: str, roles) -> dict:
	return _do(people.invite, email, name, parse(roles, []))


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
def resend(user: str) -> dict:
	return _do(people.resend, user)


@frappe.whitelist(methods=["POST"])
def set_roles(user: str, roles) -> dict:
	return _do(people.set_roles, user, parse(roles, []))


@frappe.whitelist(methods=["POST"])
def remove(user: str) -> dict:
	return _do(people.remove, user)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def accept(token: str) -> dict:
	try:
		return {"path": people.accept(token)}
	except people.PeopleError as e:
		frappe.throw(str(e), people.PeopleError)
