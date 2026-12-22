"""CreativeWork structured data on case study pages (R65). Destructive like the other Studio suites."""

import html as html_lib
import json

import frappe
from frappe.tests.utils import FrappeTestCase

from abenext_studio.api import content as content_api
from abenext_studio.engine import publish as engine
from abenext_studio.engine import seo
from abenext_studio.tests.test_case_study_explorer import CaseStudyCase
from abenext_studio.tests.test_publishing import html_of, serve
from abenext_studio.tests.test_seo import LD, structured

BASE = "https://juniper.example"
SITE = {"website_name": "Juniper", "company_name": "Juniper Bakery"}


def item(**values):
	fields = [{"name": k, "value": v} for k, v in values.items()]
	return {"title": "Ovens", "summary": values.get("summary"), "fields": fields}


def work(it, body):
	return json.loads(LD.findall(seo.case_study(it, body, BASE + "/work/ovens", SITE, BASE))[0])


class TestCaseStudyData(FrappeTestCase):
	def test_only_what_the_page_shows(self):
		it = item(summary="Baked & planned.", year=2026, industry="Bakeries", sector="Food", client="Acme")
		full = work(it, "<h1>Ovens</h1><p>Baked &amp;\n planned.</p><dd>2026</dd><dd>Bakeries</dd><dd>Food</dd><dd>Acme</dd>")
		self.assertEqual(full["description"], "Baked & planned.")
		self.assertEqual(full["dateCreated"], "2026")
		self.assertEqual([t["name"] for t in full["about"]], ["Bakeries", "Food"])
		self.assertEqual(full["creator"], {"@type": "Organization", "name": "Juniper Bakery", "url": BASE + "/"})
		self.assertNotIn("Acme", json.dumps(full), "the client is never named")
		bare = work(it, "<h1>Ovens</h1><p>Foods from 12026</p><script>Bakeries</script><img alt='Baked &amp; planned.'>")
		self.assertEqual(set(bare), {"@context", "@type", "name", "url", "mainEntityOfPage", "creator"})

	def test_the_search_description_is_used_when_the_page_shows_it(self):
		it = {**item(), "values": {"seo_description": "Orders came in by phone."}}
		self.assertEqual(work(it, "<p>Orders came in by phone.</p>")["description"], "Orders came in by phone.")
		self.assertNotIn("description", work(it, "<p>Something else.</p>"))

	def test_empty_and_odd_values(self):
		self.assertNotIn("dateCreated", work(item(year=0), "<p>0</p>"))
		self.assertNotIn("dateCreated", work(item(year=26), "<p>26</p>"))
		same = work(item(industry="Food", sector="Food"), "<p>Food</p>")
		self.assertEqual(len(same["about"]), 1, "the same topic once")
		out = seo.case_study({"title": "</script><script>x", "fields": []}, "", BASE, SITE, BASE)
		self.assertEqual(out.count("</script>"), 1)

	def test_illustrative_and_hidden_pictures_are_left_out(self):
		pics = [{"image": {"src": f"/files/{n}.webp", "illustrative": n == "b"}} for n in "abc"]
		it = item(cover_image={"src": "/files/a.webp"}, gallery=[*pics, {"image": None}])
		found = work(it, "<img src='/files/a.webp'><img src='/files/b.webp'>")
		self.assertEqual(found["image"], [BASE + "/files/a.webp"], "once, shown and real")


class TestPublishedCaseStudy(CaseStudyCase):

	def tearDown(self):
		frappe.db.set_value("Studio Website", self.website, "primary_domain", None)
		for name in frappe.get_all("Studio Page", filters={"page_type": "Collection detail"}, pluck="name"):
			frappe.delete_doc("Studio Page", name, force=True)
		super().tearDown()

	def detail_page(self, collection, route, noindex=0):
		home = frappe.get_doc("Studio Page", self.home)
		keep = ("component", "component_version", "variant", "props", "style", "animation", "responsive")
		first, last = ({k: s.get(k) for k in keep} for s in (home.sections[0], home.sections[-1]))
		frappe.get_doc(
			{
				"doctype": "Studio Page",
				"website": self.website,
				"title": "Project",
				"route": route,
				"status": "Included",
				"page_type": "Collection detail",
				"content_type": collection,
				"noindex": noindex,
				"sections": [first, {"component": "collection.detail", "props": json.dumps({"show_facts": True})}, last],
			}
		).insert()

	def test_published_page_describes_the_case_study(self):
		pic = self.upload()
		industry = content_api.save_record("studio.industry", {"title": "Bakeries", "studio_status": "Approved"})
		self.project("Ovens", industry=industry["name"], year=2026, summary="Planned from orders.", client="Example Client",
			cover_image=pic.name)  # fmt: skip
		self.detail_page("studio.case-study", "/our-projects/{slug}")
		self.detail_page("studio.industry", "/our-industries/{slug}")
		engine.publish(self.website)
		engine.invalidate_live_cache()
		self.assertNotIn("CreativeWork", html_of(serve("/our-projects/ovens")).decode(), "no domain, no addresses")
		frappe.db.set_value("Studio Website", self.website, "primary_domain", "juniper.example")
		engine.publish(self.website)
		engine.invalidate_live_cache()
		page = html_of(serve("/our-projects/ovens")).decode()
		data = structured(page)
		self.assertEqual(set(data), {"Organization", "BreadcrumbList", "CreativeWork"})
		cw = data["CreativeWork"]
		self.assertEqual((cw["name"], cw["url"]), ("Ovens", BASE + "/our-projects/ovens"))
		self.assertEqual((cw["description"], cw["dateCreated"]), ("Planned from orders.", "2026"))
		self.assertEqual(cw["about"], [{"@type": "Thing", "name": "Bakeries"}])
		self.assertEqual(len(cw["image"]), 1)
		self.assertTrue(cw["image"][0].startswith(BASE + "/files/studio/a/"))
		self.assertIn(cw["image"][0][len(BASE) :], html_lib.unescape(page.split("</head>")[1]))
		self.assertNotIn("CreativeWork", structured(html_of(serve("/our-industries/bakeries")).decode()))
		self.assertNotIn("CreativeWork", structured(html_of(serve("/")).decode()))

	def test_pages_hidden_from_search_engines_have_none(self):
		self.project("Ovens", summary="Planned from orders.")
		self.detail_page("studio.case-study", "/our-projects/{slug}", noindex=1)
		frappe.db.set_value("Studio Website", self.website, "primary_domain", "juniper.example")
		engine.publish(self.website)
		engine.invalidate_live_cache()
		self.assertEqual(LD.findall(html_of(serve("/our-projects/ovens")).decode()), [])

