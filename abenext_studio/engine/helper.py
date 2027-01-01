"""The server helper's side in Studio (R105): what it should do next, the steps it asks a bench user to take, and its log.

The helper itself is `abenext_studio/host_helper.py`, run by the server every minute as root (systemd timer,
docs/deployment/server-helper.md). Websites never run it and can't reach it: they only leave requests in their
own database (a domain to connect) or on the desk (an update). The helper:

* keeps enough spare sites ready, so new websites take seconds (it reads the database's root password from a file
  only root can read, and passes it on through a pipe);
* connects customers' own domains once their DNS points here, with nginx and a certificate, then reloads nginx
  only after its test (the same steps as abenext_studio.domain.connect, split so that root runs only fixed
  commands it checks itself, never anything a website wrote);
* updates Studio on every site when the server's owner presses "Update all websites".

Every step is written to Studio Helper Log, which the owner's Customers screen shows.
"""

import os
import re

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, now_datetime

from abenext_studio.engine import domains, own_domain, signup

LOG = "Studio Helper Log"
SITE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,252}$")  # site folder names; it must also be a site of this bench
KEEP_SPARES = 5
MOST_PER_RUN = 3  # domains connected in one run, so a run stays short


def _require():
	frappe.only_for("System Manager")
	signup.require_desk()


def log(action: str, target: str | None, ok: bool, message: str | None = None):
	frappe.get_doc({"doctype": LOG, "action": action, "target": (target or "")[:140], "ok": 1 if ok else 0, "message": (message or "")[:2000]}).insert(ignore_permissions=True)
	frappe.db.commit()  # nosemgrep: the log is kept whatever happens next


def recent(limit: int = 20) -> list[dict]:
	return frappe.get_all(LOG, fields=["action", "target", "ok", "message", "creation"], order_by="creation desc", limit=limit)


# ---------------------------------------------------------------- what to do next


def plan() -> dict:
	"""For the helper: spare sites to make, domains ready to connect, and whether an update was asked for."""
	_require()
	s = signup.settings()
	want = cint(s.get("keep_spares")) or KEEP_SPARES
	ready = []
	from abenext_studio import domain as commands

	for request in commands.requests():
		if len(ready) >= MOST_PER_RUN:
			break
		found = commands._in(request["site"], own_domain.names, request["domain"])
		if found and found[0]["state"] == "ok":
			ready.append({"domain": request["domain"], "site": request["site"], "names": [n["name"] for n in found if n["state"] == "ok"]})
	from abenext_studio.engine import lapse

	return {
		"spares_needed": max(0, want - len(signup.spares())),
		"domains": ready,
		"update": bool(s.get("update_requested_on")),
		"delete": lapse.due(),
	}


# ---------------------------------------------------------------- domains, in steps


def _site_of(domain: str, site: str) -> tuple[str, list[str]]:
	"""Check again, as the bench user: the request exists for this site and its DNS points here."""
	from abenext_studio import domain as commands

	domain = domains.normalise(domain)
	if not SITE.match(site or "") or site not in commands._all_sites():
		raise commands.Stop(f"{site} isn't a site of this bench.")
	if not any(r["domain"] == domain and r["site"] == site for r in commands.requests()):
		raise commands.Stop(f"{site} isn't waiting for {domain}.")
	both = {domain, domains.variant(domain)}
	for other in commands._all_sites():
		if other != site and commands._names_of(other) & both:
			raise commands.Stop(f"{domain} already belongs to {other}.")
	found = commands._in(site, own_domain.names, domain)
	if found[0]["state"] != "ok":
		raise commands.Stop(f"{domain}: {found[0]['text']}")
	return domain, [n["name"] for n in found if n["state"] == "ok"]


def domain_prepare(domain: str, site: str) -> dict:
	"""Step 1: add the names to the site, without a certificate yet. Returns what root needs for certbot."""
	_require()
	from abenext_studio import domain as commands

	try:
		domain, wanted = _site_of(domain, site)
	except (commands.Stop, domains.DomainError) as e:
		log("connect domain", domain, False, str(e))
		return {"ok": False, "problem": str(e)}
	before = signup._config(site)
	rest = commands._without(before.get("domains"), {domain, domains.variant(domain)})
	signup._write_config(site, {**before, "domains": [*rest, *wanted]})
	_keep_before(site, before)
	return {"ok": True, "domain": domain, "site": site, "names": wanted, "webroot": os.path.join(signup._sites(), site, "public")}


def domain_finish(domain: str, site: str) -> dict:
	"""Step 2, after root made the certificate: use it, make it the website's address, tell the website."""
	_require()
	from abenext_studio import domain as commands

	domain = domains.normalise(domain)
	before = _kept(site)
	wanted = [d for d in (signup._config(site).get("domains") or []) if isinstance(d, str) and d in {domain, domains.variant(domain)}]
	if not before or not wanted:
		return {"ok": False, "problem": "Nothing was prepared for this domain."}
	cert = {"ssl_certificate": f"{commands.CERTS}/{domain}/fullchain.pem", "ssl_certificate_key": f"{commands.CERTS}/{domain}/privkey.pem"}
	rest = commands._without(before.get("domains"), {domain, domains.variant(domain)})
	signup._write_config(site, {**before, "domains": [*rest, *({"domain": n, **cert} for n in wanted)], "host_name": f"https://{domain}"})
	commands._in(site, own_domain.finish, domain)
	_forget_before(site)
	log("connect domain", domain, True, f"{site}: {', '.join(wanted)}")
	return {"ok": True}


def domain_undo(domain: str, site: str, problem: str | None = None) -> dict:
	"""A step failed: the site's settings go back to what they were."""
	_require()
	before = _kept(site)
	if before:
		signup._write_config(site, before)
		_forget_before(site)
	log("connect domain", domain, False, problem or "A step failed; the site's settings were put back.")
	return {"ok": True}


def _kept_path(site: str) -> str:
	return frappe.get_site_path("private", f"studio-helper-{site}.json")


def _keep_before(site: str, config: dict):
	import json

	with open(_kept_path(site), "w", encoding="utf-8") as f:
		json.dump(config, f)


def _kept(site: str) -> dict | None:
	import json

	try:
		with open(_kept_path(site), encoding="utf-8") as f:
			return json.load(f)
	except (OSError, ValueError):
		return None


def _forget_before(site: str):
	try:
		os.remove(_kept_path(site))
	except OSError:
		pass


# ---------------------------------------------------------------- spare sites


def drop_site(site: str) -> dict:
	"""Delete a website whose time is up (R107). The database root password comes through a pipe."""
	_require()
	from abenext_studio.engine import lapse

	try:
		done = lapse.drop(site)
	except Exception as e:
		frappe.db.rollback()
		log("delete website", site, False, str(e)[:400])
		frappe.db.commit()  # nosemgrep: keep the log line
		return {"ok": False, "problem": str(e)[:400]}
	if not done.get("ok"):
		log("delete website", site, False, done.get("problem"))
	return done


def spares_made(made: int, problem: str | None = None) -> dict:
	"""The helper reports what `abenext_studio.signup.prepare` did."""
	_require()
	log("make spare sites", None, not problem, problem or f"{made} made; {len(signup.spares())} ready")
	if problem and signup.settings().notify:
		signup._quietly(signup.settings().notify, _("Spare sites couldn't be made"), [problem])
	return {"ok": True}


# ---------------------------------------------------------------- updates


def request_update() -> dict:
	"""The owner's button: the helper updates Studio on every site at its next run."""
	_require()
	frappe.db.set_single_value(signup.SETTINGS, "update_requested_on", now_datetime())
	log("update all websites", None, True, "Asked for; the server helper starts within a minute.")
	return {"requested": True}


def update_done(ok: int, problem: str | None = None) -> dict:
	_require()
	frappe.db.set_single_value(signup.SETTINGS, "update_requested_on", None)
	log("update all websites", None, bool(cint(ok)), problem or "Every site is up to date.")
	return {"ok": True}


def purge():
	"""Daily: keep the log to 90 days."""
	if frappe.db.table_exists(LOG):
		frappe.db.delete(LOG, {"creation": ["<", add_to_date(now_datetime(), days=-90)]})
