"""Integrations screen API: what the website is connected to, read from what really happened on this site."""

import frappe
from frappe import _
from frappe.utils import add_days, now_datetime
from frappe.utils.scheduler import is_scheduler_inactive

from abenext_studio.api._util import get_website_name, only_keys, parse
from abenext_studio.engine import analytics, engage, enquiries
from abenext_studio.engine.registry import get_registry
from abenext_studio.engine.revisions import cas_save
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import require_capability

MAX_CATCH_UP = 200
FIELDS = ("full_name", "email", "company", "phone", "interest", "message", "product", "item_code")


@frappe.whitelist(methods=["GET"])
def get_integrations() -> dict:
	require_capability("manage_integrations")
	website = frappe.get_doc("Studio Website", get_website_name())
	return {
		"enquiries": _enquiries(website),
		"email": _email(website),
		"crm": _crm(),
		"analytics": _analytics(website),
		"engage": _engage(website),
	}


def _enquiries(website) -> dict:
	"""Pages with an enquiry form that will be published, and how many enquiries came in."""
	forms = [c.id for c in get_registry().list_latest() if "forms" in (c.capabilities or ())]
	pages = (
		frappe.db.sql(
			"""select distinct p.name, p.title, p.route from `tabStudio Page` p join `tabStudio Page Section` s
			on s.parent = p.name and s.parenttype = 'Studio Page'
			where p.website = %s and p.status = 'Included' and s.hidden = 0 and s.component in %s order by p.route""",
			(website.name, tuple(forms)),
			as_dict=True,
		)
		if forms
		else []
	)
	return {
		"pages": pages,
		"total": frappe.db.count("Studio Enquiry"),
		"recent": frappe.db.count("Studio Enquiry", {"creation": [">=", add_days(now_datetime(), -30)]}),
		"last": _date(frappe.db.get_value("Studio Enquiry", {}, "creation", order_by="creation desc")),
	}


def _date(value) -> str | None:
	return str(value) if value else None


def _outgoing() -> bool:
	"""Whether this site has an email account to send with. A muted site has none that reaches anyone."""
	from frappe.email.doctype.email_account.email_account import EmailAccount

	if frappe.conf.get("mute_emails"):
		return False
	return bool(EmailAccount.find_one_by_filters(enable_outgoing=1, default_outgoing=1) or EmailAccount.find_from_config())


def _email(website) -> dict:
	last = frappe.db.get_value(
		"Email Queue",
		{"reference_doctype": "Studio Enquiry"},
		["status", "creation", "error"],
		order_by="creation desc",
		as_dict=True,
	)
	return {
		"recipients": enquiries.recipients(website),
		"own": frappe.db.get_single_value("Studio Settings", "enquiry_recipients") or "",
		"contact_email": website.contact_email,
		"can_send": _outgoing(),
		"muted": bool(frappe.conf.get("mute_emails")),
		"scheduler_off": is_scheduler_inactive(verbose=False),
		"last": {"status": last.status, "at": str(last.creation), "error": _reason(last.error)} if last else None,
	}


def _reason(trace: str | None) -> str | None:
	"""The last line of an error, which says what went wrong."""
	lines = [line.strip() for line in (trace or "").splitlines() if line.strip()]
	return frappe.utils.strip_html(lines[-1])[:240] if lines else None


def _crm() -> dict:
	available = enquiries.crm_available()
	out = {"available": available, "enabled": enquiries.crm_enabled(), "last": None, "waiting": 0, "error": None}
	if not available:
		return out
	last = frappe.db.get_value(
		"Studio Enquiry", {"lead": ["is", "set"]}, ["lead", "creation"], order_by="creation desc", as_dict=True
	)
	failed = frappe.db.get_value(
		"Error Log", {"method": enquiries.LEAD_FAILED}, ["error", "creation"], order_by="creation desc", as_dict=True
	)
	out["last"] = {"lead": last.lead, "at": str(last.creation)} if last else None
	out["waiting"] = frappe.db.count("Studio Enquiry", _waiting())
	if failed and out["waiting"] and (not last or failed.creation >= last.creation):
		out["error"] = {"at": str(failed.creation), "reason": _reason(failed.error)}
	return out


def _waiting() -> dict:
	return {"lead": ["is", "not set"], "status": ["!=", "Spam"]}


def _analytics(website) -> dict:
	from abenext_studio.api.publish import _analytics_state

	live = (
		frappe.db.get_value("Studio Publication", website.live_publication, ["name"], as_dict=True)
		if website.live_publication
		else None
	)
	return {**_analytics_state(website.name, live), "published": bool(live), "off": analytics.NONE}


def _engage(website) -> dict:
	"""Chat and phone from Abenext Engage (R108): the draft setting and what the live publication sends."""
	live = None
	if website.live_publication:
		from abenext_studio.engine.publish import read_manifest

		try:
			live = bool(read_manifest(frappe.get_doc("Studio Publication", website.live_publication)).get("engage"))
		except Exception:
			live = None
	return {
		**engage.describe(engage.settings_of(website)),
		"live": live,
		"published": bool(website.live_publication),
		"domain": website.primary_domain or frappe.local.site,
		"draft_rev": website.draft_rev,
	}


@frappe.whitelist(methods=["POST"])
@licensed
def save_engage(base_rev: int | None = None, enabled: bool = False, line: str | None = None) -> dict:
	"""Switch Engage's buttons on or off, and take the host and key from the line copied in Engage.
	Only those two values are kept; the pasted line itself is never stored. Takes effect with the next publication."""
	require_capability("manage_integrations")
	enabled = bool(frappe.utils.cint(enabled))
	found = None
	if (line or "").strip():
		found = engage.parse(line)
		if not found:
			frappe.throw(engage.problem(), title=_("Chat and phone"))
	website = frappe.get_doc("Studio Website", get_website_name())
	if enabled and not found and not engage.valid(engage.settings_of(website)):
		frappe.throw(_("Paste the line from Abenext Engage first."), title=_("Chat and phone"))

	def apply(doc):
		doc.engage_enabled = 1 if enabled else 0
		if found:
			doc.engage_host, doc.engage_key = found

	cas_save("Studio Website", website.name, base_rev, apply)
	return get_integrations()


@frappe.whitelist(methods=["POST"])
@licensed
def save_integrations(changes) -> dict:
	"""Who gets enquiries by email, and whether they are added to ERPNext Leads."""
	require_capability("manage_integrations")
	changes = only_keys(parse(changes, {}), ("recipients", "crm"), _("Integrations"))
	doc = frappe.get_doc("Studio Settings")
	if "recipients" in changes:
		doc.enquiry_recipients = changes["recipients"]
	if "crm" in changes:
		if changes["crm"] and not enquiries.crm_available():
			frappe.throw(_("ERPNext isn't installed on this site, so there are no Leads to add enquiries to."))
		doc.enquiries_skip_crm = 0 if changes["crm"] else 1
	doc.save(ignore_permissions=True)
	return get_integrations()


@frappe.whitelist(methods=["POST"])
@licensed
def send_test_email() -> dict:
	"""Send a test to the people who get enquiries, straight away, so a problem shows here and now."""
	require_capability("manage_integrations")
	website = frappe.get_doc("Studio Website", get_website_name())
	to = enquiries.recipients(website)
	if not to:
		frappe.throw(_("Add an email address first."))
	if not _outgoing():
		frappe.throw(_("This site has no email account to send with. Set one up in Email Account first."))
	try:
		frappe.sendmail(
			recipients=to,
			subject=_("Test: website enquiries for {0}").format(website.website_name),
			message="<p>{}</p>".format(
				frappe.utils.escape_html(
					_("This is a test from Abenext Studio. New enquiries from your website will arrive at this address.")
				)
			),
			add_unsubscribe_link=0,
			now=True,
		)
	except Exception as e:
		frappe.throw(_("The email couldn't be sent: {0}").format(frappe.utils.escape_html(str(e) or type(e).__name__)))
	return {"sent_to": to}


@frappe.whitelist(methods=["POST"])
@licensed
def add_waiting_to_crm() -> dict:
	"""Add enquiries that have no Lead yet, oldest first: from a time it was switched off, or after an error."""
	require_capability("manage_integrations")
	if not enquiries.crm_enabled():
		frappe.throw(_("Switch on adding enquiries to ERPNext first."))
	added = 0
	for row in frappe.get_all(
		"Studio Enquiry",
		filters=_waiting(),
		fields=["name", "page_route", *FIELDS],
		order_by="creation asc",
		limit_page_length=MAX_CATCH_UP,
	):
		lead = enquiries.to_lead({k: row.get(k) or "" for k in FIELDS}, row.page_route or "/")
		if not lead:
			break  # the reason is on the screen; the others would fail the same way
		frappe.db.set_value("Studio Enquiry", row.name, "lead", lead, update_modified=False)
		added += 1
	return {"added": added, **get_integrations()}
