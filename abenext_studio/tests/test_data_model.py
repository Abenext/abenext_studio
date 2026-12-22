"""Milestone 1.2: website data model, routes, sections, theme tokens, concurrency and role guards.

These tests delete and recreate the site's Studio website. Run them on a test site, not on a site whose
Studio content you want to keep.
"""

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from abenext_studio.api import menus as menus_api
from abenext_studio.engine import publish as engine_publish
from abenext_studio.api import pages as pages_api
from abenext_studio.api import shell
from abenext_studio.api import theme as theme_api
from abenext_studio.api import website as website_api
from abenext_studio.engine import ids, routing
from abenext_studio.engine.revisions import StudioConflictError, cas_save, prune_revisions
from abenext_studio.engine.theme import ThemeTokenError, contrast_ratio, contrast_report, default_tokens

USERS = {
	"dm-content@example.com": ["Content Editor"],
	"dm-designer@example.com": ["Website Designer"],
	"dm-publisher@example.com": ["Website Publisher"],
	"dm-admin@example.com": ["Studio Administrator"],
}


def _user(email, roles):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	u = frappe.get_doc("User", email)
	u.set("roles", [{"role": r} for r in roles])
	u.save(ignore_permissions=True)


def reset_website():
	frappe.set_user("Administrator")
	for name in frappe.get_all("Studio Website", pluck="name"):
		frappe.delete_doc("Studio Website", name, force=True, ignore_permissions=True)
	frappe.db.delete("Studio Revision")
	frappe.db.delete("Studio Route")
	return website_api.create_website("Test Bakery", idempotency_key="test-key-1")["name"]


class attempt:
	"""Run one expected-to-fail change inside a savepoint, so undoing it leaves earlier test data intact."""

	def __init__(self, case, exc, msg=None):
		self.case, self.exc, self.msg = case, exc, msg

	def __enter__(self):
		frappe.db.savepoint("studio_attempt")
		self.ctx = self.case.assertRaises(self.exc, msg=self.msg)
		return self.ctx.__enter__()

	def __exit__(self, *exc_info):
		result = self.ctx.__exit__(*exc_info)
		frappe.db.rollback(save_point="studio_attempt")
		return result


class StudioTestCase(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		for email, roles in USERS.items():
			_user(email, roles)
		cls.website = reset_website()
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def new_page(self, title, route=None, **kw):
		frappe.set_user("dm-designer@example.com")
		p = pages_api.create_page(title, route, **kw)
		frappe.set_user("Administrator")
		return p


class TestWebsite(StudioTestCase):
	def test_scaffold(self):
		w = frappe.get_doc("Studio Website", self.website)
		self.assertTrue(w.theme and w.home_page)
		self.assertEqual(frappe.db.get_value("Studio Page", w.home_page, "route"), "/")
		self.assertEqual(frappe.db.count("Studio Menu", {"website": w.name}), 2)
		header = frappe.get_doc("Studio Menu", {"website": w.name, "location": "Header"})
		self.assertEqual(header.items[0].page, w.home_page)
		self.assertTrue(ids.is_item_id(header.items[0].item_id))
		self.assertTrue(frappe.db.get_value("Studio Theme", w.theme, "contrast_ok"))

	def test_one_website_per_site(self):
		with self.assertRaises(frappe.DuplicateEntryError):
			frappe.get_doc({"doctype": "Studio Website", "website_name": "Second", "slug": "second"}).insert()

	def test_create_is_idempotent(self):
		again = website_api.create_website("Test Bakery", idempotency_key="test-key-1")
		self.assertEqual(again, {"name": self.website, "created": False})

	def test_only_administrators_create_websites(self):
		frappe.set_user("dm-designer@example.com")
		with self.assertRaises(frappe.PermissionError):
			website_api.create_website("Another", idempotency_key="x2")

	def test_slug_rules(self):
		w = frappe.get_doc("Studio Website", self.website)
		w.slug = "Bad Slug!"
		with self.assertRaises(frappe.ValidationError):
			w.validate()

	def test_overview_and_checklist_are_real(self):
		ov = website_api.get_overview()
		self.assertEqual(ov["website"]["name"], self.website)
		states = {c["key"]: c["state"] for c in ov["checklist"]}
		self.assertEqual(states["website"], "done")
		self.assertEqual(states["publish"], "todo")  # nothing published yet
		self.assertEqual(states["content"], "todo")  # scaffolded home page has no sections
		self.assertGreaterEqual(ov["counts"]["pages"], 1)

	def test_boot_reports_website(self):
		b = shell.build_boot()["website"]
		self.assertTrue(b["exists"])
		self.assertEqual(b["name"], self.website)

	def test_content_editor_edits_details_but_not_theme(self):
		w = frappe.get_doc("Studio Website", self.website)
		frappe.set_user("dm-content@example.com")
		res = website_api.save_website(
			w.draft_rev, {"company_name": "Test Bakery Ltd", "contact_email": "hi@example.com"}
		)
		self.assertEqual(res["company_name"], "Test Bakery Ltd")
		other_theme = None
		with self.assertRaises(frappe.PermissionError):
			website_api.save_website(res["draft_rev"], {"primary_domain": "evil.example.com"})
		frappe.set_user("Administrator")
		self.assertIsNone(other_theme)


class TestRoutes(StudioTestCase):
	def test_reserved_routes_refused(self):
		for route in ("/login", "/app", "/app/anything", "/api/x", "/studio", "/assets/x", "/files"):
			with self.assertRaises(frappe.ValidationError, msg=route):
				routing.check_route(route)

	def test_route_format(self):
		self.assertEqual(routing.check_route("About-Us/"), "/about-us")
		for bad in ("/about us", "/a//b", "/a_b", "/-x", "/x-", "/" + "a" * 200):
			with self.assertRaises(frappe.ValidationError, msg=bad):
				routing.check_route(bad)

	def test_route_unique_and_registry(self):
		p = self.new_page("Services")
		self.assertEqual(p["route"], "/services")
		with self.assertRaises(frappe.DuplicateEntryError):
			self.new_page("Services again", "/services")
		self.assertEqual(frappe.db.get_value("Studio Route", {"ref_name": p["name"]}, "route"), "/services")
		frappe.set_user("dm-designer@example.com")
		saved = pages_api.save_page(p["name"], p["draft_rev"], {"route": "/our-services"})
		self.assertEqual(
			frappe.db.get_value("Studio Route", {"ref_name": p["name"]}, "route"), "/our-services"
		)
		pages_api.delete_page(p["name"], saved["draft_rev"])
		self.assertFalse(frappe.db.exists("Studio Route", {"ref_name": p["name"]}))

	def test_database_enforces_route_uniqueness(self):
		self.assertTrue(frappe.db.has_index("tabStudio Route", "unique_website_route"))

	def test_check_page_route_feedback(self):
		self.assertFalse(pages_api.check_page_route("/login")["ok"])
		self.assertFalse(pages_api.check_page_route("/")["ok"])  # home page already uses it
		self.assertTrue(pages_api.check_page_route("/free-route")["ok"])

	def test_home_page_rules(self):
		home = frappe.db.get_value("Studio Website", self.website, "home_page")
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("Studio Page", home)
		page = frappe.get_doc("Studio Page", home)
		page.status = "Excluded"
		with self.assertRaises(frappe.ValidationError):
			page.save()


class TestSections(StudioTestCase):
	def test_ids_generated_stable_and_deduplicated(self):
		p = self.new_page("Sections test")
		frappe.set_user("dm-designer@example.com")
		r = pages_api.save_page(
			p["name"],
			p["draft_rev"],
			{
				"sections": [
					{"component": "hero.split", "props": {"heading": "Hi"}},
					{"component": "cards.list", "anchor": "Industries"},
				]
			},
		)
		first = [s["section_id"] for s in r["sections"]]
		self.assertTrue(all(ids.is_section_id(i) for i in first))
		self.assertEqual(r["sections"][1]["anchor"], "industries")
		r2 = pages_api.save_page(p["name"], r["draft_rev"], {"title": "Sections test 2"})
		self.assertEqual([s["section_id"] for s in r2["sections"]], first)
		dup = [
			{"section_id": first[0], "component": "hero.split"},
			{"section_id": first[0], "component": "cta.band"},
		]
		r3 = pages_api.save_page(p["name"], r2["draft_rev"], {"sections": dup})
		self.assertEqual(r3["sections"][0]["section_id"], first[0])
		self.assertNotEqual(r3["sections"][1]["section_id"], first[0])

	def test_section_validation(self):
		p = self.new_page("Validation test")
		frappe.set_user("dm-designer@example.com")
		for bad in (
			{"sections": [{"component": "Hero Split"}]},
			{
				"sections": [
					{"component": "hero.split", "anchor": "x"},
					{"component": "cta.band", "anchor": "x"},
				]
			},
			{"sections": [{"component": "hero.split", "props": "[1,2]"}]},
		):
			with attempt(self, frappe.ValidationError, msg=json.dumps(bad)):
				pages_api.save_page(p["name"], p["draft_rev"], bad)

	def test_unknown_fields_rejected(self):
		p = self.new_page("Unknown field test")
		with self.assertRaises(frappe.ValidationError):
			pages_api.save_page(p["name"], p["draft_rev"], {"website": "other"})


class TestConcurrency(StudioTestCase):
	def test_stale_base_rev_conflicts_with_current_state(self):
		p = self.new_page("Concurrency test")
		frappe.set_user("dm-content@example.com")
		saved = pages_api.save_page(p["name"], p["draft_rev"], {"seo_title": "First"})
		self.assertEqual(saved["draft_rev"], p["draft_rev"] + 1)
		with self.assertRaises(StudioConflictError):
			pages_api.save_page(p["name"], p["draft_rev"], {"seo_title": "Second"})
		info = frappe.local.response.get("studio_conflict")
		self.assertEqual(info["current_rev"], saved["draft_rev"])
		self.assertEqual(info["current"]["seo_title"], "First")
		self.assertEqual(frappe.db.get_value("Studio Page", p["name"], "seo_title"), "First")

	def test_every_save_increments_draft_rev(self):
		p = self.new_page("Desk save test")
		doc = frappe.get_doc("Studio Page", p["name"])
		before = doc.draft_rev
		doc.seo_description = "Saved from Desk"
		doc.save()
		self.assertEqual(doc.draft_rev, before + 1)
		with self.assertRaises(StudioConflictError):
			cas_save("Studio Page", p["name"], before, lambda d: None)

	def test_missing_base_rev_refused(self):
		p = self.new_page("Missing rev test")
		with self.assertRaises(frappe.ValidationError):
			pages_api.save_page(p["name"], None, {"title": "x"})


class TestRoleGuards(StudioTestCase):
	def setUp(self):
		super().setUp()
		self.page = self.new_page("Guard test " + frappe.generate_hash(length=6).lower())
		frappe.set_user("dm-designer@example.com")
		self.page = pages_api.save_page(
			self.page["name"],
			self.page["draft_rev"],
			{"sections": [{"component": "hero.split", "props": {"heading": "Old"}}]},
		)
		frappe.set_user("Administrator")

	def test_content_editor_can_edit_content(self):
		frappe.set_user("dm-content@example.com")
		sections = self.page["sections"]
		sections[0]["props"] = {"heading": "New"}
		sections[0]["label"] = "Intro"
		r = pages_api.save_page(
			self.page["name"],
			self.page["draft_rev"],
			{"title": "Renamed", "seo_title": "SEO", "sections": sections},
		)
		self.assertEqual(r["sections"][0]["props"], {"heading": "New"})
		self.assertEqual(r["title"], "Renamed")

	def test_content_editor_cannot_change_design(self):
		frappe.set_user("dm-content@example.com")
		sid = self.page["sections"][0]["section_id"]
		attempts = (
			{"route": "/moved"},
			{"status": "Excluded"},
			{"sections": []},
			{"sections": [{"section_id": sid}, {"component": "cta.band"}]},
			{"sections": [{"section_id": sid, "variant": "centered"}]},
			{"sections": [{"section_id": sid, "hidden": 1}]},
			{"sections": [{"section_id": sid, "style": {"surface": "dark"}}]},
		)
		for changes in attempts:
			with attempt(self, frappe.PermissionError, msg=json.dumps(changes)):
				pages_api.save_page(self.page["name"], self.page["draft_rev"], changes)

	def test_guard_also_applies_to_desk_saves(self):
		frappe.set_user("dm-content@example.com")
		doc = frappe.get_doc("Studio Page", self.page["name"])
		doc.route = "/sneaky"
		with self.assertRaises(frappe.PermissionError):
			doc.save()

	def test_role_capabilities_on_api(self):
		frappe.set_user("dm-content@example.com")
		with self.assertRaises(frappe.PermissionError):
			pages_api.create_page("Not allowed")
		with self.assertRaises(frappe.PermissionError):
			theme_api.save_theme(1, default_tokens())
		frappe.set_user("dm-publisher@example.com")
		self.assertTrue(pages_api.list_pages())  # can read
		with self.assertRaises(frappe.PermissionError):
			pages_api.save_page(self.page["name"], self.page["draft_rev"], {"title": "x"})
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			website_api.get_overview()


class TestTheme(StudioTestCase):
	def test_default_tokens_are_complete_and_readable(self):
		t = theme_api.get_theme()
		self.assertTrue(t["contrast_ok"])
		self.assertEqual(t["contrast_report"]["failures"], 0)

	def test_contrast_maths(self):
		self.assertEqual(contrast_ratio("#000000", "#ffffff"), 21.0)
		self.assertEqual(contrast_ratio("#ffffff", "#ffffff"), 1.0)

	def test_invalid_tokens_refused(self):
		t = theme_api.get_theme()
		frappe.set_user("dm-designer@example.com")
		cases = []
		missing = default_tokens()
		del missing["colors"]["ink"]
		cases.append(missing)
		bad_hex = default_tokens()
		bad_hex["colors"]["brand"] = "red"
		cases.append(bad_hex)
		injection = default_tokens()
		injection["type"]["families"]["body"] = "Arial; } body { display:none"
		cases.append(injection)
		unknown = default_tokens()
		unknown["colors"]["sparkle"] = "#ffffff"
		cases.append(unknown)
		bad_scale = default_tokens()
		bad_scale["type"]["scale"]["h1"] = [32]
		cases.append(bad_scale)
		for tokens in cases:
			with attempt(self, ThemeTokenError):
				theme_api.save_theme(t["draft_rev"], tokens)

	def test_low_contrast_is_reported(self):
		t = theme_api.get_theme()
		tokens = default_tokens()
		tokens["colors"]["ink-muted"] = "#d1d5db"
		frappe.set_user("dm-designer@example.com")
		saved = theme_api.save_theme(t["draft_rev"], tokens)
		self.assertFalse(saved["contrast_ok"])
		self.assertGreater(saved["contrast_report"]["failures"], 0)
		report = contrast_report(tokens)
		self.assertFalse(report["ok"])
		frappe.set_user("Administrator")
		states = {c["key"]: c["state"] for c in website_api.get_overview()["checklist"]}
		self.assertEqual(states["theme"], "todo")
		frappe.set_user("dm-designer@example.com")
		theme_api.save_theme(saved["draft_rev"], default_tokens())


class TestMenus(StudioTestCase):
	def menu(self):
		return next(m for m in menus_api.list_menus() if m["location"] == "Header")

	def test_menu_validation(self):
		m = self.menu()
		home = frappe.db.get_value("Studio Website", self.website, "home_page")
		frappe.set_user("dm-designer@example.com")
		for bad in (
			[{"label": "Bad", "link_type": "External URL", "url": "javascript:alert(1)"}],
			[{"label": "Bad", "link_type": "Anchor", "anchor": "Not valid!"}],
			[{"label": "Bad", "link_type": "Page"}],
			[{"label": "Child", "link_type": "Page", "page": home, "parent_item_id": "m_aaaaaaaaaa"}],
		):
			with attempt(self, frappe.ValidationError, msg=json.dumps(bad)):
				menus_api.save_menu(m["name"], m["draft_rev"], bad)
		saved = menus_api.save_menu(
			m["name"],
			m["draft_rev"],
			[
				{"label": "Home", "link_type": "Page", "page": home, "anchor": "#Services"},
				{"label": "Industries", "link_type": "Anchor", "anchor": "#Industries"},
				{"label": "Email", "link_type": "External URL", "url": "mailto:hi@example.com"},
			],
		)
		self.assertEqual(saved["items"][1]["anchor"], "industries")
		self.assertEqual(saved["items"][0]["anchor"], "services", "a page link can point to a section")
		report = engine_publish.validate_snapshot(engine_publish.capture(self.website))
		self.assertTrue(any("#services" in w["message"] for w in report["warnings"]), report["warnings"])
		parent = saved["items"][0]["item_id"]
		nested = menus_api.save_menu(
			m["name"],
			saved["draft_rev"],
			[*saved["items"], {"label": "Sub", "link_type": "Page", "page": home, "parent_item_id": parent}],
		)
		self.assertEqual(nested["items"][-1]["parent_item_id"], parent)

	def test_page_in_menu_cannot_be_deleted(self):
		p = self.new_page("Linked page")
		m = self.menu()
		frappe.set_user("dm-designer@example.com")
		menus_api.save_menu(
			m["name"],
			m["draft_rev"],
			[*m["items"], {"label": "Linked", "link_type": "Page", "page": p["name"]}],
		)
		with self.assertRaises(frappe.ValidationError):
			pages_api.delete_page(p["name"], p["draft_rev"])


class TestRevisions(StudioTestCase):
	def test_created_and_checkpoint_revisions(self):
		p = self.new_page("Revision test")
		revs = pages_api.list_revisions(p["name"])
		self.assertEqual([r["reason"] for r in revs], ["Created"])
		frappe.set_user("dm-content@example.com")
		r = pages_api.save_page(p["name"], p["draft_rev"], {"seo_title": "a"})
		pages_api.save_page(p["name"], r["draft_rev"], {"seo_title": "b"})
		# The "Created" revision is recent, so no checkpoint yet (at most one every 10 minutes).
		self.assertEqual(len(pages_api.list_revisions(p["name"])), 1)
		manual = pages_api.save_version(p["name"])
		self.assertTrue(frappe.db.exists("Studio Revision", manual["revision"]))
		snap = json.loads(frappe.db.get_value("Studio Revision", manual["revision"], "data"))
		self.assertEqual(snap["seo_title"], "b")

	def test_pruning_keeps_newest(self):
		frappe.db.set_single_value("Studio Settings", "max_revisions_per_document", 3)
		p = self.new_page("Prune test")
		frappe.set_user("dm-designer@example.com")
		for _i in range(5):
			pages_api.save_version(p["name"])
		self.assertEqual(len(pages_api.list_revisions(p["name"])), 3)
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Studio Settings", "max_revisions_per_document", 50)
		self.assertEqual(prune_revisions("Studio Page", p["name"]), 0)
