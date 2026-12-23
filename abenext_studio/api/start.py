"""The start wizard's API (Studio Administrator): save answers step by step, then create the draft website."""

import frappe
from frappe import _

from abenext_studio.api._util import parse
from abenext_studio.engine import fonts, language, media, packages, start
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability


def _payload(session=None) -> dict:
	session = session or start.active()
	data = start.answers(session)
	images = {}
	for field in ("logo", "logo_on_dark"):
		name = (data.get("look") or {}).get(field)
		if name and frappe.db.exists("Studio Asset", name):
			images[name] = media.asset_payload(frappe.get_doc("Studio Asset", name))
	return {
		"rev": session.draft_rev if session else 0,
		"step": session.current_step if session else start.STEPS[0],
		"data": data,
		"images": images,
		"unanswered": start.unanswered(data),
		"last_error": session.last_error if session and session.status == "Failed" else None,
	}


def _companies() -> list[str]:
	"""ERPNext companies the user may read, to copy contact details from."""
	if "erpnext" not in frappe.get_installed_apps() or not frappe.has_permission("Company", "read"):
		return []
	return frappe.get_list("Company", pluck="name", order_by="name asc", limit=50)


@frappe.whitelist(methods=["GET"])
def get_start() -> dict:
	"""Everything the wizard shows: the choices, and the answers given so far."""
	require_capability("open_studio")
	if not has_capability("administer"):
		return {"allowed": False}
	if frappe.db.get_value("Studio Website", {}, "name"):
		return {"allowed": True, "has_website": True}
	return {
		"allowed": True,
		"has_website": False,
		"templates": packages.list_packages(),
		"fonts": fonts.library(),
		"font_faces": fonts.all_faces(),
		"countries": frappe.get_all("Country", pluck="name", order_by="name asc"),
		"languages": list(language.LANGUAGES),
		"country": frappe.db.get_single_value("System Settings", "country") or "",
		"companies": _companies(),
		"limits": start.LIMITS,
		"state": _payload(),
	}


@frappe.whitelist(methods=["GET"])
def company_details(company: str) -> dict:
	"""Contact details of an ERPNext company, to fill in the first step. Nothing is saved."""
	require_capability("administer")
	if company not in _companies():
		frappe.throw(_("You can't read that company."), frappe.PermissionError)
	doc = frappe.get_doc("Company", company)
	return {
		"name": (doc.company_name or company)[: start.LIMITS["name"]],
		"country": doc.get("country") or "",
		"email": doc.get("email") or "",
		"phone": doc.get("phone_no") or "",
	}


@frappe.whitelist(methods=["POST"])
@licensed
def save_step(base_rev: int, step: str | None = None, data=None, go_to: str | None = None) -> dict:
	require_capability("administer")
	return _payload(start.save(base_rev, step, parse(data, {}), go_to))


@frappe.whitelist(methods=["POST"])
@licensed
def start_over() -> dict:
	require_capability("administer")
	start.start_over()
	return _payload()


@frappe.whitelist(methods=["POST"])
@licensed
def create_draft() -> dict:
	"""Create the website as drafts. Nothing is published."""
	require_capability("administer")
	return start.create()
