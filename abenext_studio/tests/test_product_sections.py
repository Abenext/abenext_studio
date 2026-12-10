"""Milestone 1.6: the product hero, the service grid with a highlight, the product demo tabs and the three
animation presets they use (path-draw, scene-cycle, demo-sequence).

Destructive like the other Studio suites: run on a test site.
"""

import re

import frappe

from abenext_studio.api import pages as pages_api
from abenext_studio.engine.registry import build, get_registry
from abenext_studio.engine.render import render_page
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website

NEW = ("hero.product-stage", "features.service-grid", "showcase.app-demo-tabs")


def body(html: str) -> str:
	"""The page's <main> only, without the inlined runtime scripts and styles."""
	return html[html.index("<main") : html.index("</main>")]


class TestProductPresets(StudioTestCase):
	def test_presets_declare_safe_behaviour(self):
		reg = build()
		self.assertEqual(reg.problems, [])
		cycle = reg.presets["scene-cycle"].manifest
		self.assertTrue(cycle["loops"], "a cycling scene gets the pause control")
		self.assertEqual(cycle["reduced_motion"], "static", "no automatic cycling for reduced motion")
		self.assertGreaterEqual(cycle["options_schema"]["properties"]["interval"]["minimum"], 4000)
		self.assertLessEqual(cycle["options_schema"]["properties"]["rounds"]["maximum"], 5, "cycling ends")
		demo = reg.presets["demo-sequence"].manifest
		self.assertEqual(demo["reduced_motion"], "final-state")
		self.assertFalse(demo["loops"], "demos play once and rest on their final state")
		draw = reg.presets["path-draw"].manifest
		self.assertEqual(draw["reduced_motion"], "final-state")
		for pid in ("scene-cycle", "demo-sequence", "path-draw"):
			js = reg.presets[pid].js
			self.assertNotRegex(js, r"innerHTML|fetch\(|localStorage", pid)

	def test_components_offer_only_matching_presets(self):
		reg = get_registry()
		hero = reg.latest("hero.product-stage")
		self.assertEqual(hero.targets["scenes"]["allowed"], ["scene-cycle", "none"])
		self.assertEqual(hero.targets["demo"]["allowed"], ["demo-sequence", "none"])
		self.assertIn("path-draw", reg.latest("features.service-grid").targets["diagram"]["allowed"])
		self.assertEqual(reg.latest("showcase.app-demo-tabs").targets["demo"]["default"], "demo-sequence")


class TestProductSections(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reset_website()
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("dm-designer@example.com")
		self.page = pages_api.create_page("Product " + frappe.generate_hash(length=6).lower())

	def render(self, sections):
		saved = pages_api.save_page(self.page["name"], self.page["draft_rev"], {"sections": sections})
		self.assertEqual(saved.get("errors") or [], [], saved.get("errors"))
		frappe.set_user("Administrator")
		return render_page(frappe.get_doc("Studio Page", self.page["name"]))

	def test_defaults_render_safely(self):
		page = self.render([{"component": cid} for cid in NEW])
		self.assertEqual(page.problems, [])
		html = page.html
		self.assertNotRegex(html, r"\sstyle=\"", "no inline style attributes (CSP)")
		self.assertNotRegex(html, r"\son[a-z]+=")
		for pid in ("scene-cycle", "demo-sequence", "path-draw", "counter", "rotator"):
			self.assertIn(f'data-stu-anim="{pid}"', html)
			self.assertIn(f'StudioMotion.register("{pid}"', html)
		self.assertEqual(html.count("<h1"), 1, "the product hero carries the page's main heading")
		ids = re.findall(r'\sid="([^"]+)"', html)
		self.assertEqual(len(ids), len(set(ids)), "tab and panel ids are unique")

	def test_tabs_and_scenes_are_accessible(self):
		html = body(
			self.render([{"component": "hero.product-stage"}, {"component": "showcase.app-demo-tabs"}]).html
		)
		tabs = re.findall(r'role="tab" id="([^"]+)" aria-controls="([^"]+)"', html)
		self.assertEqual(len(tabs), 8)
		for tab_id, panel_id in tabs:
			self.assertRegex(html, rf'id="{panel_id}"[^>]*role="tabpanel" aria-labelledby="{tab_id}"')
		self.assertEqual(html.count('aria-selected="true"'), 2, "one selected tab per tab list")
		# drawings are hidden from assistive technology, each with a text description instead
		self.assertEqual(html.count('class="stu-app__scene" aria-hidden="true"'), 8)
		self.assertIn("Sample reconciliation: 18 of 20 statement lines", html)
		self.assertIn("Illustrative", html)
		# the markup is the final state: statuses and figures are already in place without JavaScript
		self.assertIn('<span class="stu-st__done">Matched</span>', html)
		self.assertIn('stroke-dasharray="90 100"', html)

	def test_upcoming_items_never_play_a_demo(self):
		props = {
			"tabs": [
				{
					"name": "Ready",
					"scene": {"name": "Ready", "summary": "Works today.", "rows": [{"label": "A"}]},
				},
				{
					"name": "Later",
					"upcoming": True,
					"badge": "Soon",
					"scene": {"name": "Later", "summary": "Not available yet.", "rows": [{"label": "B"}]},
				},
			]
		}
		html = body(self.render([{"component": "showcase.app-demo-tabs", "props": props}]).html)
		self.assertEqual(html.count('data-stu-anim="demo-sequence"'), 1)
		self.assertIn("is-soon", html)

	def test_animations_can_be_switched_off(self):
		off = {
			t: {"preset": "none"} for t in ("entrance", "words", "stage", "scenes", "demo", "path", "figures")
		}
		page = self.render([{"component": "hero.product-stage", "animation": off}])
		html = page.html
		self.assertNotIn("data-stu-anim", body(html))
		self.assertNotIn("StudioMotion.register(", html)

	def test_service_grid_reads_a_collection_and_skips_the_highlight(self):
		from abenext_studio.engine import content

		frappe.set_user("Administrator")
		content.install_standard(["studio.service"])
		ct = content.get("studio.service")
		for i, title in enumerate(("Implementation", "Hosting", "Support")):
			frappe.get_doc(
				{
					"doctype": ct["doctype"],
					"title": title,
					"slug": title.lower(),
					"studio_status": "Approved",
					"sort_order": i,
					"summary": f"{title} summary",
				}
			).insert()
		frappe.set_user("dm-designer@example.com")
		props = {
			"heading": "Services",
			"highlight": {"title": "Implementation", "nodes": ["One", "Two", "Three"], "hub": "Hub"},
			"source": "collection",
			"collection": "studio.service",
			"offset": 1,
			"limit": 4,
		}
		html = body(self.render([{"component": "features.service-grid", "props": props}]).html)
		self.assertIn("Hosting summary", html)
		self.assertIn("Support summary", html)
		self.assertNotIn("Implementation summary", html, "the first record is left out")
		self.assertIn('aria-label="Hub connecting One, Two, Three"', html)
		self.assertEqual(html.count("data-stu-node"), 4)
		frappe.set_user("Administrator")
		frappe.db.delete(ct["doctype"])
