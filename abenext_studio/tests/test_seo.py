"""Search engine details of published sites: titles, structured data, sitemap and robots.txt (R57–R59)."""

import gzip
import json
import os
import re

import frappe

from abenext_studio.engine import publish as engine
from abenext_studio.engine import seo
from abenext_studio.tests.test_publishing import PublishingCase, serve

LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def structured(html: str) -> dict:
	return {d["@type"]: d for d in (json.loads(m) for m in LD.findall(html))}


class TestTitles(frappe.tests.utils.FrappeTestCase):
	def test_title_ending_and_record_seo(self):
		w = frappe._dict(website_name="Juniper", tagline="Fresh bread", title_suffix=None)
		self.assertEqual(seo.page_title({"route": "/menu", "title": "Menu"}, w), "Menu · Juniper")
		self.assertEqual(seo.page_title({"route": "/", "title": "Home"}, w), "Juniper · Fresh bread")
		self.assertEqual(seo.page_title({"route": "/x", "title": "X", "seo_title": "Own"}, w), "Own")
		w.title_suffix = " | Juniper Bakery"
		self.assertEqual(seo.page_title({"route": "/menu", "title": "Menu"}, w), "Menu | Juniper Bakery")
		record = {"title": "Rye", "values": {"summary": "Dark rye."}}
		self.assertEqual(seo.record_seo(record, {}, w), ("Rye | Juniper Bakery", "Dark rye."))
		record["values"].update(seo_title="Rye bread in Karachi", seo_description="Baked daily.")
		self.assertEqual(seo.record_seo(record, {}, w), ("Rye bread in Karachi", "Baked daily."))

	def test_breadcrumbs_use_published_parents_only(self):
		titles = {"/": "Home", "/work": "Our work", "/work/rye": "Rye"}
		data = json.loads(LD.findall(seo.breadcrumbs("/work/rye", titles, "https://x.example"))[0])
		self.assertEqual(
			[(i["name"], i["item"]) for i in data["itemListElement"]],
			[("Home", "https://x.example/"), ("Our work", "https://x.example/work"), ("Rye", "https://x.example/work/rye")],
		)
		data = json.loads(LD.findall(seo.breadcrumbs("/a/b", {"/a/b": "B"}, "https://x.example"))[0])
		self.assertEqual([i["name"] for i in data["itemListElement"]], ["Home", "B"], "an unpublished parent is skipped")
		self.assertEqual(seo.breadcrumbs("/", titles, "https://x.example"), "")

	def test_structured_data_cannot_close_its_script(self):
		w = {"company_name": "</script><script>alert(1)</script>", "social_links": [{"url": "javascript:x"}]}
		out = seo.organization(w, "https://x.example", None)
		self.assertEqual(out.count("</script>"), 1)
		self.assertNotIn("javascript:", out)


class TestPublishedSeo(PublishingCase):
	def tearDown(self):
		frappe.db.set_value("Studio Website", self.website, {"primary_domain": None, "title_suffix": None})
		super().tearDown()

	def page_html(self, route):
		pub = frappe.get_doc("Studio Publication", self.live())
		entry = engine.read_manifest(pub)["routes"][route]
		path = os.path.join(engine.publication_dir(self.website, pub.seq), entry["file"])
		return gzip.decompress(open(path, "rb").read()).decode()

	def test_structured_data_needs_the_primary_domain(self):
		self.publish()
		self.assertNotIn('"@type":"Organization"', self.page_html("/about-us"), "no domain: no absolute URLs to give")
		frappe.db.set_value(
			"Studio Website", self.website, {"primary_domain": "juniper.example", "title_suffix": " | Juniper"}
		)
		self.publish()
		html = self.page_html("/about-us")
		data = structured(html)
		self.assertEqual(data["Organization"]["url"], "https://juniper.example/")
		self.assertEqual(data["BreadcrumbList"]["itemListElement"][-1]["item"], "https://juniper.example/about-us")
		self.assertIn('<meta property="og:url" content="https://juniper.example/about-us">', html)
		titles = [re.search(r"<title>([^<]*)</title>", self.page_html(r)).group(1) for r in ("/our-bakes", "/visit-us")]
		self.assertTrue(any(t.endswith(" | Juniper") for t in titles), titles)
		self.assertNotIn("BreadcrumbList", self.page_html("/"))
		pub = frappe.get_doc("Studio Publication", self.live())
		self.assertTrue(all("noindex" in e for e in engine.read_manifest(pub)["routes"].values()))

	def test_sitemap_and_robots_only_where_frappe_would_answer(self):
		frappe.db.set_value("Studio Website", self.website, "primary_domain", "juniper.example")
		self.publish()
		engine.invalidate_live_cache()
		owned = seo.frappe_owns("sitemap.xml")
		resp = serve("/sitemap.xml")
		if not owned:  # another app on this site serves it (the abenext.com website app does)
			self.assertIsNone(resp)
			return
		xml = resp.get_data(as_text=True)
		locs = re.findall(r"<loc>([^<]+)</loc>", xml)
		self.assertIn("https://juniper.example/about-us", locs)
		self.assertIn("https://juniper.example/", locs)
		self.assertTrue(all(loc.startswith("https://juniper.example/") for loc in locs), "one host per sitemap")
		self.assertNotIn("https://juniper.example/wholesale", locs, "drafts stay out")
		robots = serve("/robots.txt").get_data(as_text=True)
		self.assertIn("Sitemap: https://juniper.example/sitemap.xml", robots)
		frappe.db.set_value("Studio Website", self.website, "public_routing", "Studio pages")
		engine.invalidate_live_cache()
		from abenext_studio.engine.public_runtime import live_info

		self.assertNotIn("/", seo.sitemap_routes(live_info()), "the home page isn't Studio's then")
		locs = re.findall(r"<loc>([^<]+)</loc>", serve("/sitemap.xml").get_data(as_text=True))
		self.assertIn("https://juniper.example/about-us", locs)
		frappe.db.set_value("Studio Website", self.website, "public_routing", "Off")
		engine.invalidate_live_cache()
		self.assertIsNone(serve("/sitemap.xml"))
		frappe.db.set_value("Studio Website", self.website, "public_routing", "Studio pages and home page")
		engine.invalidate_live_cache()
