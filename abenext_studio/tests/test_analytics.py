"""Milestone 1.6c: optional website analytics (C6, R46). Default none; administrators only; allowlisted
providers; the publication carries the tags and the policy sources; previews never track.

Destructive like the other Studio suites: run on a test site.
"""

import frappe

from abenext_studio.api import publish as publish_api
from abenext_studio.api import website as website_api
from abenext_studio.engine import analytics
from abenext_studio.engine import publish as engine
from abenext_studio.engine.public_runtime import public_csp
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_publishing import PublishingCase, html_of, serve


def s(provider, domain="", host="", id=""):
	return {"provider": provider, "domain": domain, "host": host, "id": id}


class TestAnalyticsRules(PublishingCase):
	def test_default_is_none_and_adds_nothing(self):
		doc = frappe.get_doc("Studio Website", self.website)
		self.assertEqual(analytics.settings_of(doc)["provider"], "None")
		self.assertEqual(analytics.head_tags(analytics.settings_of(doc)), ("", [], {}))
		self.assertEqual(public_csp(["'sha256-x'"], {}), public_csp(["'sha256-x'"]))

	def test_only_safe_values_pass(self):
		self.assertEqual(analytics.validate(s("Plausible", "example.com")), [])
		self.assertEqual(analytics.validate(s("Plausible", "shop.example.co.uk", "https://stats.example.com")), [])
		self.assertEqual(analytics.validate(s("Google Analytics 4", id="G-ABC123XYZ9")), [])
		for bad in (
			s("Matomo"),
			s("Plausible", ""),
			s("Plausible", 'example.com" onload="alert(1)'),
			s("Plausible", "example.com", "http://stats.example.com"),
			s("Plausible", "example.com", "https://stats.example.com/js"),
			s("Plausible", "example.com", "https://user@stats.example.com"),
			s("Plausible", "example.com", "javascript:alert(1)"),
			s("Google Analytics 4", id="UA-12345-1"),
			s("Google Analytics 4", id="G-ABC');alert(1);//"),
		):
			self.assertTrue(analytics.validate(bad), bad)
			if bad["provider"] in analytics.PROVIDERS:
				self.assertEqual(analytics.head_tags(bad), ("", [], {}), "invalid settings never produce tags")

	def test_tags_and_policy_sources(self):
		tag, hashes, src = analytics.head_tags(s("Plausible", "example.com"))
		self.assertEqual(tag, '<script defer data-domain="example.com" src="https://plausible.io/js/script.js"></script>')
		self.assertEqual((hashes, src["script-src"], src["connect-src"]), ([], ["https://plausible.io"], ["https://plausible.io"]))
		tag, hashes, src = analytics.head_tags(s("Google Analytics 4", id="G-ABC123XYZ9"))
		self.assertIn("googletagmanager.com/gtag/js?id=G-ABC123XYZ9", tag)
		self.assertEqual(hashes, [analytics._hash(analytics._ga_inline("G-ABC123XYZ9"))])
		csp = public_csp(["'sha256-a'", *hashes], src)
		self.assertIn("script-src 'self' 'sha256-a' " + hashes[0] + " https://www.googletagmanager.com;", csp)
		self.assertIn("connect-src 'self' https://*.google-analytics.com", csp)
		self.assertIn("img-src 'self' data: https://*.google-analytics.com", csp)
		self.assertIn("form-action 'self'", csp)


class TestAnalyticsSettings(PublishingCase):
	def rev(self):
		return frappe.db.get_value("Studio Website", self.website, "draft_rev")

	def test_only_administrators_change_it(self):
		for user in ("dm-content@example.com", "dm-designer@example.com", "dm-publisher@example.com"):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError, msg=user):
				website_api.save_analytics(self.rev(), "Plausible", "example.com")
		frappe.set_user("dm-designer@example.com")
		doc = frappe.get_doc("Studio Website", self.website)
		doc.analytics_provider, doc.analytics_domain = "Plausible", "example.com"
		with self.assertRaises(frappe.PermissionError):
			doc.save()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Studio Website", self.website, "analytics_provider") or "None", "None")

	def test_administrator_saves_and_switches_provider(self):
		frappe.set_user("dm-admin@example.com")
		before = self.rev()
		out = website_api.save_analytics(before, "Plausible", " Example.COM ")
		self.assertEqual((out["provider"], out["domain"], out["configured"]), ("Plausible", "example.com", True))
		self.assertEqual(self.rev(), before + 1, "counts as an unpublished change")
		out = website_api.save_analytics(self.rev(), "Google Analytics 4", measurement_id="g-abc123xyz9")
		row = frappe.db.get_value("Studio Website", self.website, ["analytics_provider", "analytics_domain", "analytics_id"], as_dict=True)
		self.assertEqual((row.analytics_provider, row.analytics_domain, row.analytics_id), ("Google Analytics 4", None, "G-ABC123XYZ9"))
		self.assertTrue(any("consent" in n for n in out["notes"]))
		with self.assertRaises(frappe.ValidationError):
			website_api.save_analytics(self.rev(), "Plausible", "not a domain")
		website_api.save_analytics(self.rev(), "None")
		self.assertIsNone(frappe.db.get_value("Studio Website", self.website, "analytics_id"))
		overview = website_api.get_overview()
		self.assertEqual(overview["analytics"]["configured"], False)


class TestAnalyticsPublishing(PublishingCase):
	def set(self, provider, **kw):
		frappe.set_user("dm-admin@example.com")
		website_api.save_analytics(frappe.db.get_value("Studio Website", self.website, "draft_rev"), provider, **kw)
		frappe.set_user("Administrator")

	def test_publication_carries_analytics_and_rollback_restores_it(self):
		self.set("None")
		plain = self.publish("no analytics")
		home = html_of(serve("/"))
		self.assertNotIn(b"plausible", home)
		self.assertNotIn(b"googletagmanager", home)
		self.assertNotIn("plausible.io", serve("/").headers["Content-Security-Policy"])

		self.set("Plausible", domain="example.com")
		self.assertNotIn(b"plausible", html_of(serve("/")), "nothing changes before publishing")
		with_analytics = self.publish("with analytics")
		resp = serve("/about-us")
		self.assertIn(b'data-domain="example.com" src="https://plausible.io/js/script.js"', html_of(resp))
		csp = resp.headers["Content-Security-Policy"]
		self.assertIn("script-src 'self'", csp)
		self.assertIn("https://plausible.io", csp)
		manifest = engine.read_manifest(frappe.get_doc("Studio Publication", with_analytics))
		self.assertEqual(manifest["analytics"], "Plausible")
		self.assertEqual(publish_api.get_status()["analytics"]["live_provider"], "Plausible")

		engine.rollback(self.website, plain, with_analytics)
		engine.invalidate_live_cache()
		self.assertNotIn(b"plausible", html_of(serve("/")), "rollback brings back the publication's own setting")
		self.assertNotIn("plausible.io", serve("/").headers["Content-Security-Policy"])

	def test_previews_never_send_analytics(self):
		self.set("Plausible", domain="example.com")
		name = self.publish("preview check")
		seq = frappe.db.get_value("Studio Publication", name, "seq")
		frappe.set_user("dm-content@example.com")
		link = publish_api.publication_preview_link(name, "/")
		frappe.form_dict.update({"t": link["url"].split("t=")[1], "route": "/"})
		try:
			resp = StudioPreviewRenderer(f"studio-preview/pub/{seq}").render()
		finally:
			frappe.form_dict.pop("route", None)
		self.assertEqual(resp.status_code, 200)
		self.assertNotIn("plausible.io", resp.headers["Content-Security-Policy"], "the policy blocks the script")
