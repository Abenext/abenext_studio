"""A website's own domain, from the customer's side (R99).

The customer enters the domain and sets the DNS records Studio shows. Studio watches the DNS and tells the server's
owner when it's ready; the owner connects it with one command (abenext_studio/domain.py). Nothing here changes DNS,
the web server or a certificate.
"""

import frappe
from frappe import _
from frappe.utils import add_days, get_fullname, now_datetime

from abenext_studio.engine import domains, mail
from abenext_studio.licensing.licence import LicenceReadOnly

DOCTYPE = "Studio Domain Request"
OPEN = ("Waiting for DNS", "Ready")
WATCH_DAYS = 60


class OwnDomainError(frappe.ValidationError):
	pass


def open_request():
	name = frappe.db.get_value(DOCTYPE, {"status": ["in", OPEN]}, "name", order_by="creation desc")
	return frappe.get_doc(DOCTYPE, name) if name else None


def connected() -> list[str]:
	"""Domains of this site besides its first address."""
	return [d for d in domains.site_domains() if d != frappe.local.site.lower()]


def names(domain: str) -> list[dict]:
	"""Whether the domain and its www or bare form point to this server, and only there."""
	ours, out = set(domains.server_addresses()), []
	for name in (domain, domains.variant(domain)):
		found = domains.resolve(name)["addresses"]
		if not found:
			state, text = "missing", _("Doesn't point anywhere yet.")
		elif not ours:
			state, text = "unknown", _("Points to {0}. The address of this server isn't known; its owner enters it in Studio's settings.").format(", ".join(found))
		elif set(found) <= ours:
			state, text = "ok", _("Points to this server.")
		elif set(found) & ours:
			state, text = "mixed", _("Points to this server and to others ({0}). Remove the other records.").format(", ".join(a for a in found if a not in ours))
		else:
			state, text = "elsewhere", _("Points to another server ({0}). If you use a proxy such as Cloudflare's, switch it off until the domain is connected.").format(", ".join(found))
		out.append({"name": name, "state": state, "text": text})
	return out


def ask(domain: str):
	domain = domains.normalise(domain)
	taken = domains.site_domains()
	if domain in taken:
		raise OwnDomainError(_("{0} is already an address of this website.").format(domain))
	if any(domain.endswith(f".{t}") or t.endswith(f".{domain}") for t in [frappe.local.site.lower()]):
		raise OwnDomainError(_("Enter a domain of your own, for example example.com."))
	if doc := open_request():
		if doc.domain == domain:
			return doc
		doc.db_set("status", "Withdrawn")
	doc = frappe.get_doc({"doctype": DOCTYPE, "domain": domain, "status": "Waiting for DNS", "requested_by": frappe.session.user})
	return doc.insert(ignore_permissions=True)


def withdraw():
	if doc := open_request():
		doc.db_set("status", "Withdrawn")


def look(doc) -> list[dict]:
	"""Look at the DNS now, and tell the server's owner once when the domain has become ready."""
	found = names(doc.domain)
	ready = found[0]["state"] == "ok"
	if ready and doc.status == "Waiting for DNS":
		doc.db_set({"status": "Ready", "ready_on": now_datetime()})
		_tell_host(doc)
	elif not ready and doc.status == "Ready":
		doc.db_set("status", "Waiting for DNS")
	return found


def _tell_host(doc):
	to = frappe.conf.get("studio_host_email")
	if not to or not mail.can_send():
		return
	website = frappe.db.get_value("Studio Website", {}, "website_name") or frappe.local.site
	try:
		mail.send(
			to,
			_("Domain ready to connect: {0}").format(doc.domain),
			[
				_("{0} ({1}) asked for {2}. Its DNS points to this server now.").format(website, frappe.local.site, doc.domain),
				_("Connect it on the server, in the bench's folder:"),
				f"bench --site {frappe.local.site} execute abenext_studio.domain.connect --kwargs \"{{'domain': '{doc.domain}'}}\"",
			],
		)
	except mail.MailError:
		pass  # it's in the Error Log, and `abenext_studio.domain.requests` lists the request too


def watch():
	"""Hourly: DNS changes take effect while nobody is looking."""
	doc = open_request()
	if doc and doc.status == "Waiting for DNS" and doc.creation > add_days(now_datetime(), -WATCH_DAYS):
		look(doc)


def state() -> dict:
	doc = open_request()
	website = frappe.db.get_value("Studio Website", {}, ["primary_domain", "live_publication"], as_dict=True) or frappe._dict()
	live = frappe.db.get_value("Studio Publication", website.live_publication, "creation") if website.live_publication else None
	last = frappe.db.get_value(DOCTYPE, {"status": "Connected"}, ["domain", "connected_on"], order_by="connected_on desc", as_dict=True)
	return {
		"first": frappe.local.site,
		"main": (website.primary_domain or frappe.local.site).strip().lower(),
		"connected": connected(),
		# connected after the live website was made: its pages still name the old address to search engines
		"publish_again": bool(last and live and last.connected_on and last.connected_on > live),
		"request": {"domain": doc.domain, "status": doc.status, "asked_on": str(doc.creation), "by": get_fullname(doc.requested_by)} if doc else None,
		"records": domains.records(doc.domain, domains.server_addresses()) if doc else [],
	}


# ---------------------------------------------------------------- called by the owner's command, inside this site


def finish(domain: str):
	doc = open_request()
	if doc and doc.domain == domain:
		doc.db_set({"status": "Connected", "connected_on": now_datetime()})
	set_main(domain)
	if doc and mail.can_send() and "@" in (doc.requested_by or ""):
		try:
			mail.send(
				doc.requested_by,
				_("{0} is connected").format(domain),
				[_("Your website now answers at {0}, with a secure connection.").format(domain), _("Publish it once more, so search engines learn the new address. The old address keeps working.")],
				(_("Open Studio"), f"https://{domain}/studio/publish"),
			)
		except mail.MailError:
			pass


def undo(domain: str):
	for name in frappe.get_all(DOCTYPE, filters={"domain": domain, "status": ["!=", "Withdrawn"]}, pluck="name"):
		frappe.db.set_value(DOCTYPE, name, "status", "Withdrawn")
	set_main(None, only_if=domain)


def set_main(domain: str | None, only_if: str | None = None):
	name = frappe.db.get_value("Studio Website", {}, "name")
	if not name:
		return
	doc = frappe.get_doc("Studio Website", name)
	if only_if and doc.primary_domain != only_if:
		return
	if doc.primary_domain != domain:
		doc.primary_domain = domain
		try:
			doc.save(ignore_permissions=True)
		except LicenceReadOnly:  # the domain works all the same, so the website should know it
			frappe.clear_last_message()
			frappe.db.set_value("Studio Website", name, "primary_domain", domain)
