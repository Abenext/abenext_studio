"""Chat and phone from Abenext Engage (R108): only the exact line from Engage is accepted, only its host and key are
kept, the publication carries the tag and the policy sources, previews never load it, a rollback restores it.

Destructive like the other Studio suites: run on a test site.
"""

import frappe

from abenext_studio.api import integrations as api
from abenext_studio.api import publish as publish_api
from abenext_studio.engine import engage
from abenext_studio.engine import publish as engine
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_publishing import PublishingCase, html_of, serve

KEY = "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6"
LINE = (
	f'<script async src="https://engage.example.com/assets/abenext_engage/chat.js" data-key="{KEY}"></script>'
)


class EngageCase(PublishingCase):
	def setUp(self):
		super().setUp()
		frappe.db.set_value(
			"Studio Website", self.website, {"engage_enabled": 0, "engage_host": None, "engage_key": None}
		)


class TestLine(EngageCase):
	def test_only_the_line_from_engage(self):
		self.assertEqual(engage.parse(LINE), ("engage.example.com", KEY))
		self.assertEqual(
			engage.parse("  " + LINE.replace("ENGAGE", "engage") + "\n"), ("engage.example.com", KEY)
		)
		for bad in (
			LINE.replace("https://", "http://"),
			LINE.replace("engage.example.com", "engage.example.com:8443"),
			LINE.replace("engage.example.com", "me@engage.example.com"),
			LINE.replace("chat.js", "chat.js?x=1"),
			LINE.replace("/assets/abenext_engage/chat.js", "/files/evil.js"),
			LINE.replace(KEY, KEY[:-1]),
			LINE.replace(KEY, KEY[:-1] + "-"),
			LINE + "<script>alert(1)</script>",
			LINE.replace("async ", 'async onload="alert(1)" '),
			LINE.replace("engage.example.com", "localhost"),
			"",
			KEY,
		):
			self.assertIsNone(engage.parse(bad), bad)

	def test_the_tag_is_written_by_studio_and_sources_are_merged(self):
		tag, sources = engage.head_tag({"enabled": True, "host": "engage.example.com", "key": KEY})
		self.assertEqual(tag, LINE)
		self.assertEqual(
			sources,
			{
				"script-src": ["https://engage.example.com"],
				"connect-src": ["https://engage.example.com", engage.VOICE],
			},
		)
		self.assertEqual(
			engage.head_tag({"enabled": False, "host": "engage.example.com", "key": KEY}), ("", {})
		)
		merged = engage.merge(
			{"script-src": ["https://plausible.io"], "connect-src": ["https://plausible.io"]}, sources
		)
		self.assertEqual(
			merged["connect-src"], ["https://plausible.io", "https://engage.example.com", engage.VOICE]
		)


class TestSettings(EngageCase):
	def rev(self):
		return frappe.db.get_value("Studio Website", self.website, "draft_rev")

	def test_administrator_saves_only_host_and_key(self):
		frappe.set_user("dm-admin@example.com")
		before = self.rev()
		out = api.save_engage(before, 1, LINE)["engage"]
		self.assertEqual(
			(out["enabled"], out["configured"], out["host"], out["key_end"]),
			(True, True, "engage.example.com", KEY[-4:]),
		)
		self.assertEqual(self.rev(), before + 1, "counts as an unpublished change")
		row = frappe.db.get_value("Studio Website", self.website, ["engage_host", "engage_key"], as_dict=True)
		self.assertEqual((row.engage_host, row.engage_key), ("engage.example.com", KEY))
		self.assertFalse(
			frappe.db.sql(
				"select 1 from `tabStudio Website` where engage_host like '%<%' or engage_key like '%<%'"
			)
		)
		off = api.save_engage(self.rev(), 0)["engage"]
		self.assertEqual(
			(off["enabled"], off["configured"]), (False, True), "switching off keeps the line for next time"
		)
		self.assertTrue(api.save_engage(self.rev(), 1)["engage"]["enabled"])

	def test_wrong_lines_and_other_roles_are_refused(self):
		frappe.set_user("dm-admin@example.com")
		with self.assertRaisesRegex(frappe.ValidationError, "Copy Code"):
			api.save_engage(self.rev(), 1, "<script>alert(1)</script>")
		with self.assertRaisesRegex(frappe.ValidationError, "Paste the line"):
			api.save_engage(self.rev(), 1)
		for user in ("dm-content@example.com", "dm-designer@example.com", "dm-publisher@example.com"):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError, msg=user):
				api.save_engage(self.rev(), 1, LINE)
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value("Studio Website", self.website, "engage_enabled"))


class TestPublishing(EngageCase):
	def set(self, on, line=None):
		frappe.set_user("dm-admin@example.com")
		api.save_engage(
			frappe.db.get_value("Studio Website", self.website, "draft_rev"), 1 if on else 0, line
		)
		frappe.set_user("Administrator")

	def test_publication_carries_the_widget_and_rollback_restores_it(self):
		plain = self.publish("no chat")
		self.set(True, LINE)
		self.assertNotIn(b"abenext_engage", html_of(serve("/")), "nothing changes before publishing")
		with_chat = self.publish("with chat")
		resp = serve("/about-us")
		self.assertIn(LINE.encode(), html_of(resp))
		csp = resp.headers["Content-Security-Policy"]
		self.assertIn("script-src 'self'", csp)
		self.assertIn(" https://engage.example.com;", csp.split("style-src")[0])
		self.assertIn(f"connect-src 'self' https://engage.example.com {engage.VOICE};", csp)
		self.assertIn("style-src 'self';", csp, "no inline styles needed")
		self.assertTrue(engine.read_manifest(frappe.get_doc("Studio Publication", with_chat))["engage"])
		frappe.set_user("dm-admin@example.com")
		self.assertTrue(api.get_integrations()["engage"]["live"])
		frappe.set_user("Administrator")

		engine.rollback(self.website, plain, with_chat)
		engine.invalidate_live_cache()
		self.assertNotIn(b"abenext_engage", html_of(serve("/")))
		self.assertNotIn("engage.example.com", serve("/").headers["Content-Security-Policy"])

	def test_previews_never_load_it(self):
		self.set(True, LINE)
		name = self.publish("preview check")
		seq = frappe.db.get_value("Studio Publication", name, "seq")
		frappe.set_user("dm-content@example.com")
		link = publish_api.publication_preview_link(name, "/")
		frappe.form_dict.update({"t": link["url"].split("t=")[1], "route": "/"})
		try:
			resp = StudioPreviewRenderer(f"studio-preview/pub/{seq}").render()
		finally:
			frappe.form_dict.pop("route", None)
			frappe.set_user("Administrator")
		self.assertNotIn(
			"engage.example.com", resp.headers["Content-Security-Policy"], "the policy blocks the script"
		)
