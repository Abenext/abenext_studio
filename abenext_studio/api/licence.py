"""Licence API: what Studio may do now, activation and "Check licence" (R66). Usable in every licence state."""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from abenext_studio.licensing import licence
from abenext_studio.permissions import has_capability, require_capability


def _payload() -> dict:
	admin = has_capability("administer")
	return {**licence.describe(details=admin), "can_manage": admin}


def _run(fn, *args):
	try:
		fn(*args)
	except licence.LicenceError as e:
		frappe.db.commit()  # keep what was learnt from the attempt (shown on the licence page)
		frappe.throw(str(e), licence.LicenceError, title=_("Licence"))


@frappe.whitelist(methods=["GET"])
def get_licence() -> dict:
	require_capability("open_studio")
	return _payload()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def activate(code: str) -> dict:
	require_capability("administer")
	_run(licence.activate, code)
	return _payload()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
def check() -> dict:
	"""Ask abenext.com now, for example right after paying."""
	require_capability("administer")
	_run(licence.refresh)
	return _payload()


@frappe.whitelist(methods=["POST"])
def refresh_if_due() -> dict:
	"""Called by the shell when the entitlement is due, so sites without a running scheduler stay up to date."""
	require_capability("open_studio")
	licence.refresh_if_due()
	return _payload()
