"""Where website enquiries go once they're saved: an email to the business, and an ERPNext Lead.

An enquiry is always kept as a Studio Enquiry first. Nothing here can make a visitor's message fail or get lost.
"""

import frappe
from frappe import _

LEAD_FAILED = "Studio enquiry: couldn't add the Lead"
EMAIL_FAILED = "Studio enquiry: notification email failed"


def recipients(website=None) -> list[str]:
	"""Who gets new enquiries: the addresses in Studio Settings, or else the website's contact email."""
	listed = frappe.db.get_single_value("Studio Settings", "enquiry_recipients") or ""
	out = [e.strip() for e in listed.split(",") if e.strip()]
	if out:
		return out
	email = website.get("contact_email") if website else None
	return [email] if email else []


def crm_available() -> bool:
	return bool(frappe.db.exists("DocType", "Lead"))


def crm_enabled() -> bool:
	return crm_available() and not frappe.db.get_single_value("Studio Settings", "enquiries_skip_crm")


def to_lead(values: dict, page: str) -> str | None:
	"""Add the enquiry to an ERPNext Lead: a comment on the Lead with that email, or a new Lead. All or nothing."""
	try:
		frappe.db.savepoint("studio_enquiry_lead")
		name = frappe.db.get_value("Lead", {"email_id": values["email"]}) or _new_lead(values)
		# Company and phone go in the note too: an existing Lead keeps its own details.
		product = values.get("product")
		if product and values.get("item_code"):
			product = f"{product} (item {values['item_code']})"
		note = "Website enquiry from {0}{1}:\n{5}Company: {2}\nPhone: {3}\n{6}\n{4}".format(
			page,
			f" (interested in {values['interest']})" if values.get("interest") else "",
			values.get("company") or "-",
			values.get("phone") or "-",
			values["message"],
			f"Product: {product}\n" if product else "",
			"".join(f"{label}: {value}\n" for label, value in _more(values)),
		)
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
		frappe.db.rollback(save_point="studio_enquiry_lead")
		frappe.log_error(title=LEAD_FAILED)
		return None


def _more(values: dict) -> list[tuple[str, str]]:
	"""The answers to the form's own questions, and which files came along."""
	out = [(a["label"], a["value"]) for a in values.get("answers") or []]
	if values.get("files"):
		out.append((_("Files (in Studio, Enquiries)"), ", ".join(values["files"])))
	return out


def _new_lead(values: dict) -> str:
	first, _sp, last = values["full_name"].partition(" ")
	lead = frappe.get_doc(
		{
			"doctype": "Lead",
			"first_name": first,
			"last_name": last,
			"email_id": values["email"],
			"company_name": values.get("company") or None,
			"mobile_no": values.get("phone") or None,
			"source": "Website" if frappe.db.exists("Lead Source", "Website") else None,
		}
	)
	lead.flags.ignore_mandatory = True
	lead.insert(ignore_permissions=True)
	return lead.name


def notify(enquiry: str, website, values: dict, page: str) -> None:
	to = recipients(website)
	if not to:
		return
	try:
		frappe.sendmail(
			recipients=to,
			reply_to=values["email"],
			subject=_("New website enquiry from {0}").format(values["full_name"]),
			message=frappe.render_template(
				"<p><b>{{ v.full_name }}</b> ({{ v.email }}{% if v.company %}, {{ v.company }}{% endif %}) wrote from {{ page }}:</p>"
				"{% if v.message %}<p style='white-space:pre-line'>{{ v.message }}</p>{% endif %}{% if v.interest %}<p>Interested in: {{ v.interest }}</p>{% endif %}{% if v.product %}<p>Product: {{ v.product }}{% if v.item_code %} ({{ v.item_code }}){% endif %}</p>{% endif %}"
				"{% for label, value in more %}<p style='white-space:pre-line'>{{ label }}: {{ value }}</p>{% endfor %}",
				{"v": {k: frappe.utils.escape_html(v) for k, v in values.items() if isinstance(v, str)}, "more": [[frappe.utils.escape_html(t) for t in row] for row in _more(values)], "page": frappe.utils.escape_html(page)},
			),
			reference_doctype="Studio Enquiry",
			reference_name=enquiry,
			add_unsubscribe_link=0,
			delayed=True,
		)
	except Exception:
		frappe.log_error(title=EMAIL_FAILED)
