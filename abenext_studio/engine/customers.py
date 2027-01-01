"""All customer websites in one place, for the server's owner (R101).

Only on the desk, the site where customers sign up (engine/signup.py), and only for a System Manager there. A separate
process reads each site of this bench (abenext_studio/site_report.py): numbers and dates, never what a customer wrote.
The result is a file in the desk's private folder, so opening the screen doesn't wait for every site. Nothing here
changes a customer's site; where something has to be done, the screen shows the command or a link.
"""

import json
import os
import secrets
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import frappe
from frappe import _
from frappe.utils import format_date, getdate
from frappe.utils.background_jobs import is_job_enqueued

from abenext_studio.engine import signup

JOB = "studio-customers"
AT_ONCE = 20  # sites in one process
TIMEOUT = 300  # seconds for one process
STALE_HOURS = 6  # opening the screen looks again after this long
LICENCE_DAYS = 14
IDLE_DAYS = 30
UNPUBLISHED_DAYS = 14
FEW_SPARES = 2
TONES = ("error", "warning", "info")


def is_available(user: str | None = None) -> bool:
	return signup.is_desk() and "System Manager" in frappe.get_roles(user or frappe.session.user)


def require():
	signup.require_desk()
	if not is_available():
		raise frappe.PermissionError(_("Only a System Manager can see the customers' websites."))


# ---------------------------------------------------------------- looking at the sites


def _file() -> str:
	return frappe.get_site_path("private", "studio-customers.json")


def sites() -> list[str]:
	"""Every site of this bench a customer may be using: not the desk itself and not the spares."""
	base = signup._sites()
	out = []
	for name in sorted(os.listdir(base)):
		if name != frappe.local.site and not name.startswith("spare-") and os.path.isfile(os.path.join(base, name, "site_config.json")):
			out.append(name)
	return out


def _look(names: list[str]) -> dict:
	"""{site: line of site_report.py}. A site that gives no answer is named too."""
	try:
		text = subprocess.run([sys.executable, "-m", "abenext_studio.site_report", *names], capture_output=True, text=True, timeout=TIMEOUT, cwd=signup._sites()).stdout
	except subprocess.TimeoutExpired as e:
		text = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
	found = {}
	for line in text.splitlines():
		try:
			row = json.loads(line)
			found[row["site"]] = row
		except (ValueError, TypeError, KeyError):
			continue
	return {name: found.get(name) or {"site": name, "error": "No answer"} for name in names}


def refresh():
	"""Background job: look at every site and keep what was found."""
	if not signup.is_desk():
		return
	# spares and the desk are no customers, but they have to be updated too
	names, rows = [*sites(), *signup.spares(), frappe.local.site], {}
	for i in range(0, len(names), AT_ONCE):
		rows.update(_look(names[i : i + AT_ONCE]))
	path = _file()
	temp = f"{path}.{secrets.token_hex(4)}"
	with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
		json.dump({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sites": rows}, f)
	os.replace(temp, path)


def start():
	frappe.enqueue("abenext_studio.engine.customers.refresh", queue="long", timeout=3600, job_id=JOB, deduplicate=True)


def daily():
	if signup.is_desk():
		start()


def _found() -> dict:
	try:
		with open(_file(), encoding="utf-8") as f:
			return json.load(f)
	except (OSError, ValueError):
		return {"at": None, "sites": {}}


def is_stale(at: str | None) -> bool:
	return not at or datetime.now(timezone.utc) - datetime.fromisoformat(at) > timedelta(hours=STALE_HOURS)


# ---------------------------------------------------------------- what the owner should know


def _days_since(moment: str | None) -> int | None:
	return (datetime.now(timezone.utc) - datetime.fromisoformat(moment)).days if moment else None


def _note(kind: str, tone: str, text: str, command: str | None = None) -> dict:
	return {"kind": kind, "tone": tone, "text": text, "command": command}


def _licence_notes(licence: dict) -> list[dict]:
	if not licence.get("activated"):
		return [_note("licence", "warning", _("Studio isn't activated, so nothing can be edited."))]
	if licence["state"] == "read_only":
		return [_note("licence", "error", licence.get("message") or _("The licence isn't active."))]
	if licence["state"] == "grace":
		return [_note("licence", "error", _("The licence has ended. Editing stops after {0}.").format(format_date(licence["grace_until"], "d MMMM yyyy")))]
	if licence.get("paid_through"):
		left = (getdate(licence["paid_through"]) - getdate()).days  # today in the site's time zone, as the licence counts it
		if left <= LICENCE_DAYS:
			return [_note("licence", "warning", _("The licence ends on {0}.").format(format_date(licence["paid_through"], "d MMMM yyyy")))]
	return []


def notes(site: str, r: dict) -> list[dict]:
	"""What needs attention on one site, most urgent first."""
	out = _licence_notes(r["licence"])
	domain = r.get("domain")
	if domain and domain["status"] == "Ready":
		out.append(_note("domain", "warning", _("{0} points to this server and waits for you to connect it.").format(domain["domain"]), f"bench --site {site} execute abenext_studio.domain.connect --kwargs \"{{'domain': '{domain['domain']}'}}\""))
	elif domain:
		out.append(_note("domain", "info", _("The customer is setting up {0}. Its DNS doesn't point here yet.").format(domain["domain"])))
	if r.get("needs_update"):
		out.append(_note("update", "info", _("Not updated to the installed Studio version yet.")))
	age, idle = _days_since(r.get("made")), _days_since(r.get("active"))
	if r.get("active") is None and (age is None or age >= 1):
		out.append(_note("idle", "warning", _("Nobody has logged in yet.")))
	elif idle is not None and idle >= IDLE_DAYS:
		out.append(_note("idle", "warning", _("Nobody has worked in Studio for {0} days.").format(idle)))
	if not r.get("published") and (age or 0) >= UNPUBLISHED_DAYS:
		out.append(_note("unpublished", "info", _("The website hasn't been published.")))
	return sorted(out, key=lambda n: TONES.index(n["tone"]))


def _update(rows: dict) -> dict | None:
	"""One command for every site that is behind, because after an update of the app that is all of them."""
	behind = [site for site, row in rows.items() if (row.get("report") or {}).get("needs_update")]
	if not behind:
		return None
	if len(behind) == 1:
		return {"count": 1, "command": f"bench --site {behind[0]} execute abenext_studio.upgrade.run"}
	return {"count": len(behind), "command": f"for s in {' '.join(behind)}; do bench --site $s execute abenext_studio.upgrade.run; done"}


def _person(doc) -> dict:
	return {"business": doc.business, "person": doc.person, "email": doc.email}


def _requests() -> list:
	return frappe.get_all(signup.DOCTYPE, fields=["name", "business", "person", "email", "status", "address", "site", "confirmed_on", "made_on", "last_error"], order_by="creation desc", limit_page_length=0)


def _deletion(websites: list):
	"""For account websites: what the owner's Delete buttons need, and whether deletion is under way."""
	from abenext_studio.engine import accounts

	if not frappe.db.table_exists(accounts.WEBSITE):
		return
	rows = {
		r.site: r
		for r in frappe.get_all(accounts.WEBSITE, filters={"status": ["in", ["Creating", "Ready", "Removed"]]}, fields=["name", "site", "account", "status", "delete_on"])
	}
	names = {a.name: a for a in frappe.get_all(accounts.ACCOUNT, fields=["name", "account_name", "user"])}
	counts = {}
	for r in rows.values():
		counts[r.account] = counts.get(r.account, 0) + 1
	for w in websites:
		r = rows.get(w.get("site"))
		if not r:
			continue
		a = names.get(r.account) or frappe._dict()
		w["deletion"] = {
			"website": r.name,
			"account": r.account,
			"account_name": a.account_name,
			"account_user": a.user,
			"account_websites": counts.get(r.account, 0),
			"removed": r.status == "Removed",
			"delete_on": str(r.delete_on) if r.delete_on else None,
		}


def overview() -> dict:
	found = _found()
	requests = _requests()
	by_site = {d.site: d for d in requests if d.site}
	websites = []
	for site, row in found["sites"].items():
		if site == frappe.local.site or site.startswith("spare-"):
			continue
		doc = by_site.get(site)
		report = row.get("report")
		if not report and not row.get("error"):
			continue  # a site without Studio isn't ours to show
		if doc and doc.status != "Ready":
			continue  # still among the requests
		if row.get("error") and not doc:
			# maybe not a Studio site at all; still, the owner should hear about it
			websites.append({"site": site, "url": None, "name": site, "customer": None, "notes": [_note("broken", "info", _("This site couldn't be read: {0}").format(row["error"]))]})
			continue
		entry = {"site": site, "customer": _person(doc) if doc else None, "signed_up": doc.made_on if doc else None}
		if row.get("error"):
			entry.update({"name": doc.business, "url": signup.url(site), "notes": [_note("broken", "error", _("This site couldn't be read: {0}").format(row["error"]))]})
		else:
			entry.update({k: report.get(k) for k in ("published", "active", "people", "enquiries", "bytes", "address")})
			entry.update({"name": report["website"] or (doc.business if doc else site), "url": signup.url(report["address"]), "licence": report["licence"], "notes": notes(site, report)})
		websites.append(entry)
	for d in requests:
		if d.status == "Ready" and found["at"] and d.site not in found["sites"]:
			gone = not os.path.isdir(os.path.join(signup._sites(), d.site))
			text = _("This website isn't on this server any more.") if gone else _("This website is new. Look again to see its details.")
			websites.append({"site": d.site, "name": d.business, "url": None if gone else signup.url(d.site), "customer": _person(d), "signed_up": d.made_on, "notes": [_note("gone" if gone else "new", "error" if gone else "info", text)]})
	_deletion(websites)
	rank = lambda w: min([TONES.index(n["tone"]) for n in w["notes"]] or [len(TONES)])  # noqa: E731
	websites.sort(key=lambda w: (rank(w), w["name"].lower()))
	spares = len(signup.spares())
	return {
		"looked_on": found["at"],
		"looking": bool(is_job_enqueued(JOB)),
		"stale": is_stale(found["at"]),
		"websites": websites,
		"requests": [
			{"name": d.name, "status": d.status, "address": signup.site_name(d.address), "confirmed_on": d.confirmed_on, "last_error": d.last_error, **_person(d)}
			for d in requests
			if d.status in ("Waiting for approval", "Approved", "Creating")
		],
		"update": _update(found["sites"]),
		"spares": spares,
		"few_spares": spares <= FEW_SPARES,
		"prepare": f"bench --site {frappe.local.site} execute abenext_studio.signup.prepare --kwargs \"{{'count': 5}}\"",
		"closed": signup.problems(),
		"helper": _helper(),
		**_unpaid(),
	}


def _unpaid() -> dict:
	"""Accounts that stopped paying (R107), when accounts are switched on."""
	from abenext_studio.engine import accounts, lapse

	if not accounts.enabled():
		return {"unpaid": [], "keep_days": None}
	return {"unpaid": lapse.overview(), "keep_days": lapse.keep_days()}


def _helper() -> dict | None:
	"""The server helper (R105), when the server's owner set it up (`studio_helper` in this site's config)."""
	if not frappe.conf.get("studio_helper"):
		return None
	from abenext_studio.engine import helper

	return {"log": helper.recent(8), "update_requested_on": signup.settings().get("update_requested_on")}
