"""Publishing large websites in the background (R93).

A website of up to 60 pages is published while the person waits, which takes a second or two. A larger one would
come near the time a web server allows for one request, so a background worker of the bench does it. The work and
its safety are the same (engine/publish.py); this module queues it, says how far it is, and stops it on request.

In Redis, per website or publication:  waiting   the publication a worker should take
                                       progress  {done, total} of the running one
                                       stop      someone asked to stop it
"""

import json
import time

import frappe
from frappe import _
from frappe.utils import get_fullname

from abenext_studio.engine import leases

PAGES_AT_ONCE = 60  # site config: studio_background_pages
QUEUE = "long"
TIMEOUT = 60 * 60
RENEW_EVERY = 10  # seconds
TOLD_EVERY = 0.5
RUNNING = ("Queued", "Capturing", "Validating", "Rendering")


class PublishStopped(frappe.ValidationError):
	pass


def _key(name: str, what: str) -> bytes:
	return frappe.cache.make_key(f"studio:publish:{name}:{what}")


def _get(name: str, what: str) -> str | None:
	return leases._decode(frappe.cache.get(_key(name, what)))


class Progress:
	"""Counts finished work, keeps the lease alive and notices a request to stop."""

	def __init__(self, publication: str, lease):
		self.publication, self.lease = publication, lease
		self.done, self.told, self.renewed = 0, 0.0, time.monotonic()

	def tick(self, total: int) -> None:
		now = time.monotonic()
		if now - self.told >= TOLD_EVERY:
			self.told = now
			frappe.cache.set(_key(self.publication, "progress"), json.dumps({"done": self.done, "total": total}), ex=600)
			if who := _get(self.publication, "stop"):
				raise PublishStopped(_("Stopped by {0}. The live website hasn't changed.").format(get_fullname(who)))
		if now - self.renewed >= RENEW_EVERY:
			self.renewed = now
			self.lease.renew()
		self.done += 1


def route_count(website: str) -> int:
	"""How many pages the next publication has, from quick counts."""
	from abenext_studio.engine import content

	doctypes = {c["key"]: c["doctype"] for c in content.installed()}
	total = 0
	for page in frappe.get_all("Studio Page", filters={"website": website, "status": "Included"}, fields=["page_type", "content_type"]):
		if page.page_type == "Collection detail":
			doctype = doctypes.get(page.content_type)
			total += frappe.db.count(doctype, {"studio_status": "Approved"}) if doctype else 0
		else:
			total += 1
	return total


def has_worker() -> bool:
	from frappe.utils.background_jobs import get_queue, get_workers

	try:
		return bool(get_workers(get_queue(QUEUE)))
	except Exception:
		return False


def _large(website: str) -> bool:
	return route_count(website) > int(frappe.conf.get("studio_background_pages") or PAGES_AT_ONCE)


def publish(website: str, note: str | None = None) -> str:
	"""Publish now, or hand a large website to a worker. Returns the publication, which may still be waiting."""
	from abenext_studio.engine import publish as engine

	settle(website)
	if _get(website, "waiting"):
		frappe.throw(_("A publication is already waiting to start. Wait for it, or stop it first."), leases.PublishBusyError, title=_("Publishing is busy"))
	if not (_large(website) and has_worker()):  # without a worker it would wait for ever
		return engine.publish(website, note=note)
	pub = engine.new_publication(website, note, "Queued")
	if not frappe.cache.set(_key(website, "waiting"), pub.name, nx=True, ex=24 * 3600):
		frappe.db.rollback()
		frappe.throw(_("A publication is already waiting to start. Wait for it, or stop it first."), leases.PublishBusyError, title=_("Publishing is busy"))
	frappe.db.commit()
	try:
		frappe.enqueue(f"{__name__}.work", queue=QUEUE, timeout=TIMEOUT, website=website, publication=pub.name)
	except Exception:
		_fail(website, pub.name, _("The background worker couldn't be reached. The live website hasn't changed."))
		raise
	return pub.name


def work(website: str, publication: str) -> None:
	"""Runs in a worker, as the person who published."""
	from abenext_studio.engine import publish as engine

	if frappe.db.get_value("Studio Publication", publication, "status") != "Queued":
		return  # stopped meanwhile
	try:
		engine.publish(website, waiting=publication)
	except leases.PublishBusyError:
		_fail(website, publication, _("Another publish or rollback was running. Publish again."))
	except frappe.ValidationError:
		pass  # recorded on the publication, where the Publish screen shows it
	finally:
		frappe.cache.delete(_key(website, "waiting"), _key(publication, "stop"), _key(publication, "progress"))


def _fail(website: str, publication: str, message: str) -> None:
	from abenext_studio.engine import publish as engine

	frappe.cache.delete(_key(website, "waiting"))
	engine._set(publication, status="Failed", finished_at=frappe.utils.now_datetime(), error=message)
	engine._log(website, "Publish", "Failed", publication, None, message)
	frappe.db.commit()


def settle(website: str) -> None:
	"""Close publications nobody works on any more: the server was restarted, or a worker was stopped."""
	rows = frappe.get_all("Studio Publication", filters={"website": website, "status": ["in", RUNNING]}, fields=["name", "status"], order_by="seq desc")
	if not rows:
		return
	busy = bool(frappe.cache.get(leases._key(website)))
	waiting = _get(website, "waiting")
	for i, row in enumerate(rows):
		if row.name == waiting and (row.status == "Queued" or busy):
			continue
		if row.status != "Queued" and busy and i == 0:
			continue
		# it may have finished between the two looks
		if frappe.db.get_value("Studio Publication", row.name, "status", for_update=True) not in RUNNING:
			continue
		_fail(website, row.name, _("Publishing was interrupted. The live website hasn't changed. Publish again."))


def stop(website: str, publication: str) -> None:
	status = frappe.db.get_value("Studio Publication", {"name": publication, "website": website}, "status", for_update=True)
	if status == "Queued":
		_fail(website, publication, _("Stopped by {0}. The live website hasn't changed.").format(get_fullname(frappe.session.user)))
	elif status in RUNNING:
		frappe.cache.set(_key(publication, "stop"), frappe.session.user, ex=600)


def progress(publication: str) -> dict:
	try:
		return json.loads(_get(publication, "progress") or "{}")
	except ValueError:
		return {}
