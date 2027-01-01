"""Templates from the 50-theme design batch: Verdict, Dentara, Ledger, Nocturne and Crumb (R110).

Destructive like the other Studio suites: run on a test site.
"""

import os
import re

import frappe

from abenext_studio.engine import packages, start, template_preview
from abenext_studio.engine import publish as engine
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_templates import drop_website

TEMPLATES = ("verdict", "dentara", "ledger", "nocturne", "crumb")


class TestThemeBatch1(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._dev = frappe.conf.developer_mode
		frappe.conf.developer_mode = 1

	@classmethod
	def tearDownClass(cls):
		frappe.conf.developer_mode = cls._dev
		drop_website()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def test_every_page_draws_without_problems(self):
		for template in TEMPLATES:
			pkg = packages.load(template)
			for key in pkg["pages"]:
				with self.subTest(template=template, page=key):
					page = template_preview.render(pkg, key)
					self.assertEqual(page.problems, [])
					self.assertNotIn('class="stu-unavailable"', page.html)
					self.assertEqual(len(re.findall(r"<h1[ >]", page.html)), 1)
					self.assertNotRegex(page.html, r"<[^>]+\sstyle=")

	def test_every_page_says_it_is_a_sample(self):
		for template in TEMPLATES:
			pkg = packages.load(template)
			for key in pkg["pages"]:
				with self.subTest(template=template, page=key):
					self.assertIn("This is sample content", template_preview.render(pkg, key).html)

	def test_contact_details_cannot_reach_anyone(self):
		for template in TEMPLATES:
			with self.subTest(template):
				site = packages.load(template)["website"]
				self.assertTrue(site["contact_email"].endswith(".example"))
				self.assertRegex(site["contact_phone"], r"^\+1 555 01\d\d$")
				self.assertTrue(all(s["url"].startswith("https://example.com/") for s in site["social_links"]))

	def test_every_picture_is_used_and_described(self):
		for template in TEMPLATES:
			with self.subTest(template):
				pkg = packages.load(template)
				files = set(os.listdir(os.path.join(pkg["folder"], "media")))
				self.assertEqual(files, packages.media_files(pkg))
				self.assertEqual(files, set(pkg["media"]))
				self.assertTrue(all(m["alt"] for m in pkg["media"].values()))

	def test_looks_differ(self):
		seen = set()
		for template in packages.package_dirs():
			theme = packages.load(template)["theme"]
			look = (theme["colors"]["brand"], theme["type"]["families"]["heading"])
			self.assertNotIn(look, seen, template)
			seen.add(look)

	def test_a_real_business_replaces_the_sample_one(self):
		for template in TEMPLATES:
			with self.subTest(template):
				pkg = packages.load(template)
				sample = pkg["website"]["company_name"]
				out = start.personalise(pkg, {"business": {"name": "Crescent Example Co", "email": "a@b.example"}})
				for key in out["pages"]:
					html = template_preview.render(out, key).html
					self.assertNotIn(sample, html, key)
					self.assertIn("Crescent Example Co", html, key)

	def test_every_template_installs(self):
		for template in TEMPLATES:
			with self.subTest(template):
				drop_website()
				made = packages.create_website(template)
				report = engine.validate_snapshot(engine.capture(made["website"]))
				self.assertEqual(report["errors"], [], report["errors"][:3])
				self.assertTrue(any("example content" in w["message"] for w in report["warnings"]))
