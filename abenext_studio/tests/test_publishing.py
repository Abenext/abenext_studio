"""Milestone 1.4: publishing, immutable artifacts, atomic switch, leases and fencing, failures, rollback,
preview links, public runtime, route conflicts, retention and cache isolation.

Destructive like the other Studio suites: run on a test site.
"""

import gzip
import json
import os
import re
import time

import frappe
from werkzeug.test import EnvironBuilder

from abenext_studio.api import components as components_api
from abenext_studio.api import pages as pages_api
from abenext_studio.api import publish as publish_api
from abenext_studio.engine import leases, preview_tokens, retention
from abenext_studio.engine import publish as engine
from abenext_studio.engine.assets import path_for, store_dir
from abenext_studio.engine.public_runtime import StudioPublicRenderer
from abenext_studio.engine.registry import get_registry
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.samples.loader import install as install_sample
from abenext_studio.tests.test_data_model import USERS, StudioTestCase, _user, attempt, reset_website

LEAK = re.compile(r"abenext|\babx[-_]|design\s?360|threads\s?co|ventureforce|\bvfg\b|erpnext", re.I)
USERS_14 = {"dm-publisher@example.com": ["Website Publisher"]}


def serve(path, headers=None):
	"""Request `path` from the public runtime as a visitor would; None if Studio doesn't serve it."""
	old = getattr(frappe.local, "request", None)
	frappe.local.request = EnvironBuilder(path=path, method="GET", headers=headers or {}).get_request()
	try:
		r = StudioPublicRenderer(path.strip("/"))
		return r.render() if r.can_render() else None
	finally:
		frappe.local.request = old


def html_of(response) -> bytes:
	data = response.get_data()
	return gzip.decompress(data) if response.headers.get("Content-Encoding") == "gzip" else data


class PublishingCase(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for email, roles in USERS_14.items():
			_user(email, roles)
		cls.pages = install_sample("juniper_bakery")["pages"]
		frappe.db.set_value("Studio Website", cls.website, "public_routing", "Studio pages and home page")
		frappe.db.commit()
		engine.invalidate_live_cache()

	@classmethod
	def tearDownClass(cls):
		engine.TEST_HOOKS.clear()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def tearDown(self):
		engine.TEST_HOOKS.clear()
		frappe.form_dict.pop("t", None)
		super().tearDown()

	def live(self):
		return frappe.db.get_value("Studio Website", self.website, "live_publication")

	def latest(self):
		return frappe.get_all(
			"Studio Publication",
			filters={"website": self.website},
			fields=["*"],
			order_by="seq desc",
			limit=1,
		)[0]

	def publish(self, note=None):
		return engine.publish(self.website, note=note)


class TestPublish(PublishingCase):
	def test_publish_writes_an_immutable_complete_artifact(self):
		name = self.publish("first")
		pub = frappe.get_doc("Studio Publication", name)
		self.assertEqual(pub.status, "Live")
		self.assertEqual(self.live(), name)
		self.assertEqual(engine.verify_integrity(pub), [])
		folder = engine.publication_dir(self.website, pub.seq)
		manifest = engine.read_manifest(pub)
		self.assertEqual(set(manifest["routes"]), {"/", "/about-us", "/our-bakes", "/visit-us"})
		self.assertTrue(os.path.isfile(os.path.join(folder, "404.html.gz")))
		self.assertTrue(os.path.isfile(os.path.join(folder, "snapshot.json.gz")))
		for entry in manifest["routes"].values():
			path = os.path.join(folder, entry["file"])
			self.assertFalse(os.stat(path).st_mode & 0o222, "artifact files are read-only")
			html = gzip.decompress(open(path, "rb").read()).decode()
			self.assertNotIn("/assets/", html, "C8: no mutable app asset paths")
			self.assertEqual(LEAK.findall(html), [], "C4: no Abenext identifiers in a published website")
			self.assertNotIn('data-stu-section="s_demo"', html)
		for asset in manifest["assets"]:
			self.assertTrue(asset["url"].startswith("/files/studio/a/"))
			self.assertTrue(os.path.basename(asset["url"]).startswith(asset["sha256"]))
		self.assertEqual(
			frappe.db.count("Studio Publication Asset", {"publication": name}), len(manifest["assets"])
		)
		# a publication folder is never written twice
		with self.assertRaises(engine.PublishError):
			engine.render_snapshot(engine.capture(self.website), pub.seq, name)
		# published_rev records what went live
		home = frappe.get_doc("Studio Page", self.pages["home"])
		self.assertEqual(home.published_rev, home.draft_rev)

	def test_public_runtime_serves_only_the_live_publication(self):
		name = self.publish()
		pub = frappe.get_doc("Studio Publication", name)
		resp = serve("/about-us", {"Accept-Encoding": "gzip"})
		self.assertEqual(resp.status_code, 200)
		entry = engine.read_manifest(pub)["routes"]["/about-us"]
		artifact = gzip.decompress(
			open(os.path.join(engine.publication_dir(self.website, pub.seq), entry["file"]), "rb").read()
		)
		self.assertEqual(html_of(resp), artifact)
		self.assertEqual(resp.headers["ETag"], f'"{entry["sha256"]}"')
		self.assertIn("frame-ancestors 'none'", resp.headers["Content-Security-Policy"])
		self.assertEqual(serve("/about-us", {"If-None-Match": f'"{entry["sha256"]}"'}).status_code, 304)
		self.assertEqual(html_of(serve("/about-us")), artifact, "plain response when gzip isn't accepted")
		# drafts never reach the public site
		self.assertIsNone(serve("/wholesale"), "a Draft page isn't published")
		self.assertIsNone(serve("/login"))
		self.assertIsNone(serve("/studio"))
		frappe.set_user("dm-designer@example.com")
		page = pages_api.get_page(self.pages["about"])
		pages_api.save_page(page["name"], page["draft_rev"], {"title": "About us (draft edit)"})
		frappe.db.commit()
		self.assertNotIn(b"draft edit", html_of(serve("/about-us")))
		frappe.form_dict["t"] = preview_tokens.make("draft", page["name"])
		preview = StudioPreviewRenderer(f"studio-preview/page/{page['name']}").render()
		self.assertIn(b"no-store", preview.headers["Cache-Control"].encode())
		self.assertEqual(serve("/about-us").headers["X-Studio-Publication"], str(pub.seq))

	def test_home_route_only_when_enabled(self):
		self.publish()
		frappe.db.set_value("Studio Website", self.website, "public_routing", "Studio pages")
		engine.invalidate_live_cache()
		self.assertIsNone(serve("/"))
		self.assertIsNotNone(serve("/about-us"))
		frappe.db.set_value("Studio Website", self.website, "public_routing", "Off")
		engine.invalidate_live_cache()
		self.assertIsNone(serve("/about-us"))
		frappe.db.set_value("Studio Website", self.website, "public_routing", "Studio pages and home page")
		engine.invalidate_live_cache()
		self.assertIsNotNone(serve("/"))


class TestFailuresAndConcurrency(PublishingCase):
	def setUp(self):
		super().setUp()
		self.good = self.publish("baseline")

	def test_validation_failure_leaves_the_live_site_unchanged(self):
		page = frappe.get_doc("Studio Page", self.pages["bakes"])
		frappe.db.set_value(
			"Studio Page", page.name, "status", "Draft"
		)  # still linked from menus and buttons
		frappe.db.commit()
		try:
			with self.assertRaises(engine.PublishValidationError):
				self.publish("broken")
			failed = self.latest()
			self.assertEqual(failed.status, "Failed")
			report = json.loads(failed.validation_report)
			self.assertTrue(any("isn't included in the website" in e["message"] for e in report["errors"]))
			self.assertEqual(self.live(), self.good)
			self.assertFalse(os.path.exists(engine.publication_dir(self.website, failed.seq)))
			self.assertIsNotNone(serve("/our-bakes"), "the live publication still serves the page")
		finally:
			frappe.db.set_value("Studio Page", page.name, "status", "Included")
			frappe.db.commit()

	def test_render_failure_leaves_the_live_site_unchanged(self):
		def boom(_pub):
			raise RuntimeError("disk full")

		engine.TEST_HOOKS["before_finalize"] = boom
		with self.assertRaises(engine.PublishError):
			self.publish("will fail")
		failed = self.latest()
		self.assertEqual(failed.status, "Failed")
		self.assertIn("RuntimeError", failed.error)
		self.assertEqual(self.live(), self.good)
		root = os.path.join(engine.publications_root(), self.website)
		self.assertEqual(
			[d for d in os.listdir(root) if d.startswith(".tmp")], [], "temporary files are removed"
		)
		self.assertFalse(os.path.exists(engine.publication_dir(self.website, failed.seq)))

	def test_second_publisher_is_refused_while_the_lease_is_held(self):
		newer = self.publish("newer")
		lease = leases.acquire(self.website)
		try:
			with self.assertRaises(leases.PublishBusyError):
				self.publish("concurrent")
			with self.assertRaises(leases.PublishBusyError):
				engine.rollback(self.website, self.good, newer)
		finally:
			lease.release()
		self.assertEqual(self.live(), newer)

	def test_fencing_stops_a_stale_publisher(self):
		# Another operation took over after this publish's lease expired: it bumps the fence.
		engine.TEST_HOOKS["before_switch"] = lambda _pub: leases.take_fence(self.website)
		with self.assertRaises(engine.PublishError):
			self.publish("stale")
		stale = self.latest()
		self.assertEqual(stale.status, "Failed")
		self.assertIn("finished first", stale.error)
		self.assertEqual(self.live(), self.good)

	def test_lost_lease_stops_the_switch(self):
		engine.TEST_HOOKS["before_switch"] = lambda _pub: frappe.cache.delete(leases._key(self.website))
		with self.assertRaises(engine.PublishError):
			self.publish("lease lost")
		self.assertEqual(self.live(), self.good)

	def test_only_publishers_can_publish(self):
		for user in ("dm-content@example.com", "dm-designer@example.com"):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError):
				publish_api.publish("nope")
			with self.assertRaises(frappe.PermissionError):
				publish_api.rollback(self.good, self.good)
		frappe.set_user("dm-publisher@example.com")
		result = publish_api.publish("by publisher")
		self.assertEqual(result["status"], "Live")
		self.assertEqual(
			frappe.db.get_value("Studio Publication", result["name"], "published_by"),
			"dm-publisher@example.com",
		)


class TestRollback(PublishingCase):
	def test_rollback_is_byte_identical_after_a_component_upgrade(self):
		v1 = self.publish("v1")
		home_v1 = html_of(serve("/"))
		comp = get_registry().latest("hero.split")
		original = comp.template_source
		try:
			comp.template_source = original + "<!-- upgraded component -->"
			comp._template = None
			v2 = self.publish("v2 after upgrade")
			self.assertIn(b"upgraded component", html_of(serve("/")))
			frappe.set_user("dm-publisher@example.com")
			result = publish_api.rollback(v1, v2)
			self.assertEqual(result["status"], "Live")
		finally:
			comp.template_source = original
			comp._template = None
		self.assertEqual(self.live(), v1)
		self.assertEqual(frappe.db.get_value("Studio Publication", v2, "status"), "Superseded")
		self.assertEqual(html_of(serve("/")), home_v1, "rollback serves exactly what was published")

	def test_rollback_refuses_a_damaged_publication(self):
		v1 = self.publish("v1")
		v2 = self.publish("v2")
		pub = frappe.get_doc("Studio Publication", v1)
		entry = engine.read_manifest(pub)["routes"]["/about-us"]
		path = os.path.join(engine.publication_dir(self.website, pub.seq), entry["file"])
		os.chmod(path, 0o644)
		with open(path, "ab") as f:
			f.write(b"tampered")
		with self.assertRaises(engine.PublicationIntegrityError):
			engine.rollback(self.website, v1, v2)
		self.assertEqual(self.live(), v2)
		log = frappe.get_all(
			"Studio Publish Log", filters={"publication": v1, "action": "Rollback"}, fields=["result"]
		)
		self.assertEqual(log[0].result, "Refused")

	def test_rollback_with_a_stale_view_is_refused(self):
		v1 = self.publish("v1")
		self.publish("v2")
		v3 = self.publish("v3")
		with self.assertRaises(engine.PublishError):
			engine.rollback(
				self.website,
				v1,
				base=frappe.db.get_value(
					"Studio Publication", {"seq": frappe.db.get_value("Studio Publication", v3, "seq") - 1}
				),
			)
		self.assertEqual(self.live(), v3)

	def test_failed_publications_cant_be_restored(self):
		engine.TEST_HOOKS["before_finalize"] = lambda _p: (_ for _ in ()).throw(RuntimeError("x"))
		with self.assertRaises(engine.PublishError):
			self.publish("fails")
		engine.TEST_HOOKS.clear()
		failed = self.latest().name
		with self.assertRaises(frappe.ValidationError):
			engine.rollback(self.website, failed, self.live())


class TestPreviewLinks(PublishingCase):
	def preview(self, name, token):
		frappe.form_dict["t"] = token
		return StudioPreviewRenderer(f"studio-preview/page/{name}").render()

	def test_signed_expiring_links(self):
		name = self.pages["home"]
		frappe.set_user("dm-content@example.com")
		good = preview_tokens.make("draft", name)
		resp = self.preview(name, good)
		self.assertEqual(resp.status_code, 200)
		self.assertIn("noindex", resp.headers["X-Robots-Tag"])
		self.assertIn("no-store", resp.headers["Cache-Control"])
		self.assertIn(b'<meta name="robots" content="noindex, nofollow">', resp.get_data())
		self.assertRegex(resp.get_data().decode(), r'href="/studio-preview/page/[a-z0-9]+\?t=[\w-]+\.[\w-]+"')
		self.assertEqual(self.preview(name, None).status_code, 404, "no token")
		self.assertEqual(self.preview(name, good[:-2] + "xx").status_code, 404, "tampered")
		self.assertEqual(
			self.preview(name, preview_tokens.make("draft", self.pages["about"])).status_code,
			404,
			"other page",
		)
		self.assertEqual(
			self.preview(name, preview_tokens.make("draft", name, ttl=-5)).status_code, 403, "expired"
		)
		frappe.set_user("dm-designer@example.com")
		self.assertEqual(self.preview(name, good).status_code, 404, "issued to another user")
		frappe.set_user("Guest")
		self.assertEqual(self.preview(name, good).status_code, 404)

	def test_publication_preview(self):
		name = self.publish("previewable")
		seq = frappe.db.get_value("Studio Publication", name, "seq")
		frappe.set_user("dm-content@example.com")
		link = publish_api.publication_preview_link(name, "/about-us")
		frappe.form_dict.update({"t": link["url"].split("t=")[1], "route": "/about-us"})
		resp = StudioPreviewRenderer(f"studio-preview/pub/{seq}").render()
		frappe.form_dict.pop("route", None)
		self.assertEqual(resp.status_code, 200)
		self.assertIn(b"noindex", resp.get_data())
		self.assertIn("frame-ancestors 'self'", resp.headers["Content-Security-Policy"])
		frappe.form_dict["t"] = preview_tokens.make("publication:999", None)
		self.assertEqual(StudioPreviewRenderer(f"studio-preview/pub/{seq}").render().status_code, 404)


class TestRoutesRetentionRestore(PublishingCase):
	def test_route_conflict_with_a_published_web_page(self):
		wp = frappe.get_doc(
			{
				"doctype": "Web Page",
				"title": "Old about",
				"route": "about-us",
				"published": 1,
				"main_section": "x",
			}
		)
		wp.insert(ignore_permissions=True)
		try:
			report = engine.validate_snapshot(engine.capture(self.website))
			self.assertFalse(report["ok"])
			self.assertTrue(
				any("Web Page" in e["message"] and e["route"] == "/about-us" for e in report["errors"])
			)
			with self.assertRaises(engine.PublishValidationError):
				self.publish("conflict")
		finally:
			frappe.delete_doc("Web Page", wp.name, force=True, ignore_permissions=True)
			frappe.db.commit()

	def test_retention_keeps_live_pinned_and_referenced_files(self):
		first = self.publish("old 1")
		second = self.publish("old 2")
		pinned = self.publish("pinned")
		engine.set_pinned(pinned, True)
		live = self.publish("live")
		frappe.db.commit()
		orphan = os.path.join(store_dir(), "0" * 64 + ".css")
		with open(orphan, "w") as f:
			f.write("/* orphan */")
		os.utime(orphan, (time.time() - 3 * 86400,) * 2)
		old_keep, old_days = retention.KEEP_LAST, retention.KEEP_DAYS
		retention.KEEP_LAST, retention.KEEP_DAYS = 1, 0
		try:
			result = retention.purge(self.website, now=frappe.utils.add_days(frappe.utils.now_datetime(), 1))
		finally:
			retention.KEEP_LAST, retention.KEEP_DAYS = old_keep, old_days
		self.assertIn(first, result["purge"])
		self.assertIn(second, result["purge"])
		self.assertNotIn(pinned, result["purge"])
		self.assertNotIn(live, result["purge"])
		self.assertEqual(frappe.db.get_value("Studio Publication", first, "status"), "Purged")
		self.assertFalse(
			os.path.exists(
				engine.publication_dir(self.website, frappe.db.get_value("Studio Publication", first, "seq"))
			)
		)
		self.assertFalse(os.path.exists(orphan), "unreferenced old files are removed")
		for pub in (pinned, live):
			self.assertEqual(
				engine.verify_integrity(frappe.get_doc("Studio Publication", pub)),
				[],
				"files of retained publications are kept",
			)
		self.assertIsNotNone(serve("/"))

	def test_restore_a_saved_version_into_the_draft(self):
		frappe.set_user("dm-designer@example.com")
		page = pages_api.get_page(self.pages["about"])
		original_title = page["title"]
		pages_api.save_version(page["name"])
		rev = pages_api.list_revisions(page["name"])[0]["name"]
		page = pages_api.save_page(page["name"], page["draft_rev"], {"title": "Changed title"})
		page = components_api.add_section(page["name"], page["draft_rev"], "cta.band")["page"]
		restored = pages_api.restore_revision(page["name"], rev, page["draft_rev"])
		self.assertEqual(restored["title"], original_title)
		self.assertEqual(len(restored["sections"]), len(page["sections"]) - 1)
		reasons = [r["reason"] for r in pages_api.list_revisions(page["name"])]
		self.assertIn("Pre-restore", reasons)
		frappe.set_user("dm-content@example.com")
		with self.assertRaises(frappe.PermissionError):
			pages_api.restore_revision(page["name"], rev, restored["draft_rev"])

	def test_status_api(self):
		self.publish("status")
		frappe.set_user("dm-content@example.com")
		status = publish_api.get_status()
		self.assertTrue(status["live"])
		self.assertFalse(status["can_publish"])
		self.assertIn("/about-us", status["public_routes"])
		self.assertTrue(status["publications"])
		check = publish_api.check()
		self.assertTrue(check["ok"])
		with self.assertRaises(frappe.PermissionError):
			publish_api.set_public_routing("Off")
