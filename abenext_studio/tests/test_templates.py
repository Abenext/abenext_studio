"""Milestone 1.6: declarative template packages and the Elevate package (neutral sample content).

Destructive like the other Studio suites: run on a test site.
"""

import json
import os
import re
from unittest.mock import patch

import frappe

from abenext_studio.api import templates as templates_api
from abenext_studio.engine import content, packages
from abenext_studio.engine import publish as engine
from abenext_studio.engine.render import render_page
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website

LEAK = re.compile(r"abenext|\babx[-_]|design\s?360|threads\s?co|ventureforce|\bvfg\b|erpnext|fbr\b", re.I)


def drop_website():
	frappe.set_user("Administrator")
	frappe.flags.studio_deleting_website = True
	try:
		for name in frappe.get_all("Studio Website", pluck="name"):
			frappe.delete_doc("Studio Website", name, force=True, ignore_permissions=True)
	finally:
		frappe.flags.studio_deleting_website = False
	for ct in content.installed():
		frappe.db.delete(ct["doctype"])
	frappe.db.delete("Studio Revision")
	frappe.db.delete("Studio Route")
	frappe.db.delete("Studio Template Installation")
	frappe.db.commit()


class TestTemplates(StudioTestCase):
	@classmethod
	def tearDownClass(cls):
		frappe.conf.developer_mode = cls._dev
		drop_website()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._dev = frappe.conf.developer_mode
		frappe.conf.developer_mode = 1

	def test_templates_are_valid_and_neutral(self):
		for template in ("elevate", "canvas", "forge", "stitch", "verdict", "dentara", "ledger", "nocturne", "crumb"):
			with self.subTest(template):
				self.assert_neutral(template)

	def assert_neutral(self, template):
		pkg = packages.load(template)
		report = packages.check(pkg)
		self.assertEqual(report["errors"], [], report)
		self.assertEqual(report["missing"], [], report)
		for root, _d, files in os.walk(pkg["folder"]):
			for name in files:
				if name == "LICENCE.md" or name.endswith(".webp"):
					continue
				with open(os.path.join(root, name), encoding="utf-8") as f:
					text = f.read()
				if name == "manifest.json":  # the template's author and licence name its publisher
					data = json.loads(text)
					data.pop("author", None)
					data.pop("format", None)
					text = json.dumps(data)
				text = text.replace("/assets/abenext_studio/images/placeholders/", "")  # engine placeholders
				self.assertIsNone(LEAK.search(text), f"{name} must not contain company-specific text")
		for key, records in pkg["content"].items():
			self.assertTrue(records, key)

	def test_concepts_install_only_in_developer_mode_and_only_without_a_website(self):
		frappe.conf.developer_mode = 0
		try:
			ready = {t["id"] for t in templates_api.list_templates()["templates"] if t["installable"]}
			self.assertTrue({"elevate", "canvas", "forge"} <= ready, "approved by the owner for customers' sites")
			concept = packages.load("elevate")
			concept["manifest"]["status"] = "concept"
			self.assertFalse(packages.summary(concept)["installable"])
			with patch.object(packages, "load", return_value=concept), self.assertRaisesRegex(packages.PackageError, "concept"):
				packages.create_website("elevate", idempotency_key="concept")
		finally:
			frappe.conf.developer_mode = 1
		with self.assertRaises(packages.PackageError):
			packages.create_website("elevate", idempotency_key="second-site")  # a website exists
		frappe.set_user("dm-designer@example.com")
		with self.assertRaises(frappe.PermissionError):
			templates_api.create_website_from_template("elevate")

	def test_create_website_from_elevate(self):
		drop_website()
		result = packages.create_website("elevate")
		self.assertEqual(result["status"], "Installed")
		again = packages.create_website("elevate")
		self.assertFalse(again["created"], "the same installation key returns the first result")
		w = frappe.get_doc("Studio Website", result["website"])
		self.assertEqual(w.company_name, "Brightline Systems")
		pages = {
			p.route: p
			for p in frappe.get_all(
				"Studio Page", fields=["name", "route", "page_type", "content_type", "origin_id"]
			)
		}
		plan = packages.plan_routes(packages.load("elevate"))
		work = plan["work-detail"]["route"]
		self.assertEqual(set(pages), {r["route"] for r in plan.values()})
		self.assertEqual(plan["work"]["route"].rstrip("/") + "/{slug}", work, "a moved listing keeps its detail pages below it")
		self.assertEqual(pages[work].page_type, "Collection detail")
		self.assertEqual(pages["/"].origin_id, "elevate:home")
		home = frappe.get_doc("Studio Page", w.home_page)
		self.assertEqual(home.sections[0].origin_id, "elevate:home:header")
		header = frappe.get_doc("Studio Menu", {"website": w.name, "location": "Header"})
		parents = [i for i in header.items if not i.parent_item_id]
		children = [i for i in header.items if i.parent_item_id]
		self.assertEqual(parents[0].label, "Services")
		self.assertTrue(children and all(c.icon for c in children))
		for ct in ("Studio Service", "Studio Industry", "Studio Case Study"):
			rows = frappe.get_all(ct, fields=["is_sample", "studio_status"])
			self.assertTrue(rows and all(r.is_sample for r in rows), ct)
		study = frappe.get_all("Studio Case Study", fields=["industry"], limit=1)[0]
		self.assertTrue(
			frappe.db.exists("Studio Industry", study.industry), "links between collections resolve"
		)
		tokens = json.loads(frappe.db.get_value("Studio Theme", w.theme, "tokens"))
		self.assertEqual(tokens["colors"]["action"], "#4338ca")

		html = render_page(home).html
		for text in (
			"Brightline Systems",
			"Implementation",
			"A clear path from first call to launch",
			"stu-c-nav-header-mega",
			"stu-c-hero-product-stage",
			"stu-c-features-service-grid",
			"stu-c-showcase-app-demo-tabs",
			"Help from people who already know your system.",
		):
			self.assertIn(text, html)
		self.assertNotIn("across finance, stock and people", html, "the highlighted service isn't repeated")
		self.assertNotIn("placeholders/landscape.svg", html, "the product hero replaced the placeholder")
		report = engine.validate_snapshot(engine.capture(w.name))
		self.assertEqual(report["errors"], [], "example content doesn't block publishing")
		self.assertTrue(any("example content" in w["message"] for w in report["warnings"]), "but it is pointed out")

	def test_a_failed_installation_is_undone(self):
		drop_website()
		original = packages._install

		def broken(pkg, log):
			original_step = log.step

			def step(name):
				if name == "menus":
					raise RuntimeError("disk full")
				original_step(name)

			log.step = step
			return original(pkg, log)

		packages._install = broken
		try:
			with self.assertRaises(packages.PackageError):
				packages.create_website("elevate")
		finally:
			packages._install = original
		self.assertFalse(frappe.db.get_value("Studio Website", {}, "name"))
		self.assertFalse(frappe.get_all("Studio Page"))
		inst = frappe.get_all("Studio Template Installation", fields=["status", "error"])[0]
		self.assertEqual(inst.status, "Failed")
		self.assertIn("disk full", inst.error)
		retry = packages.create_website("elevate")
		self.assertEqual(retry["status"], "Installed", "the same key can be retried")

	def test_taken_routes_move_with_their_detail_pages(self):
		from unittest.mock import patch

		from abenext_studio.engine import routing

		pkg = packages.load("elevate")
		taken = {"/work": "another_app", "/our-work": "another_app"}
		with patch.object(routing, "reserved_owner", lambda r: taken.get("/" + r.strip("/").split("/")[0])):
			plan = packages.plan_routes(pkg)
		self.assertEqual((plan["work"]["route"], plan["work-detail"]["route"]), ("/work-2", "/work-2/{slug}"))
		self.assertIn("another_app", plan["work"]["reason"])
		self.assertEqual(plan["contact"]["route"], plan["contact"]["wanted"], "free routes stay as they are")
		self.assertEqual(plan["home"]["route"], "/")

	def test_template_detail_api(self):
		from abenext_studio.api import templates as templates_api

		info = templates_api.get_template("elevate")
		self.assertEqual(info["id"], "elevate")
		self.assertEqual(set(info["route_plan"]), {"home", "work", "work-detail", "service-detail", "contact"})
		self.assertTrue(all(c["have"] for c in info["components"]), info["components"])
		self.assertEqual(info["collection_labels"]["studio.case-study"], "Case Study")
		self.assertIn("installations", info)
		with self.assertRaises(frappe.DoesNotExistError):
			templates_api.get_template("no-such-template")



def _site_package(folder, alt="A test picture", ref="pics/one.png"):
	"""A small site-data package: one page, one industry record with a picture from the package's media."""
	import io

	from PIL import Image

	os.makedirs(os.path.join(folder, "pages"))
	os.makedirs(os.path.join(folder, "content"))
	os.makedirs(os.path.join(folder, "media", "pics"))
	buf = io.BytesIO()
	Image.new("RGB", (64, 48), (200, 20, 80)).save(buf, "PNG")
	with open(os.path.join(folder, "media", "pics", "one.png"), "wb") as f:
		f.write(buf.getvalue())

	def write(path, data):
		with open(os.path.join(folder, path), "w") as f:
			json.dump(data, f)

	write("manifest.json", {
		"format": "abenext-studio-template", "format_version": 1, "kind": "site", "id": "test-site", "name": "Test site",
		"version": "1.0.0", "summary": "Test", "status": "production", "engine": ">=1.0.0 <2.0.0",
		"requires": {"components": {"collection.cards": "^1.1.0", "nav.header-mega": "^1.0.0"}, "presets": {},
			"content_types": ["studio.industry"]},
		"pages": ["home"],
	})  # fmt: skip
	write("theme.json", {"theme_name": "Test"})
	write("website.json", {"website_name": "Test site", "company_name": "Test site"})
	write("menus.json", {"Header": [{"label": "Pricing", "url": "/pricing"}], "Footer": []})
	write("media.json", {ref: {"alt": alt, "title": "One"}} if alt is not None else {})
	write("pages/home.json", {"key": "home", "title": "Home", "route": "/", "status": "Included", "sections": [
		{"key": "header", "component": "nav.header-mega", "variant": "split",
			"props": {"brand_text": "Test", "logo": {"asset": f"media:{ref}", "alt": "Test"}}},
		{"key": "cards", "component": "collection.cards", "variant": "photo", "props": {"collection": "studio.industry"}},
	]})  # fmt: skip
	write("content/studio.industry.json", [
		{"title": "Bakeries", "slug": "bakeries", "studio_status": "Approved", "values": {"icon": "layers", "image": f"media:{ref}"}}
	])  # fmt: skip


class TestSitePackages(StudioTestCase):
	@classmethod
	def tearDownClass(cls):
		drop_website()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		super().setUp()
		import tempfile

		self.tmp = tempfile.mkdtemp()
		drop_website()

	def tearDown(self):
		import shutil

		shutil.rmtree(self.tmp, ignore_errors=True)
		super().tearDown()

	def test_site_package_brings_media_and_real_content(self):
		folder = os.path.join(self.tmp, "site")
		_site_package(folder)
		self.assertNotIn("test-site", [t["id"] for t in packages.list_packages()], "site data isn't a template")
		result = packages.create_website_from_folder(folder)
		self.assertEqual(result["status"], "Installed")
		rec = frappe.get_all("Studio Industry", filters={"slug": "bakeries"}, fields=["image", "is_sample"])[0]
		self.assertEqual(rec.is_sample, 0, "site data is real content, not samples")
		asset = frappe.get_doc("Studio Asset", rec.image)
		self.assertEqual((asset.alt, asset.website), ("A test picture", result["website"]))
		home = frappe.get_doc("Studio Page", frappe.db.get_value("Studio Website", result["website"], "home_page"))
		self.assertEqual(json.loads(home.sections[0].props)["logo"]["asset"], rec.image, "props get the imported asset")
		menu = frappe.get_doc("Studio Menu", {"website": result["website"], "location": "Header"})
		self.assertEqual(menu.items[0].url, "/pricing", "a path on this site is a valid menu link")

	def test_site_package_theme_menu_headings_and_new_sections(self):
		folder = os.path.join(self.tmp, "site2")
		_site_package(folder)

		def rw(path, change):
			full = os.path.join(folder, path)
			with open(full) as f:
				data = json.load(f)
			change(data)
			with open(full, "w") as f:
				json.dump(data, f)

		rw("theme.json", lambda t: t.update({"space": {"container": 1328}, "type": {"scale": {"h4": [17, 17]}}}))
		rw("website.json", lambda w: w.update({"title_suffix": " | Test", "organization_logo": "media:pics/one.png"}))
		rw("menus.json", lambda m: m.update({"Header": [{"label": "Services", "heading": True, "children": [
			{"label": "Build", "heading": True}, {"label": "Pricing", "url": "/pricing"}]}]}))  # fmt: skip
		def pages(man):
			man["requires"]["components"].update({"hero.page": "^1.0.0", "cards.icon-grid": "^1.0.0", "content.faq": "^1.0.0", "nav.header-mega": "^1.1.0"})
		rw("manifest.json", pages)
		rw("pages/home.json", lambda pg: pg["sections"].extend([
			{"key": "head", "component": "hero.page", "variant": "plain", "props": {"heading": "Welcome", "schema_type": "Service", "lead": "Hello."}},
			{"key": "grid", "component": "cards.icon-grid", "variant": "product", "props": {"groups": [{"items": [
				{"title": "One", "badge": "Available", "badge_tone": "live", "target": {"type": "url", "url": "/contact?interest=support"}}]}]}},
			{"key": "faq", "component": "content.faq", "variant": "narrow", "props": {"questions": [{"question": "Why?", "answer": "Because \"quotes\" & <tags>."}]}},
		]))  # fmt: skip
		result = packages.create_website_from_folder(folder)
		tokens = json.loads(frappe.db.get_value("Studio Theme", frappe.db.get_value("Studio Website", result["website"], "theme"), "tokens"))
		self.assertEqual(tokens["space"]["container"], 1328, "package themes can set the container width")
		self.assertEqual(tokens["type"]["scale"]["h4"], [17, 17], "package themes can set the type scale")
		menu = frappe.get_doc("Studio Menu", {"website": result["website"], "location": "Header"})
		self.assertEqual([i.link_type for i in menu.items], ["Heading", "Heading", "External URL"])
		self.assertTrue(all(not i.page for i in menu.items if i.link_type == "Heading"), "a heading has no link")
		home = frappe.db.get_value("Studio Website", result["website"], "home_page")
		html = render_page(frappe.get_doc("Studio Page", home)).html
		self.assertIn('stu-c-nav-header-mega__group', html, "a heading sub-item renders as a group label")
		self.assertIn('href="/contact?interest=support"', html)
		self.assertIn('"@type": "FAQPage"', html)
		self.assertNotIn("<tags>", html, "FAQ data is escaped")
		self.assertIn('"@type": "Service"', html)
		w = frappe.db.get_value("Studio Website", result["website"], ["title_suffix", "organization_logo"], as_dict=True)
		self.assertEqual(w.title_suffix, " | Test")
		self.assertTrue(frappe.db.exists("Studio Asset", w.organization_logo), "the package logo became a media library asset")

	def test_package_organization_logo_must_be_a_package_picture(self):
		folder = os.path.join(self.tmp, "site3")
		_site_package(folder)
		with open(os.path.join(folder, "website.json"), "w") as f:
			json.dump({"website_name": "Test site", "organization_logo": "https://elsewhere.example/logo.png"}, f)
		report = packages.check(packages.load_folder(folder))
		self.assertTrue(any("organization_logo" in e for e in report["errors"]))

	def test_theme_details_are_optional_and_checked(self):
		from abenext_studio.engine.render import theme_css
		from abenext_studio.engine.theme import collect_errors, default_tokens

		tokens = default_tokens()
		self.assertEqual(collect_errors(tokens), [], "themes without details stay valid")
		self.assertNotIn("--stu-eyebrow-dash", theme_css(tokens))
		tokens["details"] = {"eyebrow": "dash"}
		self.assertEqual(collect_errors(tokens), [])
		self.assertIn("--stu-eyebrow-dash:28px", theme_css(tokens))
		tokens["details"] = {"eyebrow": "sparkle"}
		self.assertTrue(any("details.eyebrow" in e for e in collect_errors(tokens)))
		tokens["details"] = {"shadow_glow": "on"}
		self.assertTrue(any("details may only contain" in e for e in collect_errors(tokens)))

	def test_media_references_are_checked(self):
		for alt, ref, expect in ((None, "pics/one.png", "alt text"), ("x", "../../etc/passwd.png", "isn't a picture"), ("x", "pics/missing.png", "missing")):
			folder = os.path.join(self.tmp, f"p{len(expect)}")
			_site_package(folder, alt=alt, ref=ref)
			errors = packages.check(packages.load_folder(folder))["errors"]
			self.assertTrue(any(expect in e for e in errors), (ref, errors))

	def test_menu_links_stay_on_safe_targets(self):
		from abenext_studio.engine.sanitize import is_safe_url

		for good in ("/pricing", "/login#top", "https://example.com/a", "/pricing#abenext_ai", "/contact?interest=support",
				"/contact?interest=abenext-ai&from=home#form"):  # fmt: skip
			self.assertTrue(is_safe_url(good), good)
		for bad in ("//evil.example", "javascript:alert(1)", "/a b", "/\\\\evil", "/contact?x=<b>", "/contact?x=a/b",
				"/contact?x='a'", "/contact?=a", "/contact?x=a b"):  # fmt: skip
			self.assertFalse(is_safe_url(bad), bad)

	def test_collections_outlive_their_website(self):
		website = reset_website()
		content.install_standard(["studio.industry"])
		frappe.db.set_value("Studio Content Type", "studio.industry", "website", website)
		drop_website()
		frappe.db.delete("Studio Content Field", {"parent": "studio.industry", "fieldname": "icon"})
		frappe.clear_document_cache("Studio Content Type", "studio.industry")
		self.assertIn("studio.industry", content.install_standard(["studio.industry"]), "re-adds the field without failing")
		self.assertIsNone(frappe.db.get_value("Studio Content Type", "studio.industry", "website"))
