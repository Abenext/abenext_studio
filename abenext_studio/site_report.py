"""What the server's owner may know about a customer's site. Only reads; run by engine/customers.py in a process of its
own, so a web process never opens another site's database:

    python -m abenext_studio.site_report <site> [<site> …]        (in the bench's sites folder)

One JSON line for each site. Numbers and dates only: no texts, enquiries or names of people.
"""

import json
import os
import sys
import zoneinfo
from datetime import datetime, timezone

import frappe


def _moment(value) -> str | None:
	"""Each site has a time zone of its own, so moments leave it as UTC."""
	if not value:
		return None
	when = frappe.utils.get_datetime(value)
	return when.replace(tzinfo=zoneinfo.ZoneInfo(frappe.utils.get_system_timezone())).astimezone(timezone.utc).isoformat(timespec="seconds")


def _size(site: str) -> int:
	total = 0
	for folder, _folders, files in os.walk(site):
		for f in files:
			try:
				total += os.lstat(os.path.join(folder, f)).st_size
			except OSError:
				continue
	return total


def report() -> dict | None:
	"""For the connected site; nothing if it doesn't have Studio."""
	if "abenext_studio" not in frappe.get_installed_apps():
		return None
	from abenext_studio import upgrade
	from abenext_studio.licensing import licence

	has = frappe.db.table_exists
	website = frappe.db.get_value("Studio Website", {}, ["website_name", "primary_domain", "live_publication", "creation"], as_dict=True) if has("Studio Website") else None
	website = website or frappe._dict()
	published = frappe.db.get_value("Studio Publication", website.live_publication, "creation") if website.live_publication else None
	people = {"enabled": 1, "name": ["not in", ("Administrator", "Guest")], "user_type": "System User"}
	domain = frappe.db.get_value("Studio Domain Request", {"status": ["in", ("Waiting for DNS", "Ready")]}, ["domain", "status"], as_dict=True) if has("Studio Domain Request") else None
	return {
		"website": website.website_name,
		"address": (website.primary_domain or frappe.local.site).strip().lower(),
		"made": _moment(website.creation),
		"published": _moment(published),
		"active": _moment((frappe.get_all("User", filters=people, fields=["max(last_active) as last"])[0] or {}).get("last")),
		"people": frappe.db.count("User", people),
		"enquiries": frappe.db.count("Studio Enquiry", {"creation": [">=", frappe.utils.add_days(frappe.utils.now_datetime(), -30)]}) if has("Studio Enquiry") else 0,
		"licence": {k: v for k, v in licence.describe(details=True).items() if k in ("state", "message", "activated", "paid_through", "grace_until", "plan", "licence_id")},
		"domain": dict(domain) if domain else None,
		"needs_update": bool(upgrade.outdated()),
		"bytes": _size(frappe.local.site),
	}


def main(sites: list[str]):
	for site in sites:
		try:
			frappe.init(site=site, sites_path=".")
			frappe.connect()
			frappe.set_user("Administrator")
			out = {"site": site, "report": report()}
			frappe.db.rollback()
		except Exception as e:  # one broken site must not hide the others
			out = {"site": site, "error": f"{type(e).__name__}: {e}"[:300]}
		finally:
			frappe.destroy()
		print(json.dumps(out), flush=True)


if __name__ == "__main__":
	main(sys.argv[1:])
