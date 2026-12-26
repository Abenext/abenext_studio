"""Retention of publications and their public files (architecture §13.8).

Kept: the live publication, pinned publications, the last KEEP_LAST publications and anything started in the
last KEEP_DAYS days. Other Superseded, Ready or Failed publications are purged: their private folder is
deleted and the record is marked Purged (kept for the audit trail).

Public files are deleted only when no remaining publication's asset list references them. Files in the
store with no reference at all (left by a publish that failed before going Ready) are removed once they
are older than ORPHAN_GRACE_HOURS, so a publish that is still running never loses its files.
"""

import os
import shutil
import time

import frappe
from frappe.utils import add_days, now_datetime

from abenext_studio.engine.assets import path_for, store_dir
from abenext_studio.engine.publish import _log, publication_dir

KEEP_LAST = 20
KEEP_DAYS = 90
ORPHAN_GRACE_HOURS = 24
PURGEABLE = ("Superseded", "Ready", "Failed")


def _rmtree(path: str):
	if not os.path.isdir(path):
		return
	for folder, dirs, files in os.walk(path):
		for name in dirs + files:
			try:
				os.chmod(os.path.join(folder, name), 0o755 if name in dirs else 0o644)
			except OSError:
				pass
	shutil.rmtree(path, ignore_errors=True)


def plan(website: str, now=None) -> dict:
	"""Which publications to keep and which to purge (no changes made)."""
	now = now or now_datetime()
	pubs = frappe.get_all(
		"Studio Publication",
		filters={"website": website, "status": ["!=", "Purged"]},
		fields=["name", "seq", "status", "pinned", "started_at"],
		order_by="seq desc",
	)
	live = frappe.db.get_value("Studio Website", website, "live_publication")
	recent = {p.name for p in pubs[:KEEP_LAST]}
	cutoff = add_days(now, -KEEP_DAYS)
	keep, purge = [], []
	for p in pubs:
		if (
			p.name == live
			or p.pinned
			or p.name in recent
			or (p.started_at and p.started_at >= cutoff)
			or p.status not in PURGEABLE
		):
			keep.append(p.name)
		else:
			purge.append(p.name)
	return {"keep": keep, "purge": purge}


def purge(website: str, now=None) -> dict:
	result = plan(website, now)
	for name in result["purge"]:
		pub = frappe.get_doc("Studio Publication", name)
		_rmtree(publication_dir(pub.website, pub.seq))
		frappe.db.delete("Studio Publication Asset", {"publication": name})
		frappe.db.set_value("Studio Publication", name, "status", "Purged", update_modified=False)
		_log(website, "Purge", "Success", name, None, f"Retention: publication #{pub.seq} removed")
	removed = purge_unreferenced_files()
	frappe.db.commit()
	return {**result, "files_removed": removed}


def purge_unreferenced_files() -> int:
	referenced = set(frappe.get_all("Studio Publication Asset", pluck="url", distinct=True))
	folder = store_dir()
	if not os.path.isdir(folder):
		return 0
	removed = 0
	grace = time.time() - ORPHAN_GRACE_HOURS * 3600
	for name in os.listdir(folder):
		url = "/files/studio/a/" + name
		path = path_for(url)
		if not path or url in referenced or name.startswith(".tmp-"):
			continue
		if os.path.getmtime(path) > grace:
			continue
		os.remove(path)
		removed += 1
	return removed


def daily():
	"""Scheduler entry point. Nothing is removed while Studio is view-only."""
	from abenext_studio.engine import form_fields
	from abenext_studio.licensing.licence import is_read_only

	form_fields.purge()

	if is_read_only():
		return
	for website in frappe.get_all("Studio Website", pluck="name"):
		try:
			purge(website)
		except Exception:
			frappe.log_error(title=f"Studio retention failed for {website}")
	from abenext_studio.engine import start

	start.purge()
