"""The Canvas template and its sections: products, product pages, gallery, collage and word band (R86).

Destructive like the other Studio suites: run on a test site.
"""

import re

import frappe

from abenext_studio.engine import packages, start, template_preview
from abenext_studio.engine import publish as engine
from abenext_studio.engine.render import render_page
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_publishing import html_of, serve
from abenext_studio.tests.test_templates import drop_website


class TestCanvas(StudioTestCase):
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

	def preview(self, page="home", **kw):
		return template_preview.render(packages.load("canvas"), page, **kw)

	def test_every_page_draws_without_problems(self):
		for key in packages.load("canvas")["pages"]:
			page = self.preview(key)
			self.assertEqual(page.problems, [], key)
			self.assertEqual(len(re.findall(r"<h1[ >]", page.html)), 1, key)
			self.assertNotRegex(page.html, r"<[^>]+\sstyle=", key)

	def test_products_show_category_price_and_page(self):
		html = self.preview("products").html
		self.assertEqual(html.count('class="stu-c-collection-products__card"'), 7)
		self.assertEqual(re.findall(r'<button type="button" aria-pressed="\w+" data-kind="(.*?)"', html), ["", "Clothing", "Gifts", "Paper"])
		self.assertRegex(html, r'data-stu-filter hidden', "without JavaScript everything shows and there's nothing to press")
		self.assertIn("Sample price: from 12 each", html)
		self.assertIn("page=product-detail&amp;record=mug", html)

	def test_a_product_page_asks_about_that_product(self):
		pkg = packages.load("canvas")
		mug = next(r for r in pkg["content"]["studio.product"] if r["slug"] == "mug")
		mug["title"] = 'Mug "A&B" <big>'
		html = template_preview.render(pkg, "product-detail", record="mug").html
		self.assertIn("about=Mug%20%22A%26B%22%20%3Cbig%3E", html)
		self.assertNotIn("<big>", html)
		self.assertEqual(html.count("data-stu-pic>"), 2)
		others = html.split("__others")[-1]
		self.assertLess(others.index("Cotton bag"), others.index("Classic T-shirt"), "the same category comes first")

	def test_thumbnail_is_served_and_nothing_else(self):
		for file, status in (("preview.webp", 200), ("tshirt-sun.webp", 200), ("../manifest.json", 404), ("LICENCE.md", 404)):
			frappe.form_dict.file = file
			self.assertEqual(StudioPreviewRenderer("studio-preview/template-media/canvas").render().status_code, status, file)
		frappe.form_dict.pop("file")
		self.assertIn("preview.webp", packages.summary(packages.load("canvas"))["thumbnail"])

	def test_installs_and_publishes_once_the_samples_are_replaced(self):
		drop_website()
		made = packages.create_website("canvas")
		w = frappe.get_doc("Studio Website", made["website"])
		home = render_page(frappe.get_doc("Studio Page", w.home_page))
		self.assertEqual(home.problems, [])
		self.assertIn("stu-c-hero-collage", home.html)
		report = engine.validate_snapshot(engine.capture(w.name))
		self.assertEqual(report["errors"], [], "example content is the owner's call")
		self.assertTrue(any("example content" in x["message"] for x in report["warnings"]))
		frappe.db.sql("update `tabStudio Product` set is_sample = 0")
		report = engine.validate_snapshot(engine.capture(w.name))
		self.assertEqual(report["errors"], [])
		frappe.db.set_value("Studio Website", w.name, "public_routing", "Studio pages and home page")
		frappe.db.commit()
		engine.publish(w.name)
		engine.invalidate_live_cache()
		html = html_of(serve("/products/mug")).decode()
		self.assertRegex(html, r'href="/contact\?about=Mug"')
		self.assertRegex(html, r'/files/studio/a/[0-9a-f]+\.webp')

	def test_leaving_out_the_help_page_leaves_no_way_to_it(self):
		out = start.personalise(packages.load("canvas"), {"parts": {"off": ["how", "gallery"]}})
		self.assertEqual([i["label"] for i in out["menus"]["Header"]], ["Products", "Contact"])
		self.assertNotIn("how-it-works", template_preview.render(out).html)

	def test_a_new_product_page_uses_the_product_section(self):
		from abenext_studio.api import content as content_api
		from abenext_studio.engine import content

		drop_website()
		reset_website()
		content.install_standard(["studio.product"])
		page = content_api.create_detail_page("studio.product")
		doc = frappe.get_doc("Studio Page", page["name"])
		self.assertIn("collection.product-detail", [s.component for s in doc.sections])
