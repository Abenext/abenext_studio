# Copyright (c) 2026, Abenext. All rights reserved.
"""Public enquiry form (component form.enquiry).

Works for visitors on published pages, which are static and cached:
* With JavaScript, behaviour.js posts here with Accept: application/json and shows the real result.
  A signed-in visitor (an editor looking at the live site) first gets a CSRF token from form_token.
* Without JavaScript the browser posts the form and is redirected back to the page, to
  #<section>-sent or #<section>-error, which the component shows with :target.

Each enquiry is kept as a Studio Enquiry and, when ERPNext's Lead exists and an
administrator hasn't switched it off, added to a Lead (an existing
Lead with the same email gets a comment instead of a duplicate). There is deliberately no licence check:
enquiry collection keeps working when the Studio licence is read-only (decision R44).
Extra questions and files: engine/form_fields.py.
"""

import json
import re
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from abenext_studio.engine import enquiries, erp_products, form_fields, language

LIMITS = {"full_name": 140, "email": 140, "company": 140, "phone": 40, "interest": 140, "message": 5000}
FIELD_WORDS = {
	"full_name": "Full name", "email": "Email", "company": "Company", "phone": "Phone", "interest": "I'm interested in",
	"message": "message",
}  # fmt: skip
SECTION = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


@frappe.whitelist(allow_guest=True, methods=["GET"])
def form_token():
	"""CSRF token for signed-in visitors; guests don't need one."""
	return {"csrf": frappe.sessions.get_csrf_token() if frappe.session.user != "Guest" else ""}


def _wants_json():
	return "application/json" in (frappe.get_request_header("Accept") or "")


def _page(value):
	"""Same-site path only, so the redirect can never leave the site."""
	path = (value or "").strip()
	if not path:
		ref = frappe.get_request_header("Referer") or ""
		path = urlsplit(ref).path if ref else "/"
	if not path.startswith("/") or path.startswith("//") or "\\" in path:
		path = "/"
	return path[:300]


def _done(ok, message, page, section):
	if _wants_json():
		if not ok:
			frappe.local.response.http_status_code = 417
		return {"ok": ok, "message": message}
	frappe.local.response.type = "redirect"
	frappe.local.response.location = f"{page}#{section}-{'sent' if ok else 'error'}" if section else page
	return None


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def submit_enquiry(full_name=None, email=None, message=None, company=None, phone=None, interest=None, page=None, form=None, url=None, about=None):
	page = _page(page)
	section = form if form and SECTION.match(form) else ""
	word = language.current().word
	if url:  # honeypot: people never see this field
		return _done(True, word("Thank you. Your message has been sent."), page, section)

	values = {
		"full_name": (full_name or "").strip(),
		"email": (email or "").strip().lower(),
		"company": (company or "").strip(),
		"phone": (phone or "").strip(),
		"interest": (interest or "").strip(),
		"message": (message or "").strip(),
	}
	asked = form_fields.of(section)
	# a form with its own questions says enough without a message
	if not values["full_name"] or not (values["message"] or any(q["required"] for q in asked["questions"])):
		return _done(False, word("Please enter your name and a message."), page, section)
	if not frappe.utils.validate_email_address(values["email"]):
		return _done(False, word("Please enter a valid email address."), page, section)
	for key, limit in LIMITS.items():
		if len(values[key]) > limit:
			return _done(False, word("Please shorten your {0}.").format(word(FIELD_WORDS[key])), page, section)

	try:
		answers = form_fields.read_answers(asked, frappe.form_dict)
		files = form_fields.read_files(asked)
	except form_fields.NotAccepted as e:
		return _done(False, word(e.reason).format(*e.values), page, section)

	website = frappe.db.get_value("Studio Website", {}, ["name", "contact_email", "website_name"], as_dict=True)
	# the product page the visitor came from; only one that's really on the website counts
	named = erp_products.named_in((about or "").strip()[:140]) or {}
	values.update({"product": named.get("product") or "", "item_code": named.get("item_code") or ""})
	frappe.db.savepoint("studio_enquiry")
	enquiry = frappe.get_doc(
		{
			"doctype": "Studio Enquiry",
			**values,
			"answers": json.dumps(answers, ensure_ascii=False) if answers else None,
			"status": "New",
			"website": website.name if website else None,
			"page_route": page,
			"form_section": section,
		}
	).insert(ignore_permissions=True)
	try:
		form_fields.keep(enquiry.name, files)
	except form_fields.NotAccepted as e:
		frappe.db.rollback(save_point="studio_enquiry")
		return _done(False, word(e.reason).format(*e.values), page, section)
	values.update({"answers": answers, "files": [name for name, _data in files]})
	lead = enquiries.to_lead(values, page) if enquiries.crm_enabled() else None
	if lead:
		enquiry.db_set("lead", lead, update_modified=False)
	enquiries.notify(enquiry.name, website, values, page)
	frappe.db.commit()
	return _done(True, word("Thank you. Your message has been sent."), page, section)
