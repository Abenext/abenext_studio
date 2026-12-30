"""The Forge template and its sections: drawing hero, capabilities table, close-up and picture rows (R87).

Destructive like the other Studio suites: run on a test site.
"""

import json
import re

import frappe

from abenext_studio.engine import packages, start, template_preview
from abenext_studio.engine import publish as engine
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_templates import drop_website


class TestForge(StudioTestCase):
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
		pkg = packages.load("forge")
		for key in pkg["pages"]:
			page = template_preview.render(pkg, key)
			self.assertEqual(page.problems, [], key)
			self.assertEqual(len(re.findall(r"<h1[ >]", page.html)), 1, key)
			self.assertNotRegex(page.html, r"<[^>]+\sstyle=", key)

	def test_the_capabilities_are_a_real_table(self):
		html = template_preview.render(packages.load("forge"), "capabilities").html
		table = html[html.index("<table") : html.index("</table>")]
		self.assertEqual((table.count('scope="col"'), table.count('scope="row"'), table.count("<td")), (4, 4, 12))
		self.assertIn('aria-labelledby="', table)

	def test_points_sit_where_they_were_put(self):
		pkg = packages.load("forge")
		section = next(s for s in pkg["pages"]["home"]["sections"] if s["key"] == "close-up")
		section["props"]["points"] = [{"title": "Corner", "x": 0, "y": 0}, {"title": "Middle"}, {"title": "End", "x": 100, "y": 100}]
		html = template_preview.render(pkg).html
		dots = re.findall(r'__dot" cx="([\d.]+)" cy="([\d.]+)"', html)
		self.assertEqual([(float(x), float(y)) for x, y in dots], [(0, 0), (700, 500), (1400, 1000)])

	def test_a_real_business_never_gets_the_sample_figures(self):
		pkg = packages.load("forge")
		sample = template_preview.render(pkg).html
		out = start.personalise(pkg, {"business": {"name": "Crescent Castings", "email": "a@b.example"}})
		mine = template_preview.render(out).html + template_preview.render(out, "capabilities").html
		for figure in ["30 years", "4 weeks", *pkg["manifest"]["sample"]["placeholders"]]:
			self.assertTrue(figure in sample, figure)
			self.assertFalse(figure in mine, figure)
		self.assertTrue("Add your tolerance" in mine)

	def test_a_wrong_placeholder_is_refused(self):
		pkg = packages.load("forge")
		pkg["manifest"]["sample"]["placeholders"] = {"250 kg": ""}
		self.assertTrue(any("placeholders" in e for e in packages.check(pkg)["errors"]))

	def test_installs_and_only_sample_records_are_flagged(self):
		drop_website()
		made = packages.create_website("forge")
		report = engine.validate_snapshot(engine.capture(made["website"]))
		self.assertEqual(report["errors"], [], report["errors"][:3])
		self.assertTrue(any("example content" in w["message"] for w in report["warnings"]))
		theme = frappe.db.get_value("Studio Website", made["website"], "theme")
		self.assertIn("JetBrains", json.loads(frappe.db.get_value("Studio Theme", theme, "tokens"))["type"]["families"]["mono"])
