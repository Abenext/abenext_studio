"""The visual editor's server side: opening a page, the canvas document and rendering unsaved changes."""

import copy
import json
import re

import frappe

from abenext_studio.api import components as components_api
from abenext_studio.api import editor
from abenext_studio.api import pages as pages_api
from abenext_studio.engine import canvas
from abenext_studio.engine.render import render_page
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website

DESIGNER = "dm-designer@example.com"
EDITOR = "dm-content@example.com"
VIEWER = "dm-none@example.com"


def strip_token(html: str) -> str:
	return re.sub(r"\?t=[^\"&#]+", "", html)


class TestEditor(StudioTestCase):
	def setUp(self):
		super().setUp()
		reset_website()
		name = frappe.db.get_value("Studio Website", {}, "home_page")
		for component in ("site.header", "hero.split", "features.grid", "site.footer"):
			doc = frappe.get_doc("Studio Page", name)
			if component not in [s.component for s in doc.sections]:
				components_api.add_section(name, doc.draft_rev, component)
		self.page = pages_api.get_page(name)

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def section(self, component, sections=None):
		return next(s for s in sections or self.page["sections"] if s["component"] == component)

	def draft(self, sections, known=None):
		return editor.render_draft(self.page["name"], json.dumps(sections), json.dumps(known or {}))

	def test_open_page_has_everything_the_editor_needs(self):
		data = editor.open_page(self.page["name"])
		for s in data["page"]["sections"]:
			schema = data["schemas"][editor.schema_key(s["component"], s["component_version"])]
			self.assertIn("properties", schema["props_schema"])
		self.assertTrue(data["presets"] and data["icons"] and data["collections"])
		self.assertIn(self.page["name"], [p["name"] for p in data["pages"]])
		self.assertIn("editor=1", data["canvas_url"])

	def test_canvas_shows_the_same_page_as_the_preview(self):
		doc = frappe.get_doc("Studio Page", self.page["name"])
		body = lambda html: strip_token(html[html.index("<body>") : html.index("<script nonce", html.index("<body>"))])  # noqa: E731
		shown = canvas.document(doc)
		self.assertEqual(body(shown.html), body(render_page(doc, link_token=lambda p: "x").html))
		self.assertIn("StudioEditorHashes", shown.html)
		self.assertNotIn("StudioEditorHashes", render_page(doc).html)

	def test_canvas_needs_the_signed_link(self):
		old = frappe.local.form_dict
		try:
			frappe.local.form_dict = frappe._dict(editor=1)
			self.assertEqual(StudioPreviewRenderer(f"studio-preview/page/{self.page['name']}").render().status_code, 404)
			token = editor.canvas_link(self.page["name"])["url"].split("?t=")[1].split("&")[0]
			frappe.local.form_dict = frappe._dict(editor=1, t=token)
			r = StudioPreviewRenderer(f"studio-preview/page/{self.page['name']}").render()
			self.assertEqual(r.status_code, 200)
			self.assertIn("frame-ancestors 'self'", r.headers["Content-Security-Policy"])
		finally:
			frappe.local.form_dict = old

	def test_unsaved_changes_are_rendered_and_not_saved(self):
		doc = frappe.get_doc("Studio Page", self.page["name"])
		shown = json.loads(re.search(r"StudioEditorHashes=(\{.*?\});", canvas.document(doc).html)[1])
		same = self.draft(self.page["sections"], shown)
		self.assertEqual([s for s in same["sections"] if "html" in s], [], "nothing changed, nothing sent")
		sections = copy.deepcopy(self.page["sections"])
		hero = self.section("hero.split", sections)
		hero["props"]["heading"] = "Bread worth waking up for"
		out = self.draft(sections, shown)
		changed = [s for s in out["sections"] if "html" in s]
		self.assertEqual([s["id"] for s in changed], [hero["section_id"]])
		self.assertIn("Bread worth waking up for", changed[0]["html"])
		self.assertEqual(frappe.get_doc("Studio Page", self.page["name"]).draft_rev, self.page["draft_rev"])
		self.assertNotIn("waking up", json.dumps(pages_api.get_page(self.page["name"])))

	def test_only_the_named_sections_are_rendered(self):
		hero = self.section("hero.split")["section_id"]
		out = editor.render_draft(self.page["name"], json.dumps(self.page["sections"]), "{}", only=json.dumps([hero]))
		self.assertEqual([s["id"] for s in out["sections"] if "html" in s], [hero])
		self.assertEqual(len(out["sections"]), len(self.page["sections"]), "every section keeps its place")

	def test_order_hiding_and_place(self):
		sections = copy.deepcopy(self.page["sections"])
		self.section("hero.split", sections)["hidden"] = True
		out = self.draft(sections)["sections"]
		self.assertNotIn(self.section("hero.split")["section_id"], [s["id"] for s in out])
		places = {s["id"]: s["place"] for s in out}
		self.assertEqual(places[self.section("site.header")["section_id"]], "before")
		self.assertEqual(places[self.section("site.footer")["section_id"]], "after")

	def test_problems_name_the_field_and_the_section_isnt_rendered(self):
		sections = copy.deepcopy(self.page["sections"])
		hero = self.section("hero.split", sections)
		hero["props"]["heading"] = ""
		hero["props"]["primary_cta"] = {"label": "Go", "target": {"type": "url", "url": "javascript:alert(1)"}}
		hero["anchor"] = "Not valid!"
		out = self.draft(sections)
		paths = {p["path"] for p in out["problems"][hero["section_id"]]}
		self.assertLessEqual({"props.heading", "props.primary_cta.target.url", "anchor"}, paths)
		row = next(s for s in out["sections"] if s["id"] == hero["section_id"])
		self.assertNotIn("html", row)
		with self.assertRaises(frappe.ValidationError):
			pages_api.save_page(self.page["name"], self.page["draft_rev"], {"sections": sections})

	def test_wrong_shapes_are_problems_not_errors(self):
		sections = copy.deepcopy(self.page["sections"])
		grid = self.section("features.grid", sections)
		grid["props"] = {"items": "text", "heading": 5}
		out = self.draft(sections)
		self.assertTrue(out["problems"][grid["section_id"]])
		with self.assertRaises(frappe.ValidationError):
			editor.render_draft(self.page["name"], json.dumps({"a": 1}))
		with self.assertRaises(frappe.ValidationError):
			self.draft([{"component": "hero.split", "owner": "x"}])

	def test_unsafe_markup_never_reaches_the_canvas(self):
		sections = copy.deepcopy(self.page["sections"])
		hero = self.section("hero.split", sections)
		hero["props"]["lead"] = "<script>alert(1)</script><img src=x onerror=alert(1)>"
		html = next(s for s in self.draft(sections)["sections"] if s["id"] == hero["section_id"])["html"]
		self.assertNotIn("<script>alert", html)
		self.assertNotIn("<img src=x", html)

	def test_roles(self):
		frappe.set_user(EDITOR)
		data = editor.open_page(self.page["name"])
		self.assertTrue(data["can"]["edit_content"])
		self.assertFalse(data["can"]["design"])
		sections = copy.deepcopy(self.page["sections"])
		self.section("hero.split", sections)["props"]["heading"] = "Edited words"
		saved = pages_api.save_page(self.page["name"], self.page["draft_rev"], {"sections": sections})
		self.assertEqual(self.section("hero.split", saved["sections"])["props"]["heading"], "Edited words")
		with self.assertRaises(frappe.PermissionError):
			pages_api.save_page(self.page["name"], saved["draft_rev"], {"sections": saved["sections"][::-1]})
		frappe.set_user("Guest")
		for call in (lambda: editor.open_page(self.page["name"]), lambda: self.draft(sections)):
			with self.assertRaises(frappe.PermissionError):
				call()
