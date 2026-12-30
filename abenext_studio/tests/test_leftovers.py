"""Templates on a customer's site, and texts that are still the template's (R92).

Destructive like the other Studio suites: run on a test site.
"""

import json

import frappe

from abenext_studio.api import start as api
from abenext_studio.engine import content, leftovers, packages
from abenext_studio.engine import publish as engine
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_publishing import html_of, serve
from abenext_studio.tests.test_start import ADMIN, BUSINESS, clear
from abenext_studio.tests.test_templates import drop_website


class TestCustomersSite(StudioTestCase):
	@classmethod
	def tearDownClass(cls):
		clear()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		clear()
		frappe.set_user(ADMIN)
		self.dev, frappe.conf.developer_mode = frappe.conf.developer_mode, 0

	def tearDown(self):
		frappe.conf.developer_mode = self.dev
		frappe.set_user("Administrator")
		super().tearDown()

	def make(self, template, name=BUSINESS["name"]):
		for step, data in (("template", {"id": template}), ("business", {**BUSINESS, "name": name}), ("look", {}), ("parts", {"off": []})):
			api.save_step(api._payload()["rev"], step, json.dumps(data))
		self.assertTrue(api.create_draft()["created"])
		return frappe.db.get_value("Studio Website", {}, "name")

	def report(self, website):
		return engine.validate_snapshot(engine.capture(website))

	def replace_samples(self):
		for ct in content.installed():
			frappe.db.sql(f"update `tab{ct['doctype']}` set is_sample = 0")

	def test_every_template_goes_live_there(self):
		for template in ("elevate", "canvas", "forge"):
			clear()
			website = self.make(template)
			report = self.report(website)
			self.assertTrue(any("example content" in w["message"] for w in report["warnings"]), template)
			self.assertFalse(any("example content" in e["message"] for e in report["errors"]), "example content doesn't stop publishing")
			self.replace_samples()
			for name in frappe.get_all("Studio Page", pluck="name"):
				page = frappe.get_doc("Studio Page", name)
				for s in page.sections:
					s.props = (s.props or "").replace("Add your size", "2 m").replace("Add your weight", "9 kg").replace("Add your tolerance", "1 mm")
				page.save(ignore_permissions=True)
			report = self.report(website)
			self.assertEqual(report["errors"], [], template)
			found = [w["message"] for w in report["warnings"] if "still the" in w["message"]]
			self.assertTrue(found and all("true for your business" in m for m in found), template)
			frappe.db.set_value("Studio Website", website, "public_routing", "Studio pages and home page")
			frappe.db.commit()
			engine.publish(website)
			engine.invalidate_live_cache()
			html = html_of(serve("/")).decode()
			self.assertIn("Maple &amp; Rye", html)
			self.assertNotIn("Brightline", html)

	def test_unfinished_values_stop_a_publication(self):
		website = self.make("forge")
		self.replace_samples()
		errors = self.report(website)["errors"]
		self.assertTrue(errors)
		self.assertTrue(all("is still there" in e["message"] and e["section_id"] for e in errors), errors[:2])

	def test_each_text_is_mentioned_once_and_goes_when_changed(self):
		website = self.make("elevate")
		snap = engine.capture(website)
		_errors, warnings = leftovers.find(snap)
		pages = [p["title"] for p, _s, _m in warnings]
		self.assertEqual(len(pages), len(set(pages)), "one line for each page")
		for page in snap["pages"]:
			page["sections"] = [{**s, "props": json.dumps({"heading": "Our own words about our own work"})} for s in page["sections"]]
		self.assertEqual(leftovers.find(snap), ([], []))

	def test_a_template_used_without_the_wizard(self):
		drop_website()
		frappe.set_user("Administrator")
		website = packages.create_website("elevate")["website"]
		messages = [w["message"] for w in self.report(website)["warnings"]]
		self.assertTrue(any("sample name" in m for m in messages))
		self.assertTrue(any("figures are the template's examples" in m for m in messages))

	def test_other_websites_are_left_alone(self):
		website = self.make("elevate")
		frappe.db.delete("Studio Template Installation")
		self.assertEqual(leftovers.find(engine.capture(website)), ([], []))
