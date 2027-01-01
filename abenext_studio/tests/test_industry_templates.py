"""The industry templates from the approved design batch (R110): every one draws, installs, can be edited and goes live.

Destructive like the other Studio suites: run on a test site. Templates in OWN_SUITES are tested elsewhere; a new folder in
packages/ is tested here by itself.
"""

import json
import os
import re

import frappe

from abenext_studio.engine import packages, start, template_preview
from abenext_studio.engine import publish as engine
from abenext_studio.engine.theme import contrast_report
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_templates import LEAK, drop_website

OWN_SUITES = {"elevate", "canvas", "forge", "stitch"}
MAX_PICTURE = 200 * 1024
MAX_PACKAGE = 900 * 1024


def templates() -> list[str]:
	return sorted(set(packages.package_dirs()) - OWN_SUITES)


class TestIndustryTemplates(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._dev = frappe.conf.developer_mode
		frappe.conf.developer_mode = 1  # concepts install on development sites only

	@classmethod
	def tearDownClass(cls):
		frappe.conf.developer_mode = cls._dev
		drop_website()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def each(self):
		return [(template, packages.load(template)) for template in templates()]

	def test_valid_neutral_and_listed(self):
		for template, pkg in self.each():
			with self.subTest(template):
				report = packages.check(pkg)
				self.assertEqual((report["errors"], report["missing"]), ([], []))
				self.assertEqual(pkg["manifest"]["id"], template)
				self.assertIn(pkg["manifest"]["status"], ("concept", "production"))
				self.assertEqual(contrast_report(packages.theme_tokens(pkg))["failures"], 0)
				self.assertTrue(os.path.isfile(os.path.join(pkg["folder"], packages.THUMBNAIL)))
				text = json.dumps([pkg[k] for k in ("theme", "website", "menus", "pages", "content", "media")])
				self.assertIsNone(LEAK.search(text))

	def test_every_page_draws_without_problems(self):
		for template, pkg in self.each():
			with self.subTest(template):
				self.assertIn("contact", pkg["pages"])
				for key in pkg["pages"]:
					page = template_preview.render(pkg, key)
					self.assertEqual(page.problems, [], key)
					self.assertNotIn('class="stu-unavailable"', page.html, key)
					self.assertEqual(len(re.findall(r"<h1[ >]", page.html)), 1, key)
					self.assertNotRegex(page.html, r"<[^>]+\sstyle=", key)
					self.assertIn("This is sample content", page.html, key)

	def test_contact_details_cannot_reach_anyone(self):
		for template, pkg in self.each():
			with self.subTest(template):
				site = pkg["website"]
				self.assertTrue(site["contact_email"].endswith(".example"))
				self.assertRegex(site["contact_phone"], r"^\+1 555 01\d\d$")
				self.assertTrue(all(s["url"].startswith("https://example.com/") for s in site["social_links"]))

	def test_pictures_are_used_described_and_light(self):
		for template, pkg in self.each():
			with self.subTest(template):
				folder = os.path.join(pkg["folder"], "media")
				files = set(os.listdir(folder))
				self.assertEqual(files, packages.media_files(pkg))
				self.assertEqual(files, set(pkg["media"]))
				self.assertTrue(all(m["alt"] for m in pkg["media"].values()))
				sizes = [os.path.getsize(os.path.join(folder, f)) for f in files]
				self.assertLess(max(sizes), MAX_PICTURE)
				self.assertLess(sum(sizes), MAX_PACKAGE)

	def test_looks_and_names_differ(self):
		looks, names = {}, {}
		for template in packages.package_dirs():
			pkg = packages.load(template)
			look = (pkg["theme"]["colors"]["brand"], pkg["theme"]["type"]["families"]["heading"])
			self.assertNotIn(look, looks, template)
			self.assertNotIn(pkg["website"]["company_name"], names, template)
			looks[look] = names[pkg["website"]["company_name"]] = template

	def test_a_real_business_and_every_choice_of_parts(self):
		business = {"name": "Crescent Example Co", "email": "a@b.example"}
		for template, pkg in self.each():
			with self.subTest(template):
				keys = [p["key"] for p in pkg["manifest"]["parts"]]
				for off in ([], *[[k] for k in keys], keys):
					out = start.personalise(pkg, {"business": business, "parts": {"off": off}})
					self.assertEqual(packages.check(out)["errors"], [], off)
					for key in out["pages"] if off in ([], keys) else []:
						html = template_preview.render(out, key).html
						self.assertNotIn(pkg["website"]["company_name"], html, key)
						self.assertIn(business["name"], html, key)

	def test_concepts_wait_for_their_release(self):
		"""A concept can't be installed on a customer's site; releasing it (status production) is all it takes."""
		frappe.conf.developer_mode = 0
		try:
			for template, pkg in self.each():
				with self.subTest(template):
					self.assertEqual(packages.summary(pkg)["installable"], pkg["manifest"]["status"] == "production")
					released = {**pkg, "manifest": {**pkg["manifest"], "status": "production"}}
					self.assertTrue(packages.summary(released)["installable"])
		finally:
			frappe.conf.developer_mode = 1

	def test_installs_can_be_edited_and_goes_live(self):
		for template, pkg in self.each():
			with self.subTest(template):
				drop_website()
				made = packages.create_website(template)
				page = frappe.get_doc("Studio Page", {"origin_id": f"{template}:home"})
				row = next(s for s in page.sections if s.component.startswith("hero."))
				row.props = json.dumps({**json.loads(row.props), "heading": "A heading of our own"})
				page.save()
				report = engine.validate_snapshot(engine.capture(made["website"]))
				self.assertEqual(report["errors"], [], report["errors"][:3])
				live = engine.publish(made["website"])
				self.assertEqual(frappe.db.get_value("Studio Publication", live, "status"), "Live")
