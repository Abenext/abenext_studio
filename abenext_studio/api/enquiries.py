"""Enquiries inbox API: read, search, sort out and export the messages visitors sent.

Messages hold personal details, so only people with `manage_enquiries` see them; others with Studio access see
counts at most. Nothing here checks the Studio licence: a business can always answer its visitors (R44).
"""

import csv
import io
import re

import frappe
from frappe import _
from frappe.utils import add_days, now_datetime

from abenext_studio.api._util import plain
from abenext_studio.permissions import require_capability

STATUSES = ("New", "Contacted", "Closed", "Spam")
PAGE = 30
FIELDS = [
	"name", "full_name", "email", "company", "phone", "status", "interest", "product", "item_code", "lead", "message", "notes",
	"page_route", "creation", "modified",
]  # fmt: skip
SEARCHED = ("full_name", "email", "company", "phone", "message")
PHONE = re.compile(r"^\+?[\d\s()./-]+$")
MAX_NOTES = 2000


def new_count() -> int:
	return frappe.db.count("Studio Enquiry", {"status": "New"})


def summary() -> dict:
	"""Numbers only, for the overview."""
	return {
		"new": new_count(),
		"recent": frappe.db.count(
			"Studio Enquiry", {"status": ["!=", "Spam"], "creation": [">=", add_days(now_datetime(), -30)]}
		),
	}


def _counts() -> dict:
	found = dict(frappe.db.sql("select status, count(*) from `tabStudio Enquiry` group by status"))
	return {s: found.get(s, 0) for s in STATUSES}


def _payload(row) -> dict:
	return {**{f: plain(row.get(f)) for f in FIELDS}, "creation": str(row.creation), "modified": str(row.modified)}


def _query(status: str | None, search: str | None) -> dict:
	"""Without a status: everything except spam."""
	if status and status not in STATUSES:
		frappe.throw(_("Choose one of: {0}.").format(", ".join(STATUSES)))
	filters = {"status": status or ["!=", "Spam"]}
	words = (search or "").strip()[:100]
	if words:
		# literally as typed: % and _ are ordinary signs here, which get_list's "like" can't express
		found = frappe.db.sql_list(
			"select name from `tabStudio Enquiry` where locate(%s, concat_ws('\n', {})) > 0".format(
				", ".join(f"`{f}`" for f in SEARCHED)
			),
			words,
		)
		filters["name"] = ["in", found or [""]]
	return {"filters": filters}


@frappe.whitelist(methods=["GET"])
def list_enquiries(status: str | None = None, search: str | None = None, start: int = 0) -> dict:
	"""One page of enquiries, newest first, with how many there are of each status."""
	require_capability("manage_enquiries")
	rows = frappe.get_list(
		"Studio Enquiry",
		**_query(status, search),
		fields=FIELDS,
		order_by="creation desc, name desc",
		limit_start=max(0, int(start)),
		limit_page_length=PAGE + 1,
	)
	return {
		"rows": [_payload(r) for r in rows[:PAGE]],
		"more": len(rows) > PAGE,
		"counts": _counts(),
		"can_delete": bool(frappe.has_permission("Studio Enquiry", "delete")),
		"can_export": bool(frappe.has_permission("Studio Enquiry", "export")),
		"has_leads": bool(frappe.db.exists("DocType", "Lead")),
	}


def _enquiry(name: str, permission: str):
	if not frappe.db.exists("Studio Enquiry", name):
		raise frappe.DoesNotExistError(_("That enquiry no longer exists."))
	doc = frappe.get_doc("Studio Enquiry", name)
	doc.check_permission(permission)
	return doc


@frappe.whitelist(methods=["GET"])
def get_enquiry(name: str) -> dict:
	require_capability("manage_enquiries")
	return _payload(_enquiry(name, "read"))


@frappe.whitelist(methods=["POST"])
def set_status(name: str, status: str) -> dict:
	require_capability("manage_enquiries")
	if status not in STATUSES:
		frappe.throw(_("Choose one of: {0}.").format(", ".join(STATUSES)))
	doc = _enquiry(name, "write")
	doc.status = status
	doc.save()
	return {"enquiry": _payload(doc), "counts": _counts()}


@frappe.whitelist(methods=["POST"])
def save_notes(name: str, notes: str | None = None, before: str | None = None) -> dict:
	"""Save the team's own notes. `before` is the text the person started from, so two people can't overwrite
	each other's notes."""
	require_capability("manage_enquiries")
	notes = (notes or "").strip()
	if len(notes) > MAX_NOTES:
		frappe.throw(_("Notes can have at most {0} characters.").format(MAX_NOTES))
	doc = _enquiry(name, "write")
	if (plain(doc.notes) or "").strip() != (before or "").strip():
		frappe.throw(_("Someone else changed these notes in the meantime. Copy yours, then open the enquiry again."))
	doc.notes = notes or None
	doc.save()
	return {"enquiry": _payload(doc)}


@frappe.whitelist(methods=["POST"])
def delete_enquiry(name: str) -> dict:
	"""Delete an enquiry for good, without the copy Frappe normally keeps: people may ask for their data to go."""
	require_capability("manage_enquiries")
	_enquiry(name, "delete")
	frappe.delete_doc("Studio Enquiry", name, delete_permanently=True)
	return {"deleted": name, "counts": _counts()}


def _cell(value) -> str:
	"""Text a spreadsheet shows as it is. Visitors write these values, so none may start a formula."""
	text = plain(str(value or ""))
	if text[:1] in ("=", "+", "-", "@", "\t", "\r") and not PHONE.match(text):
		return "'" + text
	return text


@frappe.whitelist(methods=["GET"])
def export_enquiries(status: str | None = None, search: str | None = None):
	"""The enquiries on screen as a CSV file (Studio Administrator)."""
	require_capability("manage_enquiries")
	frappe.has_permission("Studio Enquiry", "export", throw=True)
	rows = frappe.get_list(
		"Studio Enquiry", **_query(status, search), fields=FIELDS, order_by="creation desc", limit_page_length=0
	)
	out = io.StringIO()
	writer = csv.writer(out)
	writer.writerow(
		[_("Received"), _("Name"), _("Email"), _("Company"), _("Phone"), _("Interested in"), _("Message"), _("Page"), _("Status"), _("Notes"), _("Lead")]
	)
	for r in rows:
		writer.writerow(
			[str(r.creation)[:16]]
			+ [_cell(r.get(f)) for f in ("full_name", "email", "company", "phone", "interest", "message", "page_route", "status", "notes", "lead")]
		)
	frappe.response["type"] = "download"
	frappe.response["filename"] = f"enquiries-{now_datetime():%Y-%m-%d}.csv"
	frappe.response["filecontent"] = "\ufeff" + out.getvalue()
