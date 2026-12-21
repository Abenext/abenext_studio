# Copyright (c) 2026, Abenext. All rights reserved.
"""Public enquiry form (component form.enquiry).

Works for visitors on published pages, which are static and cached:
* With JavaScript, behaviour.js posts here with Accept: application/json and shows the real result.
  A signed-in visitor (an editor looking at the live site) first gets a CSRF token from form_token.
* Without JavaScript the browser posts the form and is redirected back to the page, to
  #<section>-sent or #<section>-error, which the component shows with :target.

Each enquiry is kept as a Studio Enquiry and, when ERPNext's Lead exists, added to a Lead (an existing
Lead with the same email gets a comment instead of a duplicate). There is deliberately no licence check:
enquiry collection keeps working when the Studio licence is read-only (decision R44).
"""

import re
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

LIMITS = {"full_name": 140, "email": 140, "company": 140, "phone": 40, "interest": 140, "message": 5000}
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
def submit_enquiry(full_name=None, email=None, message=None, company=None, phone=None, interest=None, page=None, form=None, url=None):
	page = _page(page)
	section = form if form and SECTION.match(form) else ""
	if url:  # honeypot: people never see this field
		return _done(True, _("Thank you. Your message has been sent."), page, section)

	values = {
		"full_name": (full_name or "").strip(),
		"email": (email or "").strip().lower(),
		"company": (company or "").strip(),
		"phone": (phone or "").strip(),
		"interest": (interest or "").strip(),
		"message": (message or "").strip(),
	}
	if not values["full_name"] or not values["message"]:
		return _done(False, _("Please enter your name and a message."), page, section)
	if not frappe.utils.validate_email_address(values["email"]):
		return _done(False, _("Please enter a valid email address."), page, section)
	for key, limit in LIMITS.items():
		if len(values[key]) > limit:
			return _done(False, _("Please shorten your {0}.").format(key.replace("_", " ")), page, section)

	website = frappe.db.get_value("Studio Website", {}, ["name", "contact_email", "website_name"], as_dict=True)
	enquiry = frappe.get_doc(
		{
			"doctype": "Studio Enquiry",
			**values,
			"status": "New",
			"website": website.name if website else None,
			"page_route": page,
			"form_section": section,
		}
	).insert(ignore_permissions=True)
	lead = _to_lead(values, page)
	if lead:
		enquiry.db_set("lead", lead, update_modified=False)
	_notify(website, values, page)
	frappe.db.commit()
	return _done(True, _("Thank you. Your message has been sent."), page, section)


def _to_lead(values, page):
	"""Add the enquiry to an ERPNext Lead. Never fails the visitor's submission."""
	if not frappe.db.exists("DocType", "Lead"):
		return None
	try:
		# Company and phone go in the note too: an existing Lead keeps its own details.
		note = "Website enquiry from {0}{1}:\n{2}\n{3}\n\n{4}".format(
			page,
			f" (interested in {values['interest']})" if values["interest"] else "",
			f"Company: {values['company'] or '-'}",
			f"Phone: {values['phone'] or '-'}",
			values["message"],
		)
		name = frappe.db.get_value("Lead", {"email_id": values["email"]})
		if not name:
			first, _sp, last = values["full_name"].partition(" ")
			lead = frappe.get_doc(
				{
					"doctype": "Lead",
					"first_name": first,
					"last_name": last,
					"email_id": values["email"],
					"company_name": values["company"] or None,
					"mobile_no": values["phone"] or None,
					"source": "Website" if frappe.db.exists("Lead Source", "Website") else None,
				}
			)
			lead.flags.ignore_mandatory = True
			lead.insert(ignore_permissions=True)
			name = lead.name
		frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Comment",
				"reference_doctype": "Lead",
				"reference_name": name,
				"content": frappe.utils.escape_html(note).replace("\n", "<br>"),
			}
		).insert(ignore_permissions=True)
		return name
	except Exception:
		frappe.log_error(title="Studio enquiry: couldn't add the Lead")
		return None


def _notify(website, values, page):
	to = website.contact_email if website else None
	if not to:
		return
	try:
		frappe.sendmail(
			recipients=[to],
			reply_to=values["email"],
			subject=_("New website enquiry from {0}").format(values["full_name"]),
			message=frappe.render_template(
				"<p><b>{{ v.full_name }}</b> ({{ v.email }}{% if v.company %}, {{ v.company }}{% endif %}) wrote from {{ page }}:</p>"
				"<p style='white-space:pre-line'>{{ v.message }}</p>{% if v.interest %}<p>Interested in: {{ v.interest }}</p>{% endif %}",
				{"v": {k: frappe.utils.escape_html(v) for k, v in values.items()}, "page": frappe.utils.escape_html(page)},
			),
			delayed=True,
		)
	except Exception:
		frappe.log_error(title="Studio enquiry: notification email failed")
