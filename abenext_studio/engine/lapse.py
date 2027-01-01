"""When an account stops paying (R107): grace, then paused, then deleted.

* Grace: abenext.com's grace period (Abenext Product "grace_days", 30 for Studio). Everything works; the account's
  owner gets an email when it starts and seven days before it ends.
* Paused: the day after grace, if abenext.com says the licence is read-only *because it expired* (not paused,
  suspended or withdrawn by Abenext: those are deliberate and never start this clock). Every website of the account
  shows a paused page (`studio_paused` in its site_config.json); the data is kept for `keep_days` (30).
* Deleted: after those days the server helper drops each website's database and folder, and its certificates.
  The account is closed and its login switched off.

Nothing moves without a fresh, error-free answer from abenext.com (at most two days old), so an outage of
abenext.com can't pause or delete anything. Paying at any time before deletion brings everything back. "Hold" on
the account stops the clock. Websites removed from the console are deleted `keep_days` after removal.
"""

import json
import os
import re
import shutil

import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, cint, formatdate, getdate, now_datetime, today

from abenext_studio.engine import accounts, mail, signup

FRESH_DAYS = 2
MOST_PER_RUN = 5
DB_NAME = re.compile(r"^[A-Za-z0-9_]{1,64}$")
LIVE = ("Creating", "Ready", "Removed")


def enabled() -> bool:
	return bool(frappe.conf.get("studio_signup_desk")) and bool(cint(signup.settings().get("delete_unpaid", 1)))


def keep_days() -> int:
	return cint(signup.settings().get("keep_days")) or 30


def removal_date():
	return add_days(today(), keep_days())


# ---------------------------------------------------------------- the daily step


def daily():
	"""Scheduler, after accounts.daily has asked abenext.com for every licence. Never raises."""
	if not accounts.enabled() or not enabled():
		return
	for name in frappe.get_all(accounts.ACCOUNT, filters={"licence_id": ["is", "set"], "status": ["!=", "Closed"]}, pluck="name"):
		try:
			step(frappe.get_doc(accounts.ACCOUNT, name))
			frappe.db.commit()  # nosemgrep: one account at a time; a later failure doesn't undo an earlier pause
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=f"Studio account {name}: payment check failed")


def _fresh(account) -> bool:
	"""abenext.com answered, without an error, in the last two days."""
	return bool(account.last_synced and not account.last_error and account.last_synced >= add_to_date(now_datetime(), days=-FRESH_DAYS))


def step(account):
	if account.status == "Closed":
		return
	if cint(account.hold):
		if account.delete_on:
			account.db_set("delete_on", None)  # the clock stops; it starts again when Hold is unticked
		return
	state = account.licence_state
	if state in ("active", "grace"):
		if account.paused_on:
			resume(account)
		elif state == "active" and account.lapse_sent:
			account.db_set("lapse_sent", None)  # paid during grace: the next lapse warns again
		if state == "grace" and account.grace_until:
			_notice(account, "grace")
			if getdate(today()) >= add_days(account.grace_until, -7):
				_notice(account, "grace_7")
		return
	if state != "read_only" or account.lapse_reason != "expired" or not _fresh(account):
		return
	if not account.paused_on:
		pause(account)
		return
	if not account.delete_on:
		account.db_set("delete_on", add_days(today(), keep_days()))  # after a Hold was lifted
	left = (getdate(account.delete_on) - getdate(today())).days
	if left <= 7:
		_notice(account, "delete_7")
	if left <= 1:
		_notice(account, "delete_1")


def pause(account):
	for row in _rows(account, ("Creating", "Ready")):
		_set_paused(row.site, today())
	account.db_set({"paused_on": today(), "delete_on": add_days(today(), keep_days())})
	_notice(account, "paused")
	signup._tell_owner(_("Studio account paused for non-payment: {0}").format(account.account_name), _who(account))


def resume(account):
	for row in _rows(account, ("Creating", "Ready")):
		_set_paused(row.site, None)
	account.db_set({"paused_on": None, "delete_on": None})
	_notice(account, "restored")
	account.db_set("lapse_sent", None)


def _rows(account, statuses):
	return frappe.get_all(accounts.WEBSITE, filters={"account": account.name, "status": ["in", list(statuses)]}, fields=["name", "site", "status"])


def _set_paused(site: str, day):
	if not site or not os.path.isfile(os.path.join(signup._sites(), site, "site_config.json")):
		return
	config = signup._config(site)
	if day:
		config["studio_paused"] = str(day)
	else:
		config.pop("studio_paused", None)
	signup._write_config(site, config)


# ---------------------------------------------------------------- deletion, by the server helper


def due() -> list[dict]:
	"""Websites to delete now, for the server helper. Checked again in drop()."""
	out = []
	for row in frappe.get_all(accounts.WEBSITE, filters={"status": ["in", list(LIVE)]}, fields=["name", "site", "account", "status", "delete_on"], order_by="creation"):
		if len(out) >= MOST_PER_RUN:
			break
		if _deletable(row):
			out.append({"site": row.site})
	return out


def _deletable(row) -> bool:
	if not row.site or row.site == frappe.local.site or row.site.startswith("spare-"):
		return False
	if row.status == "Removed" and cint(frappe.db.get_value(accounts.WEBSITE, row.name, "delete_requested")):
		return bool(row.delete_on) and getdate(row.delete_on) <= getdate(today())  # the owner's own word; not switched off
	if not enabled() or not row.site or row.site == frappe.local.site or row.site.startswith("spare-"):
		return False
	account = frappe.get_doc(accounts.ACCOUNT, row.account)
	if cint(account.hold):
		return False
	if row.status == "Removed":
		return bool(row.delete_on) and getdate(row.delete_on) <= getdate(today())
	return (
		account.licence_state == "read_only"
		and account.lapse_reason == "expired"
		and _fresh(account)
		and bool(account.paused_on and account.delete_on)
		and getdate(account.delete_on) <= getdate(today())
	)


def drop(site: str, root_login: str = "root") -> dict:
	"""Drop the website's database, its database user and its folder. The password comes through a pipe from
	the server helper. Returns the certificate names root removes afterwards."""
	import sys

	import pymysql

	row = frappe.db.get_value(accounts.WEBSITE, {"site": site, "status": ["in", list(LIVE)]}, ["name", "site", "account", "status", "delete_on"], as_dict=True)
	if not row or not _deletable(row):
		return {"ok": False, "problem": f"{site} isn't due to be deleted."}
	folder = os.path.join(signup._sites(), site)
	if os.path.realpath(folder) != os.path.join(os.path.realpath(signup._sites()), site):
		return {"ok": False, "problem": "Refused a strange folder."}
	certs = []
	if os.path.isdir(folder):
		config = signup._config(site)
		db = config.get("db_name") or ""
		if not DB_NAME.match(db):
			return {"ok": False, "problem": f"{site} has no usable database name."}
		for entry in config.get("domains") or []:
			path = entry.get("ssl_certificate") if isinstance(entry, dict) else None
			if path and path.startswith("/etc/letsencrypt/live/"):
				certs.append(path.split("/")[4])
		password = sys.stdin.readline().rstrip("\n")
		conn = pymysql.connect(host=frappe.conf.db_host or "localhost", port=cint(frappe.conf.db_port) or 3306, user=root_login, password=password)
		try:
			with conn.cursor() as cur:
				cur.execute(f"DROP DATABASE IF EXISTS `{db}`")
				for host in ("%", "localhost"):
					cur.execute("DROP USER IF EXISTS %s@%s", (db, host))
			conn.commit()
		finally:
			conn.close()
		shutil.rmtree(folder)
	frappe.db.set_value(accounts.WEBSITE, row.name, {"status": "Deleted", "deleted_on": now_datetime()})
	from abenext_studio.engine import helper

	helper.log("delete website", site, True, "database, database user and folder removed")
	_close_if_done(frappe.get_doc(accounts.ACCOUNT, row.account))
	frappe.db.commit()  # nosemgrep: the site is gone; record it whatever happens next
	return {"ok": True, "certs": sorted(set(certs))}


def _close_if_done(account):
	owner = cint(account.get("delete_requested"))
	if not (account.paused_on or owner) or frappe.db.exists(accounts.WEBSITE, {"account": account.name, "status": ["in", list(LIVE)]}):
		return
	account.db_set({"status": "Closed", "closed_on": today()})
	if account.user and account.user not in ("Administrator", "Guest"):
		frappe.db.set_value("User", account.user, "enabled", 0)
	if owner:
		return  # the server's owner asked for it; the customer gets no "you didn't pay" email
	_notice(account, "deleted")
	signup._tell_owner(_("Studio account closed and its websites deleted: {0}").format(account.account_name), _who(account))


# ---------------------------------------------------------------- deleting on the owner's word (test sites)


def delete_website_now(name: str) -> dict:
	"""The server's owner deletes one website of an account now, for example a test site. Its place on the plan is
	given back to abenext.com when possible; the server helper drops it within about a minute."""
	row = frappe.get_doc(accounts.WEBSITE, name)
	if row.status not in LIVE:
		frappe.throw(_("This website is already deleted."))
	if not row.site or row.site == frappe.local.site or row.site.startswith("spare-"):
		frappe.throw(_("This site can't be deleted from here."))
	account = frappe.get_doc(accounts.ACCOUNT, row.account)
	if row.status != "Removed":
		try:
			accounts._signed(account, "release_site", website_domain=row.site)
		except Exception:
			pass  # a test licence may be gone already; deleting the site doesn't depend on it
	account.db_set("hold", 0)
	row.db_set({"status": "Removed", "removed_on": row.removed_on or now_datetime(), "delete_on": today(), "delete_requested": 1})
	from abenext_studio.engine import helper

	helper.log("delete website", row.site, True, "asked by the server's owner")
	return {"site": row.site, "delete_on": str(getdate(today()))}


def delete_account_now(name: str) -> dict:
	"""Delete a whole account: every website of it, then the account is closed and its login switched off."""
	account = frappe.get_doc(accounts.ACCOUNT, name)
	if account.status == "Closed":
		frappe.throw(_("This account is already closed."))
	account.db_set({"delete_requested": 1, "hold": 0, "status": "Suspended"})
	sites = []
	for row in _rows(account, LIVE):
		sites.append(delete_website_now(row.name)["site"])
	_close_if_done(frappe.get_doc(accounts.ACCOUNT, name))
	return {"account": name, "sites": sites}


# ---------------------------------------------------------------- emails, each once


def _notice(account, kind: str):
	sent = set(json.loads(account.lapse_sent or "[]"))
	if kind in sent or not account.user or not mail.can_send():
		return
	day = lambda d: formatdate(d, "d MMMM yyyy") if d else ""  # noqa: E731
	renew = (_("Renew"), accounts.licence.PORTAL)
	texts = {
		"grace": (
			_("Your Abenext Studio payment is due"),
			[_("Your Studio licence's paid period has ended. Your websites keep working until {0}.").format(day(account.grace_until)), _("Renew in your Abenext account to keep them online.")],
		),
		"grace_7": (
			_("Your Studio websites pause in 7 days"),
			[_("Your Studio licence isn't paid. On {0} your websites will be paused: visitors will see a paused page.").format(day(add_days(account.grace_until, 1))), _("Renew now to avoid it.")],
		),
		"paused": (
			_("Your Studio websites are paused"),
			[_("Your Studio licence wasn't renewed, so your websites are paused. Visitors see a paused page."), _("Your websites and their data are kept until {0}. Renew before then and everything comes back within minutes. After that date they are deleted and can't be recovered.").format(day(account.delete_on))],
		),
		"delete_7": (
			_("Your Studio websites will be deleted on {0}").format(day(account.delete_on)),
			[_("Your Studio licence wasn't renewed. On {0} your websites and all their data will be deleted. This can't be undone.").format(day(account.delete_on)), _("Renew before then to keep them.")],
		),
		"delete_1": (
			_("Tomorrow: your Studio websites will be deleted"),
			[_("On {0} your Studio websites and all their data will be deleted. This can't be undone.").format(day(account.delete_on)), _("Renew today to keep them.")],
		),
		"deleted": (
			_("Your Studio websites were deleted"),
			[_("Your Studio licence wasn't renewed, so your websites and their data were deleted and your Studio account was closed."), _("To start again, buy a Studio plan on abenext.com.")],
		),
		"restored": (
			_("Your Studio websites are back online"),
			[_("Thank you. Your Studio licence is active again and your websites are back online.")],
		),
	}
	subject, lines = texts[kind]
	try:
		mail.send(account.user, subject, lines, button=None if kind in ("deleted", "restored") else renew)
	except mail.MailError:
		return  # tried again at the next daily step
	account.db_set("lapse_sent", json.dumps(sorted(sent | {kind})))


def _who(account):
	return frappe._dict(business=account.account_name, person=account.account_name, email=account.user, address=account.slug, name=account.name)


# ---------------------------------------------------------------- for the server's owner


def overview() -> list[dict]:
	"""Accounts in grace, paused or on hold, for the Customers screen."""
	rows = frappe.get_all(
		accounts.ACCOUNT,
		filters={"status": ["!=", "Closed"]},
		or_filters={"licence_state": ["in", ["grace", "read_only"]], "paused_on": ["is", "set"], "hold": 1},
		fields=["name", "account_name", "user", "licence_state", "lapse_reason", "grace_until", "paused_on", "delete_on", "hold"],
		order_by="delete_on asc, grace_until asc",
	)
	for r in rows:
		r["websites"] = frappe.db.count(accounts.WEBSITE, {"account": r.name, "status": ["in", list(LIVE)]})
	return rows


def hold(name: str, on: bool):
	account = frappe.get_doc(accounts.ACCOUNT, name)
	account.db_set("hold", 1 if on else 0)
	if not on:
		step(account)
