"""2.14: large websites are published by a background worker (R93). The live website is never at risk."""

from unittest.mock import patch

import frappe

from abenext_studio.api import publish as api
from abenext_studio.engine import leases
from abenext_studio.engine import publish as engine
from abenext_studio.engine import publish_queue as queue
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase, serve

PUBLISHER, EDITOR = "dm-publisher@example.com", "dm-content@example.com"


class TestPublishQueue(PublishingCase):
	def setUp(self):
		super().setUp()
		self.jobs = []
		for p in (
			patch.object(queue, "has_worker", lambda: True),
			patch.object(queue, "_large", lambda _w: True),
			patch.object(frappe, "enqueue", lambda method, **kw: self.jobs.append((method, kw))),
		):
			p.start()
			self.addCleanup(p.stop)
		self.addCleanup(self.forget)

	def forget(self):
		frappe.set_user("Administrator")
		frappe.cache.delete(queue._key(self.website, "waiting"), leases._key(self.website))
		queue.settle(self.website)

	def run_job(self):
		method, kw = self.jobs.pop(0)
		self.assertEqual((method, kw.pop("queue"), kw.pop("timeout")), ("abenext_studio.engine.publish_queue.work", "long", 3600))
		queue.work(**kw)

	def test_waits_then_goes_live(self):
		frappe.set_user(PUBLISHER)
		before = self.live()
		made = api.publish("Big update")
		self.assertEqual((made["status"], made["note"]), ("Queued", "Big update"))
		self.assertEqual(self.live(), before)
		self.assertEqual(api.get_status()["running"]["name"], made["name"])
		self.assertTrue(api.get_progress(made["name"])["running"])
		self.run_job()
		after = api.get_progress(made["name"])
		self.assertEqual((after["running"], after["status"], after["seq"]), (False, "Live", made["seq"]))
		self.assertGreater(after["route_count"], 1)
		self.assertIsNone(api.get_status()["running"])
		self.assertEqual(serve("/").status_code, 200)
		self.assertIsNone(queue._get(self.website, "waiting"))

	def test_only_one_waits(self):
		first = api.publish()
		with attempt(self, leases.PublishBusyError):
			api.publish()
		self.assertEqual(len(self.jobs), 1)
		self.assertEqual(self.latest().name, first["name"])

	def test_small_websites_and_benches_without_a_worker_publish_at_once(self):
		for name in ("_large", "has_worker"):
			with patch.object(queue, name, lambda *a: False):
				self.assertEqual(api.publish()["status"], "Live", name)
		self.assertEqual(self.jobs, [])

	def test_stopping_before_it_starts(self):
		made = api.publish()
		frappe.set_user(EDITOR)
		with attempt(self, frappe.PermissionError):
			api.stop(made["name"])
		frappe.set_user(PUBLISHER)
		stopped = api.stop(made["name"])
		self.assertEqual((stopped["status"], stopped["running"]), ("Failed", False))
		self.assertIn("Stopped by", stopped["error"])
		self.run_job()
		self.assertEqual(frappe.db.get_value("Studio Publication", made["name"], "status"), "Failed", "the worker leaves it alone")
		self.assertEqual(api.publish()["status"], "Queued", "and the next one can start")

	def test_stopping_while_it_builds(self):
		made, before = api.publish(), self.live()
		original, seen = queue.Progress.tick, []

		def tick(progress, total):
			progress.told = 0
			original(progress, total)
			seen.append(api.get_progress(made["name"]))
			if len(seen) == 2:
				api.stop(made["name"])

		with patch.object(queue.Progress, "tick", tick):
			self.run_job()
		self.assertEqual((seen[1]["status"], seen[1]["done"]), ("Rendering", 1))
		self.assertGreater(seen[1]["total"], 2)
		self.assertEqual(len(seen), 2)
		row = api.get_progress(made["name"])
		self.assertEqual(row["status"], "Failed")
		self.assertIn("Stopped by", row["error"])
		self.assertEqual(self.live(), before)

	def test_problems_are_shown_with_the_publication(self):
		page = frappe.get_doc("Studio Page", self.pages["/"] if isinstance(self.pages, dict) and "/" in self.pages else frappe.db.get_value("Studio Website", self.website, "home_page"))
		hidden = [s.hidden for s in page.sections]
		for s in page.sections:
			s.db_set("hidden", 1)
		try:
			made = api.publish()
			self.run_job()
			out = api.get_progress(made["name"])
			self.assertEqual(out["status"], "Failed")
			self.assertTrue(any("no visible sections" in e["message"] for e in out["report"]["errors"]))
		finally:
			for s, was in zip(page.sections, hidden, strict=True):
				s.db_set("hidden", was)

	def test_an_interrupted_publication_is_closed(self):
		made = api.publish()
		frappe.db.set_value("Studio Publication", made["name"], "status", "Rendering")
		self.assertFalse(api.get_progress(made["name"])["running"], "no worker holds the lease any more")
		self.assertIn("interrupted", self.latest().error)
		self.assertEqual(api.publish()["status"], "Queued")

	def test_a_running_one_is_not_disturbed(self):
		made = api.publish()
		frappe.db.set_value("Studio Publication", made["name"], "status", "Rendering")
		lease = leases.acquire(self.website)
		try:
			self.assertTrue(api.get_progress(made["name"])["running"])
		finally:
			lease.release()

	def test_another_publish_in_between(self):
		made = api.publish()
		lease = leases.acquire(self.website)
		try:
			self.run_job()
		finally:
			lease.release()
		self.assertIn("Another publish", api.get_progress(made["name"])["error"])

	def test_the_lease_is_kept_alive(self):
		lease = leases.acquire(self.website)
		try:
			progress = queue.Progress("X", lease)
			frappe.cache.expire(leases._key(self.website), 5)
			progress.renewed -= queue.RENEW_EVERY
			progress.tick(10)
			self.assertGreater(frappe.cache.ttl(leases._key(self.website)), 60)
			self.assertEqual(queue.progress("X"), {"done": 0, "total": 10})
		finally:
			lease.release()

	def test_counting_pages(self):
		snap = engine.capture(self.website)
		self.assertEqual(queue.route_count(self.website), engine.count_routes(snap))

	def test_too_many_records_are_refused_not_dropped(self):
		from abenext_studio.api import content as content_api

		frappe.set_user("Administrator")
		for title in ("One", "Two"):
			content_api.save_record("studio.service", {"title": title, "studio_status": "Approved"})
		with patch.object(engine, "MAX_RECORDS", 1):
			report = engine.validate_snapshot(engine.capture(self.website))
		self.assertTrue(any("at most 1 approved" in e["message"] for e in report["errors"]), report["errors"])
