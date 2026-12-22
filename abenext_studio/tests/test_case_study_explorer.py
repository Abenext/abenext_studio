"""Milestone 1.6c: Icon and List fields in collections, the extended Case Study type and the
collection.case-study-explorer component.

Destructive like the other Studio suites: run on a test site.
"""

import json
import re

import frappe

from abenext_studio.api import content as content_api
from abenext_studio.engine import content, media
from abenext_studio.engine import publish as engine
from abenext_studio.engine.registry import get_registry
from abenext_studio.samples.loader import install as install_sample
from abenext_studio.tests.test_content_media import ContentMediaCase
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import html_of, serve

EXPLORER = "collection.case-study-explorer"


def steps(*rows):
	return [dict(zip(("title", "text", "kind", "icon"), r)) for r in rows]


class TestListFields(ContentMediaCase):
	def test_list_descriptions_are_checked(self):
		good, errors = content.list_schema(
			json.dumps({"max_items": 5, "fields": [{"fieldname": "title", "fieldtype": "Data", "reqd": 1}]})
		)
		self.assertEqual((errors, good["max_items"]), ([], 5))
		for bad in (
			"not json",
			json.dumps({"fields": []}),
			json.dumps({"fields": [{"fieldname": "x", "fieldtype": "Text Editor"}]}),
			json.dumps({"fields": [{"fieldname": "Bad Name", "fieldtype": "Data"}]}),
			json.dumps({"fields": [{"fieldname": "k", "fieldtype": "Select", "options": ""}]}),
			json.dumps({"max_items": 500, "fields": [{"fieldname": "t", "fieldtype": "Data"}]}),
		):
			self.assertTrue(content.list_schema(bad)[1], bad)
		ct = frappe.get_doc(
			{
				"doctype": "Studio Content Type",
				"key": "studio.badlist",
				"label": "Bad list",
				"fields": [{"fieldname": "things", "label": "Things", "fieldtype": "List", "options": "nope"}],
			}
		)
		with attempt(self, frappe.ValidationError):
			ct.insert()

	def test_case_study_type_gains_icon_steps_and_gallery(self):
		meta = frappe.get_meta("Studio Case Study")
		self.assertEqual(meta.get_field("steps").fieldtype, "JSON")
		self.assertEqual(meta.get_field("gallery").fieldtype, "JSON")
		self.assertEqual(meta.get_field("icon").fieldtype, "Data")
		self.assertEqual(content.install_standard(), [], "installing again changes nothing")

	def test_list_values_are_cleaned_and_checked(self):
		pic = self.upload()
		r = content_api.save_record(
			"studio.case-study",
			{
				"title": "A project",
				"icon": "layers",
				"steps": steps(
					("  Plan it ", "Talked to the team", "Plan", "compass"),
					("", "", "", ""),  # empty rows are dropped
				)
				+ [{"title": "Build it", "kind": "Build", "extra": "<script>"}],
				"gallery": [{"image": pic.name, "caption": "Screen"}],
			},
		)
		doc = frappe.get_doc("Studio Case Study", r["name"])
		saved = json.loads(doc.steps)
		self.assertEqual([s["title"] for s in saved], ["Plan it", "Build it"])
		self.assertNotIn("extra", saved[1], "unknown item fields are dropped")
		self.assertEqual(json.loads(doc.gallery)[0]["image"], pic.name)
		where = media.references(pic.name)
		self.assertEqual([x["name"] for x in where["records"]], [r["name"]], "a list picture counts as used")
		for bad in (
			{"icon": "not-an-icon"},
			{"steps": steps(("x", "", "Teleport", ""))},
			{"steps": steps(("x", "", "", "not-an-icon"))},
			{"steps": [{"text": "no title"}]},
			{"steps": steps(*[(f"s{i}", "", "", "") for i in range(13)])},
			{"gallery": [{"image": "missing-asset"}]},
			{"steps": "not a list"},
		):
			with attempt(self, frappe.ValidationError, msg=str(bad)[:60]):
				content_api.save_record("studio.case-study", {"title": "Bad", **bad})

	def test_list_item_fields_can_only_be_added(self):
		ct = frappe.get_doc("Studio Content Type", "studio.case-study")
		row = next(f for f in ct.fields if f.fieldname == "steps")
		schema = json.loads(row.options)
		schema["fields"] = [f for f in schema["fields"] if f["fieldname"] != "kind"]
		row.options = json.dumps(schema)
		with attempt(self, content.CollectionError):
			ct.save()


class CaseStudyCase(ContentMediaCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install_sample("juniper_bakery")
		cls.website = frappe.db.get_value("Studio Website", {}, "name")
		content.install_standard()
		frappe.db.set_value("Studio Website", cls.website, "public_routing", "Studio pages and home page")
		frappe.db.commit()
		engine.invalidate_live_cache()

	def setUp(self):
		super().setUp()
		for ct in content.installed():
			frappe.db.delete(ct["doctype"])
		self.home = frappe.db.get_value("Studio Website", self.website, "home_page")
		self.original = [s.as_dict() for s in frappe.get_doc("Studio Page", self.home).sections]

	def tearDown(self):
		frappe.set_user("Administrator")
		page = frappe.get_doc("Studio Page", self.home)
		keep = ("section_id", "label", "mode", "component", "component_version", "variant", "anchor", "visibility",
			"hidden", "props", "style", "animation", "responsive", "origin_id")  # fmt: skip
		page.set("sections", [{k: s.get(k) for k in keep} for s in self.original])
		page.save()
		super().tearDown()

	def add_explorer(self, variant="side", component=EXPLORER, props=None):
		doc = frappe.get_doc("Studio Page", self.home)
		footer = doc.sections[-1].as_dict()
		doc.sections = doc.sections[:-1]
		doc.append(
			"sections",
			{
				"section_id": "s_cse" + frappe.generate_hash(length=6),
				"component": component,
				"component_version": get_registry().latest(component).version,
				"variant": variant,
				"props": json.dumps(props or {"heading": "Our projects", "collection": "studio.case-study"}),
			},
		)
		keep = ("section_id", "label", "mode", "component", "component_version", "variant", "anchor", "visibility",
			"hidden", "props", "style", "animation", "responsive", "origin_id")  # fmt: skip
		doc.append("sections", {k: footer.get(k) for k in keep})
		doc.save()

	def project(self, title, **values):
		return content_api.save_record("studio.case-study", {"title": title, "studio_status": "Approved", **values})


class TestExplorer(CaseStudyCase):
	def test_component_is_registered_cleanly(self):
		comp = get_registry().latest(EXPLORER)
		self.assertIsNotNone(comp)
		self.assertNotRegex(comp.js, r"fetch\s*\(|XMLHttpRequest")

	def test_published_explorer(self):
		pic = self.upload()
		ind = content_api.save_record("studio.industry", {"title": "Bakeries", "studio_status": "Approved"})
		self.project(
			"Ovens on a schedule",
			client="Example Bakery",
			industry=ind["name"],
			year=2026,
			summary="Baking times planned from orders.",
			challenge="<p>Orders came in by phone.</p>",
			results="<p>Fresher bread.</p>",
			icon="layers",
			steps=steps(("Plan the day", "From orders", "Plan", ""), ("Build the board", "", "Build", "layers")),
			gallery=[{"image": pic.name, "caption": "The board"}],
			sort_order=1,
		)
		self.project("Second project", summary="Another one.", sort_order=2)
		self.add_explorer()
		pub = engine.publish(self.website)
		html = html_of(serve("/")).decode()
		main = html[html.index("<main") : html.index("</main>")]
		self.assertEqual(main.count('role="tab"'), 2)
		self.assertEqual(main.count("data-stu-panel"), 2)
		self.assertIn("Ovens on a schedule", main)
		self.assertIn("Bakeries · 2026", main)
		self.assertIn("Step 01", main)
		self.assertIn("explorer__kind--build", main)
		self.assertIn("<figcaption>The board</figcaption>", main)
		self.assertNotRegex(html, r"\sstyle=\"", "no inline style attributes (CSP)")
		ids = re.findall(r'\sid="([^"]+)"', html)
		self.assertEqual(len(ids), len(set(ids)))
		assets = engine.read_manifest(frappe.get_doc("Studio Publication", pub))["assets"]
		self.assertTrue(any(a.get("source", "").startswith(f"asset:{pic.name}@") for a in assets), "list picture published")

	def test_single_project_has_no_tab_list(self):
		self.project("Only one")
		self.add_explorer("top")
		engine.publish(self.website)
		html = html_of(serve("/")).decode()
		self.assertNotIn('role="tab"', html)
		self.assertIn("Only one", html)

	def test_photo_cards_variant(self):
		pic = self.upload()
		content_api.save_record("studio.industry", {"title": "With photo", "icon": "factory", "image": pic.name, "studio_status": "Approved", "sort_order": 1})
		content_api.save_record("studio.industry", {"title": "Icon only", "icon": "layers", "studio_status": "Approved", "sort_order": 2})
		from abenext_studio.engine import semver

		self.assertTrue(semver.satisfies(get_registry().latest("collection.cards").version, ">=1.1.0"), "photo cards came in 1.1.0")
		self.add_explorer("photo", "collection.cards", {"heading": "Industries", "collection": "studio.industry"})
		engine.publish(self.website)
		html = html_of(serve("/")).decode()
		main = html[html.index("<main") : html.index("</main>")]
		self.assertEqual(main.count("stu-c-collection-cards__badge"), 2)
		self.assertEqual(main.count("stu-c-collection-cards__photo-img"), 1)
		self.assertEqual(main.count("stu-c-collection-cards__ghost"), 1, "no photo: the icon on a gradient")
		self.assertNotRegex(html, r"\sstyle=\"")
