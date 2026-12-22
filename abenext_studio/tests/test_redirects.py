"""Redirects and the editable robots.txt (R63, R64). Destructive like the other Studio suites: run on a test site."""

import json

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.test import EnvironBuilder

from abenext_studio.api import pages as pages_api
from abenext_studio.api import publish as publish_api
from abenext_studio.api import redirects as api
from abenext_studio.api import website as website_api
from abenext_studio.engine import publish as engine
from abenext_studio.engine import redirects, robots, routing, seo
from abenext_studio.engine.public_runtime import NEVER_SERVED, StudioPublicRenderer, live_info
from abenext_studio.engine.revisions import StudioConflictError
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase, serve

DESIGNER, EDITOR, PUBLISHER, ADMIN = (f"dm-{r}@example.com" for r in ("designer", "content", "publisher", "admin"))


def row(source, target, code="301"):
	return {"from_path": source, "to_path": target, "status_code": code}


class TestAddresses(FrappeTestCase):
	def test_old_addresses_are_normalised(self):
		for raw, expected in {
			"old-page": "/old-page",
			" /About_Us/ ": "/about_us",
			"/Team.html": "/team",
			"/shop/index.html": "/shop",
			"/index.php": "/index.php",
			"/my%20page": "/my page",
			"/خدمات": "/خدمات",
			"/%D8%AE%D8%AF%D9%85%D8%A7%D8%AA": "/خدمات",
		}.items():
			self.assertEqual(redirects.check_source(raw), expected, raw)

	def test_old_addresses_that_are_refused(self):
		for raw in (
			"", "/", "/index.html", "https://x.example/a", "//x.example", "/a?b=1", "/a#b", "/blog/*", "/a//b",
			"/a/../b", "/a/%2e%2e/b", "/<script>", "/a\nb", "/a\\b", "/" + "a" * 200,
			"/app", "/App/todo", "/about.html", "/api/method/x", "/login", "/studio/pages", "/files/x.pdf", "/robots.txt",
		):  # fmt: skip
			with self.assertRaises(routing.RouteError, msg=repr(raw)):
				redirects.check_source(raw)

	def test_new_addresses(self):
		for raw, expected in {
			"new": "/new",
			"/": "/",
			"/contact?interest=support#form": "/contact?interest=support#form",
			"/visit#map": "/visit#map",
			"/files/price list.pdf": "/files/price%20list.pdf",
			"/خدمات": "/%D8%AE%D8%AF%D9%85%D8%A7%D8%AA",
			"https://shop.example/a?b=1": "https://shop.example/a?b=1",
			"https://www.x.example/new?a=1#b": "/new?a=1#b",
			"HTTP://x.example": "/",
		}.items():
			self.assertEqual(redirects.check_target(raw, "x.example"), expected, raw)
		for raw in (
			"", "//evil.example", "/\\evil.example", "javascript:alert(1)", "data:text/html,x", "mailto:a@b.example",
			"ftp://x.example", "https://user:pw@x.example/", "https://", "https://x.example:port/", "/a\r\nSet-Cookie: x=1", "/a/../b",
			"/a//b", "/api/method/logout", "/private/files/x", "/a<b",
		):  # fmt: skip
			with self.assertRaises(routing.RouteError, msg=repr(raw)):
				redirects.check_target(raw, "x.example")

	def test_chains_take_one_hop_and_loops_are_found(self):
		out, loops = redirects.resolve([row("/a", "/b"), row("/b", "/c#x", "302"), row("/c", "/d"), row("/z", "/A/")])
		self.assertEqual(loops, [])
		self.assertEqual(out["/a"], {"to": "/d", "status": 302}, "a temporary step makes the whole hop temporary")
		self.assertEqual(out["/c"], {"to": "/d", "status": 301})
		self.assertEqual(out["/z"]["to"], "/d", "the target is compared like any address")
		out, loops = redirects.resolve([row("/a", "/b"), row("/b", "/a.html"), row("/x", "/a"), row("/ok", "/page")])
		self.assertEqual(sorted(loops), ["/a", "/b", "/x"])
		self.assertEqual(list(out), ["/ok"])

	def test_query_is_kept_only_where_it_belongs(self):
		self.assertEqual(redirects.location("/new", b"utm_source=x&a=b"), "/new?utm_source=x&a=b")
		self.assertEqual(redirects.location("/new#map", b"a=1"), "/new?a=1#map")
		self.assertEqual(redirects.location("/new?b=2", b"a=1"), "/new?b=2")
		self.assertEqual(redirects.location("https://x.example/", b"a=1"), "https://x.example/")
		self.assertNotIn("\r", redirects.location("/new", b"a=1\r\nSet-Cookie: x"))


class TestRobotsRules(FrappeTestCase):
	def test_matching_follows_the_longest_rule(self):
		text = "User-agent: *\nDisallow: /shop\nAllow: /shop/open\nDisallow: /*.pdf$\nDisallow: /same\nAllow: /same"
		for path, blocked in {
			"/shop": True, "/shop/a": True, "/shopping": True, "/shop/open/1": False, "/": False,
			"/a/b.pdf": True, "/a/b.pdf?x": False, "/same": False,
		}.items():  # fmt: skip
			self.assertEqual(robots.is_blocked(text, path), blocked, path)
		self.assertTrue(robots.is_blocked("User-agent: *\nDisallow: /a*b*c$", "/a1b2b3c"))
		self.assertFalse(robots.is_blocked("User-agent: *\nDisallow: /ab*b$", "/ab"), "parts don't overlap")
		self.assertFalse(robots.is_blocked("User-agent: *\nDisallow:", "/x"), "an empty rule blocks nothing")
		self.assertFalse(robots.is_blocked("User-agent: OtherBot\nDisallow: /", "/x"))

	def test_mistakes_name_the_line(self):
		self.assertEqual(robots.validate("# note\nUser-agent: *\nDisallow: /a\nSitemap: https://x.example/s.xml"), [])
		for text, line in {
			"Disallow: /a": 1,
			"User-agent: *\nDissallow: /a": 2,
			"User-agent: *\nDisallow: private": 2,
			"User-agent: *\n\nhello": 3,
			"Sitemap: /sitemap.xml": 1,
			"User-agent:": 1,
			"User-agent: *\nCrawl-delay: soon": 2,
		}.items():
			errors = robots.validate(text)
			self.assertEqual(len(errors), 1, text)
			self.assertIn(f"Line {line}:", errors[0])
		self.assertTrue(robots.validate("User-agent: *\nDisallow: /" + "a" * robots.MAX_LENGTH))

	def test_warnings_say_what_is_hidden(self):
		routes = ["/", "/about", "/work"]
		self.assertEqual(robots.warnings("", routes), [])
		self.assertEqual(robots.warnings("User-agent: *\nDisallow: /app/", routes), [])
		self.assertIn("whole website", robots.warnings("User-agent: *\nDisallow: /", routes)[0])
		self.assertIn("/work", robots.warnings("User-agent: *\nDisallow: /work", routes)[0])
		self.assertIn("/files/", robots.warnings("User-agent: *\nDisallow: /files", routes)[0])
		self.assertIn("Google", robots.warnings("User-agent: Googlebot\nDisallow: /", routes)[0])

	def test_standard_rules_hide_the_desk_but_not_similar_pages(self):
		for path, blocked in {"/app": True, "/app/todo": True, "/apparel": False, "/": False}.items():
			self.assertEqual(robots.is_blocked(seo.DEFAULT_ROBOTS, path), blocked, path)


class TestRedirects(PublishingCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		for name in frappe.get_all("Studio Redirect", pluck="name"):
			frappe.delete_doc("Studio Redirect", name, force=True)
		frappe.db.set_value("Studio Website", self.website, {"robots_txt": None, "primary_domain": None})
		frappe.db.commit()
		super().tearDown()

	def add(self, source, target, code="301"):
		return api.create_redirect(source, target, code)

	def go(self, path, **kw):
		resp = serve(path, **kw)
		return (resp.status_code, resp.headers.get("Location")) if resp is not None else None

	def test_redirect_goes_live_with_publishing_and_a_rollback_takes_it_back(self):
		first = self.publish()
		r = self.add("/Old-About.html", "/about-us")
		self.assertEqual((r["from_path"], r["state"]), ("/old-about", "new"))
		self.assertIsNone(self.go("/old-about"), "a draft redirect isn't served")
		self.assertIn("Redirect from /old-about", [c["label"] for c in publish_api.get_status()["pending"]])
		second = self.publish()
		for path in ("/old-about", "/Old-About", "/old-about/", "/old-about.html"):
			self.assertEqual(self.go(path), (301, "/about-us"), path)
		self.assertEqual(serve("/old-about").headers["Cache-Control"], "no-cache")
		self.assertEqual(self.go("/old-about?utm_source=card"), (301, "/about-us?utm_source=card"))
		self.assertEqual(api.list_redirects()[0]["state"], "live")
		self.assertEqual(publish_api.get_status()["pending"], [])
		self.assertNotIn("/old-about", seo.sitemap_xml(live_info()))
		engine.rollback(self.website, first, second)
		self.assertIsNone(self.go("/old-about"))
		self.assertEqual(api.list_redirects()[0]["state"], "new")
		self.assertIn("Redirect from /old-about", [c["label"] for c in publish_api.get_status()["pending"]])

	def test_switched_off_deleted_and_changed_redirects(self):
		r = self.add("/old-a", "/about-us")
		self.publish()
		r = api.save_redirect(r["name"], r["draft_rev"], {"to_path": "/visit-us", "status_code": "302"})
		self.assertEqual(r["state"], "changed")
		self.assertEqual(self.go("/old-a"), (301, "/about-us"), "the live one stays until publishing")
		self.publish()
		self.assertEqual(self.go("/old-a"), (302, "/visit-us"))
		r = api.save_redirect(r["name"], r["draft_rev"], {"enabled": 0})
		self.assertEqual(r["state"], "off_pending")
		self.assertIn("will be removed", publish_api.get_status()["pending"][0]["label"])
		self.publish()
		self.assertIsNone(self.go("/old-a"))
		self.assertEqual(api.list_redirects()[0]["state"], "off")
		self.assertEqual(publish_api.get_status()["pending"], [])

	def test_nothing_is_served_when_serving_is_off_or_for_other_methods(self):
		self.add("/old-a", "/about-us")
		self.publish()
		frappe.db.set_value("Studio Website", self.website, "public_routing", "Off")
		engine.invalidate_live_cache()
		try:
			self.assertIsNone(self.go("/old-a"))
		finally:
			frappe.db.set_value("Studio Website", self.website, "public_routing", "Studio pages and home page")
			engine.invalidate_live_cache()
		old = getattr(frappe.local, "request", None)
		frappe.local.request = EnvironBuilder(path="/old-a", method="POST").get_request()
		try:
			self.assertFalse(StudioPublicRenderer("old-a").can_render())
		finally:
			frappe.local.request = old

	def test_a_page_and_a_redirect_never_share_an_address(self):
		with attempt(self, frappe.DuplicateEntryError) as e:
			self.add("/about-us", "/")
		self.assertIn("About", str(e.exception))
		self.assertFalse(api.check_address("/about-us")["ok"])
		r = self.add("/old-a", "/about-us")
		self.assertIn("redirect to /about-us", pages_api.check_page_route("/old-a")["message"])
		with attempt(self, frappe.DuplicateEntryError) as e:
			pages_api.create_page("Old A", "/old-a")
		self.assertIn("the redirect to /about-us", str(e.exception))
		with attempt(self, frappe.DuplicateEntryError):
			self.add("/OLD-A/", "/visit-us")
		off = api.save_redirect(r["name"], r["draft_rev"], {"enabled": 0})
		page = pages_api.create_page("Old A", "/old-a")
		with attempt(self, frappe.DuplicateEntryError):
			api.save_redirect(r["name"], off["draft_rev"], {"enabled": 1})
		frappe.delete_doc("Studio Page", page["name"], force=True)

	def test_loops_are_refused_when_saving(self):
		with attempt(self, frappe.ValidationError):
			self.add("/a", "/A.html")
		self.add("/a", "/b")
		self.add("/b", "/c")
		with attempt(self, frappe.ValidationError):
			self.add("/c", "/a")

	def test_publish_checks(self):
		draft = pages_api.create_page("Not ready", "/not-ready")
		self.add("/old-a", "/not-ready")
		report = engine.validate_snapshot(engine.capture(self.website))
		self.assertTrue(any("Not ready" in e["message"] for e in report["errors"]), report["errors"])
		frappe.delete_doc("Studio Page", draft["name"], force=True)
		report = engine.validate_snapshot(engine.capture(self.website))
		self.assertTrue(report["ok"], report["errors"])
		self.assertTrue(any("/not-ready" in w["message"] for w in report["warnings"]))
		self.add("/old-b", "https://shop.example/")
		self.add("/old-c", "/visit-us#map")
		messages = [w["message"] for w in engine.validate_snapshot(engine.capture(self.website))["warnings"]]
		self.assertFalse([m for m in messages if "/old-b" in m or "/old-c" in m])

	def test_only_designers_and_administrators_change_redirects(self):
		r = self.add("/old-a", "/about-us")
		for user in (EDITOR, PUBLISHER):
			frappe.set_user(user)
			self.assertEqual(len(api.list_redirects()), 1)
			with attempt(self, frappe.PermissionError):
				self.add("/old-b", "/about-us")
			with attempt(self, frappe.PermissionError):
				api.save_redirect(r["name"], r["draft_rev"], {"to_path": "/"})
			with attempt(self, frappe.PermissionError):
				api.delete_redirect(r["name"], r["draft_rev"])
			doc = frappe.get_doc("Studio Redirect", r["name"])
			doc.to_path = "/"
			with attempt(self, frappe.PermissionError):
				doc.save()
		frappe.set_user("Guest")
		with attempt(self, frappe.PermissionError):
			api.list_redirects()
		frappe.set_user(DESIGNER)
		saved = api.save_redirect(r["name"], r["draft_rev"], {"to_path": "/visit-us"})
		with attempt(self, StudioConflictError):
			api.save_redirect(r["name"], r["draft_rev"], {"to_path": "/"})
		api.delete_redirect(r["name"], saved["draft_rev"])
		self.assertFalse(frappe.db.exists("Studio Route", {"route": "/old-a"}))

	def test_moving_a_live_page_offers_a_redirect(self):
		page = pages_api.create_page("Moving", "/moving")
		moved = pages_api.save_page(page["name"], page["draft_rev"], {"route": "/moving-2"})
		self.assertIsNone(moved["redirect_suggestion"], "it was never live")
		name = frappe.db.get_value("Studio Page", {"route": "/visit-us"}, "name")
		self.publish()
		rev = frappe.db.get_value("Studio Page", name, "draft_rev")
		moved = pages_api.save_page(name, rev, {"route": "/find-us"})
		try:
			self.assertEqual(moved["redirect_suggestion"], {"from_path": "/visit-us", "to_path": "/find-us"})
			self.add(**{"source": "/visit-us", "target": "/find-us"})
			self.publish()
			self.assertEqual(self.go("/visit-us"), (301, "/find-us"))
			self.assertEqual(serve("/find-us").status_code, 200)
		finally:
			for r in frappe.get_all("Studio Redirect", pluck="name"):
				frappe.delete_doc("Studio Redirect", r, force=True)
			pages_api.save_page(name, moved["draft_rev"], {"route": "/visit-us"})
			frappe.delete_doc("Studio Page", page["name"], force=True)
			self.publish()

	def test_pages_that_only_start_like_a_system_address_are_served(self):
		page = pages_api.create_page("Apparel", "/apparel")
		self.add("/apply", "/about-us")
		doc = frappe.get_doc("Studio Page", page["name"])
		source = frappe.get_doc("Studio Page", {"route": "/about-us"})
		for s in source.sections:
			doc.append("sections", {k: s.get(k) for k in pages_api.SECTION_FIELDS if k != "section_id"})
		doc.status = "Included"
		doc.save()
		try:
			self.publish()
			self.assertEqual(serve("/apparel").status_code, 200)
			self.assertEqual(self.go("/apply"), (301, "/about-us"))
			for name in NEVER_SERVED:
				self.assertIsNone(serve(f"/{name}/x"))
		finally:
			frappe.delete_doc("Studio Page", page["name"], force=True)
			self.publish()

	def test_robots_text_is_published_and_rolled_back(self):
		frappe.db.set_value("Studio Website", self.website, "primary_domain", "juniper.example")
		first = self.publish()
		rev = website_api.get_robots()["draft_rev"]
		saved = website_api.save_robots(rev, "User-agent: *\r\nDisallow: /wholesale  \r\n")
		self.assertEqual(saved["text"], "User-agent: *\nDisallow: /wholesale")
		self.assertTrue(saved["result"].endswith("Sitemap: https://juniper.example/sitemap.xml\n"))
		if seo.other_owner("robots.txt"):
			return  # another app on this site answers /robots.txt
		self.assertNotIn("wholesale", serve("/robots.txt").get_data(as_text=True), "not before publishing")
		self.assertFalse(publish_api.get_status()["robots"]["is_live"])
		second = self.publish()
		self.assertEqual(serve("/robots.txt").get_data(as_text=True), saved["result"])
		engine.rollback(self.website, first, second)
		self.assertEqual(serve("/robots.txt").get_data(as_text=True), saved["standard"])

	def test_robots_warns_before_publishing_and_needs_an_administrator(self):
		rev = website_api.get_robots()["draft_rev"]
		saved = website_api.save_robots(rev, "User-agent: *\nDisallow: /")
		self.assertIn("whole website", saved["warnings"][0])
		report = engine.validate_snapshot(engine.capture(self.website))
		self.assertTrue(report["ok"], "hiding a website can be what someone wants")
		self.assertTrue(any("robots.txt" in w["message"] for w in report["warnings"]))
		with attempt(self, frappe.ValidationError):
			website_api.save_robots(saved["draft_rev"], "Dissallow: /")
		for user in (DESIGNER, EDITOR, PUBLISHER):
			frappe.set_user(user)
			with attempt(self, frappe.PermissionError):
				website_api.save_robots(saved["draft_rev"], None)
			with attempt(self, frappe.PermissionError):
				website_api.get_robots()
		frappe.set_user(DESIGNER)
		doc = frappe.get_doc("Studio Website", self.website)
		doc.robots_txt = "User-agent: *\nAllow: /"
		with attempt(self, frappe.PermissionError):
			doc.save()
		frappe.set_user(ADMIN)
		self.assertEqual(website_api.save_robots(saved["draft_rev"], "")["text"], "")

	def test_publications_from_before_redirects_still_work(self):
		pub = frappe.get_doc("Studio Publication", self.publish())
		manifest = engine.read_manifest(pub)
		self.assertEqual((manifest["redirects"], manifest["robots_txt"]), ({}, ""))
		info = {k: v for k, v in live_info().items() if k not in ("redirects", "robots_txt")}
		frappe.cache.set_value("studio:live", info, expires_in_sec=10)
		self.assertIsNone(self.go("/old-a"))
		self.assertEqual(serve("/about-us").status_code, 200)
		self.assertIn("Sitemap:", seo.robots_txt(info))
		json.dumps(manifest)
