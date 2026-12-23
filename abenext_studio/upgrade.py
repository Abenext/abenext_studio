"""Updating a site after new Studio code was pulled, and checking that a site is ready for visitors.

    bench --site <site> execute abenext_studio.upgrade.run
    bench --site <site> execute abenext_studio.upgrade.readiness

`run` does for Studio what `bench migrate` does for every app on a site, and touches nothing else: Studio's
DocTypes, Studio's own patches, roles, the route index, the standard collections the site already has, Studio's
scheduled jobs and its Desk workspace. It's safe to run again. Published websites aren't rebuilt or changed.
"""

import json
import os

import frappe
from frappe import _

import abenext_studio

APP = "abenext_studio"


def _doctype_files() -> list[tuple[str, str, dict]]:
	"""(module folder, doctype folder, definition), child tables first so their parents can refer to them."""
	out = []
	for module in frappe.get_module_list(APP):
		folder = frappe.scrub(module)
		base = frappe.get_app_path(APP, folder, "doctype")
		if not os.path.isdir(base):
			continue
		for name in sorted(os.listdir(base)):
			path = os.path.join(base, name, f"{name}.json")
			if os.path.isfile(path):
				with open(path, encoding="utf-8") as f:
					out.append((folder, name, json.load(f)))
	return sorted(out, key=lambda row: (not row[2].get("istable"), row[0], row[1]))


def _pending_patches() -> list[str]:
	from frappe.modules.patch_handler import get_patches_from_app

	done = set(frappe.get_all("Patch Log", filters={"skipped": 0}, pluck="patch"))
	return [p for p in get_patches_from_app(APP) if p not in done]


def _run_patches(section: str):
	from frappe.modules.patch_handler import PatchError, PatchType, get_patches_from_app, run_single

	pending = set(_pending_patches())
	for patch in get_patches_from_app(APP, PatchType(section)):
		if patch in pending and not run_single(patchmodule=patch):
			raise PatchError(patch)


def _scheduled_jobs() -> list[tuple[str, str, str]]:
	"""(frequency, method, cron) of Studio's own scheduler events."""
	out = []
	for frequency, events in (frappe.get_hooks("scheduler_events", app_name=APP) or {}).items():
		if isinstance(events, dict):
			out += [("Cron", method, cron) for cron, methods in events.items() for method in methods]
		else:
			out += [(frequency.replace("_", " ").title(), method, "") for method in events]
	return out


def _sync_jobs():
	from frappe.core.doctype.scheduled_job_type.scheduled_job_type import insert_single_event

	jobs = _scheduled_jobs()
	for frequency, method, cron in jobs:
		insert_single_event(frequency, method, cron)
	# jobs an older Studio version had
	for row in frappe.get_all(
		"Scheduled Job Type", filters={"method": ["like", f"{APP}.%"]}, fields=["name", "method"]
	):
		if row.method not in {j[1] for j in jobs}:
			frappe.delete_doc("Scheduled Job Type", row.name, ignore_permissions=True, force=True)


def run() -> dict:
	"""Bring this site up to the installed Studio code."""
	frappe.only_for("System Manager")
	if APP not in frappe.get_installed_apps():
		frappe.throw(_("Abenext Studio isn't installed on {0}.").format(frappe.local.site))
	from abenext_studio.engine import content
	from abenext_studio.install import ensure_roles, ensure_route_index

	developer_mode, in_patch = frappe.conf.developer_mode, frappe.flags.in_patch
	patches = _pending_patches()
	frappe.flags.in_patch = True
	try:
		_run_patches("pre_model_sync")
		files = _doctype_files()
		for module, name, _definition in files:
			frappe.reload_doc(module, "doctype", name)
		_run_patches("post_model_sync")
		frappe.conf.developer_mode = developer_mode  # Frappe's patch runner switches it off
		ensure_roles()
		ensure_route_index()
		have = frappe.get_all("Studio Content Type", filters={"is_standard": 1}, pluck="name")
		collections = content.install_standard(keys=have) if have else []
		_sync_jobs()
		# On a developer-mode site, reloading a workspace deletes its file from the app folder.
		workspace = not developer_mode
		if workspace:
			frappe.reload_doc("studio_core", "workspace", "abenext_studio")
		frappe.db.commit()
	finally:
		frappe.flags.in_patch = in_patch
		frappe.conf.developer_mode = developer_mode
	frappe.clear_cache()
	return {
		"site": frappe.local.site,
		"version": abenext_studio.__version__,
		"doctypes": len(files),
		"patches": patches,
		"collections_extended": collections,
		"workspace": "updated" if workspace else "skipped (developer mode)",
	}


def outdated() -> list[str]:
	"""What `run` still has to do on this site."""
	out = [
		d["name"]
		for _module, _name, d in _doctype_files()
		if not frappe.db.exists("DocType", d["name"])
		or {f["fieldname"] for f in d["fields"]} - {f.fieldname for f in frappe.get_meta(d["name"]).fields}
	]
	out += _pending_patches()
	jobs = set(frappe.get_all("Scheduled Job Type", filters={"method": ["like", f"{APP}.%"]}, pluck="method"))
	return out + [method for _f, method, _c in _scheduled_jobs() if method not in jobs]


# ---------------------------------------------------------------- readiness


def checks() -> list[dict]:
	"""What a client website needs before visitors are sent to it. Reads only."""
	from frappe.utils.scheduler import is_scheduler_disabled

	from abenext_studio.engine import domains, publish, robots
	from abenext_studio.licensing import licence

	out = []

	def add(ok, title, detail="", required=True):
		out.append({"status": "ok" if ok else ("fail" if required else "warn"), "title": title, "detail": "" if ok else detail})

	behind = outdated()
	add(not behind, "Site matches the installed Studio code", f"Run abenext_studio.upgrade.run. Behind: {', '.join(behind[:5])}")
	if behind:
		return out
	state = licence.state()
	add(
		state.state != "read_only",
		"Studio licence is active",
		f"{licence.reason_text(state.reason)} Published pages stay online, but nothing can be changed. See Licence in Studio.",
	)
	add(not frappe.conf.developer_mode, "Developer mode is off", "Set developer_mode to 0 on a live site.")
	add(not frappe.conf.allow_tests, "Tests are not allowed on this site", "Studio's tests delete the website: remove allow_tests.")
	add(not is_scheduler_disabled(verbose=False), "Scheduler is on", "Run: bench --site <site> enable-scheduler")
	add(not frappe.conf.maintenance_mode, "Maintenance mode is off", "Visitors see a maintenance page.")
	add(
		frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}),
		"Outgoing email is set up",
		"Enquiries are saved, but nobody is told about them by email.",
		required=False,
	)
	name = frappe.db.get_value("Studio Website", {}, "name")
	add(name, "A website exists", "Create it in Studio.")
	if not name:
		return out
	w = frappe.get_doc("Studio Website", name)
	domain = (w.primary_domain or "").strip().lower()
	add(domain, "Primary domain is set", "Without it pages have no canonical address and no structured data.")
	if domain:
		add(
			domain in domains.site_domains(),
			"Primary domain belongs to this site",
			f"Add {domain} to the site, then use Check domain in Studio.",
		)
	add(w.contact_email, "Contact email is set", "Enquiry notifications go there.", required=False)
	add(w.live_publication, "The website is published", "Publish it in Studio.")
	add(
		w.public_routing == "Studio pages and home page",
		"Studio serves the home page",
		f"“Serve the published website” is set to “{w.public_routing or 'Studio pages'}”.",
	)
	add(not robots.is_blocked(w.robots_txt or "", "/"), "Search engines may visit the home page", "robots.txt blocks it.", required=False)
	if w.live_publication:
		problems = publish.verify_integrity(frappe.get_doc("Studio Publication", w.live_publication))
		add(not problems, "Published files are complete", "; ".join(problems[:3]))
	report = publish.validate_snapshot(publish.capture(name))
	add(report["ok"], "The current drafts can be published", "; ".join(e["message"] for e in report["errors"][:3]), required=False)
	return out


def readiness() -> None:
	"""Print the checks for whoever sets the site up."""
	frappe.only_for("System Manager")
	marks = {"ok": "OK   ", "warn": "NOTE ", "fail": "FIX  "}
	rows = checks()
	print(f"Abenext Studio {abenext_studio.__version__} on {frappe.local.site}")
	for r in rows:
		print(marks[r["status"]] + r["title"] + (f": {r['detail']}" if r["detail"] else ""))
	todo = sum(r["status"] == "fail" for r in rows)
	print("Ready for visitors." if not todo else f"{todo} to fix before visitors arrive.")
