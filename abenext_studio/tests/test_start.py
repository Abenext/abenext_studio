"""The start wizard (R85): answers, live preview and creating the draft website.

Destructive like the other Studio suites: run on a test site.
"""

import html
import io
import itertools
import json
from unittest.mock import patch

import frappe

from abenext_studio.api import start as api
from abenext_studio.engine import media, packages, start, template_preview
from abenext_studio.engine import publish as engine
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_templates import drop_website

ADMIN = "dm-admin@example.com"
BUSINESS = {
	"name": "Maple & Rye <Bakery>",
	"tagline": "Bread worth getting up for",
	"description": "We bake sourdough bread and pastries every morning.",
	"country": "Pakistan",
	"email": "hello@maple.example.com",
	"phone": "+92 21 5550190",
	"address": "4 Mill Lane",
}


def picture(color=(200, 30, 60)):
	from PIL import Image

	out = io.BytesIO()
	Image.new("RGB", (400, 120), color).save(out, "PNG")
	asset = media.create_asset(out.getvalue(), "logo.png")
	frappe.db.commit()
	return asset.name


def clear():
	frappe.set_user("Administrator")
	drop_website()
	frappe.db.delete(start.DOCTYPE)
	frappe.db.commit()


class TestStart(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._dev = frappe.conf.developer_mode
		frappe.conf.developer_mode = 1

	@classmethod
	def tearDownClass(cls):
		frappe.conf.developer_mode = cls._dev
		clear()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		clear()
		frappe.set_user(ADMIN)

	def answer(self, step, data, **kw):
		return api.save_step(api._payload()["rev"], step, json.dumps(data), **kw)

	def fill(self, **look):
		self.answer("business", BUSINESS)
		self.answer("template", {"id": "elevate"})
		return self.answer("look", look, go_to="review")

	# ---------------------------------------------------------------- answers

	def test_closing_and_continuing(self):
		first = api.get_start()
		self.assertEqual((first["state"]["rev"], first["state"]["step"], first["has_website"]), (0, "template", False))
		self.answer("business", {"name": "  Maple   Bakery "}, go_to="template")
		again = api.get_start()["state"]
		self.assertEqual((again["step"], again["data"]["business"]["name"]), ("template", "Maple Bakery"))
		self.assertEqual({p["step"] for p in again["unanswered"]}, {"business", "template"})
		self.assertEqual(frappe.db.count(start.DOCTYPE), 1)

	def test_an_older_window_cant_overwrite(self):
		self.answer("business", {"name": "One"})
		for stale in (0, 5):
			with self.assertRaises(start.StartError) as e:
				api.save_step(stale, "business", {"name": "Two"})
			self.assertEqual(e.exception.http_status_code, 409)
		self.assertEqual(api._payload()["data"]["business"]["name"], "One")

	def test_refuses_what_isnt_valid(self):
		for step, bad in (
			("business", {"name": "x" * 61}),
			("business", {"email": "not an address"}),
			("business", {"phone": "call me"}),
			("business", {"country": "Atlantis"}),
			("template", {"id": "no-such-template"}),
			("look", {"brand": "red;}"}),
			("look", {"heading": "Comic Sans, url(x)"}),
			("look", {"logo": "no-such-asset"}),
			("parts", {"off": ["a b"]}),
			("nonsense", {}),
		):
			with self.assertRaises(start.StartError, msg=(step, bad)):
				self.answer(step, bad)
		self.assertFalse(frappe.db.count(start.DOCTYPE))

	def test_only_administrators(self):
		self.fill()
		frappe.set_user("dm-designer@example.com")
		self.assertEqual(api.get_start(), {"allowed": False})
		for fn in (lambda: api.save_step(3, "look", {}), api.start_over, api.create_draft):
			with self.assertRaises(frappe.PermissionError):
				fn()
		self.assertEqual(StudioPreviewRenderer("studio-preview/start/draft").render().status_code, 404)

	def test_a_concept_cant_be_chosen_on_a_customers_site(self):
		self.fill()
		frappe.conf.developer_mode = 0
		try:
			concept = packages.load("elevate")
			concept["manifest"]["status"] = "concept"
			with patch.object(packages, "load", return_value=concept):
				with self.assertRaises(start.StartError):
					self.answer("template", {"id": "elevate"})
				with self.assertRaises(start.StartError):
					api.create_draft()
		finally:
			frappe.conf.developer_mode = 1

	# ---------------------------------------------------------------- applying them

	def test_every_choice_of_parts_gives_a_valid_website(self):
		for template in ("elevate", "canvas", "forge", "stitch"):
			self.every_choice(template)

	def every_choice(self, template):
		pkg = packages.load(template)
		sample = pkg["manifest"]["sample"]["short_name"]
		keys = [p["key"] for p in pkg["manifest"]["parts"]]
		for n in range(len(keys) + 1):
			for off in itertools.combinations(keys, n):
				out = start.personalise(pkg, {"business": BUSINESS, "parts": {"off": list(off)}})
				report = packages.check(out)
				self.assertEqual((report["errors"], report["missing"]), ([], []), off)
				self.assertTrue(out["menus"]["Header"], off)
				if n in (0, 1, len(keys)):
					for page in out["pages"]:
						ctx_page = template_preview.render(out, page)
						self.assertNotIn(sample, ctx_page.html, (off, page))
		self.assertEqual(packages.load(template), pkg, "the template itself isn't changed")

	def test_long_names_fit_everywhere(self):
		for template in ("elevate", "canvas", "forge", "stitch"):
			self.long_names(packages.load(template))

	def long_names(self, pkg):
		for name in ("W" * 60, "Khan, Sons & Partners International", "The Very Long Name Of A Family Business In Springfield Ltd.", "Al"):
			long = {k: "d" * n for k, n in start.LIMITS.items() if k in ("tagline", "description")}
			report = packages.check(start.personalise(pkg, {"business": {**BUSINESS, **long, "name": name}}))
			self.assertEqual(report["errors"], [], name)

	def test_the_preview_shows_the_answers_and_writes_nothing(self):
		logo = picture()
		self.fill(brand="#0f766e", logo=logo)
		self.answer("parts", {"off": ["projects"]})
		before = frappe.db.count("Studio Page")
		frappe.form_dict.update({"page": "home"})
		resp = StudioPreviewRenderer("studio-preview/start/draft").render()
		page = resp.get_data(as_text=True)
		self.assertEqual(resp.status_code, 200)
		self.assertIn("Maple &amp; Rye &lt;Bakery&gt;", page)
		self.assertNotIn("<Bakery>", page)
		self.assertIn(f"/studio-preview/media/{logo}", page)
		self.assertIn("/studio-preview/start/draft?page=contact", page)
		self.assertNotIn("page=work", page)
		self.assertNotIn("Projects delivered", page, "invented figures never carry a real name")
		self.assertIn(BUSINESS["description"], page)
		self.assertIn("noindex", resp.headers.get("X-Robots-Tag", "") + page)
		self.assertEqual((frappe.db.count("Studio Website"), frappe.db.count("Studio Page")), (0, before))
		frappe.form_dict.update({"page": "work"})
		self.assertEqual(StudioPreviewRenderer("studio-preview/start/draft").render().status_code, 404)
		frappe.form_dict.pop("page")

	# ---------------------------------------------------------------- creating the website

	def test_creates_what_was_previewed(self):
		logo = picture()
		self.fill(brand="#0f766e", logo=logo)
		self.answer("parts", {"off": ["projects", "industries"]})
		made = api.create_draft()
		w = frappe.get_doc("Studio Website", made["website"])
		self.assertEqual((w.company_name, w.contact_email, w.country, w.tagline), (w.website_name, BUSINESS["email"], "Pakistan", BUSINESS["tagline"]))
		self.assertEqual(html.unescape(w.website_name), BUSINESS["name"])
		self.assertEqual((w.organization_logo, frappe.db.get_value("Studio Asset", logo, "website")), (logo, w.name))
		self.assertFalse(w.social_links or w.live_publication)
		self.assertEqual(sorted(frappe.get_all("Studio Page", {"website": w.name}, pluck="route")), ["/", "/contact", "/services/{slug}"])
		self.assertTrue(frappe.db.exists("Studio Page Section", {"component": "form.enquiry", "parenttype": "Studio Page"}))
		theme = json.loads(frappe.db.get_value("Studio Theme", w.theme, "tokens"))
		self.assertEqual(theme["colors"]["brand"], start.tokens(packages.load("elevate"), {"brand": "#0f766e"})["colors"]["brand"])
		errors = engine.validate_snapshot(engine.capture(w.name))["errors"]
		self.assertTrue(all("sample" in e["message"].lower() for e in errors), errors)
		self.assertEqual(api.create_draft(), {**made, "created": False}, "pressing twice makes one website")
		session = frappe.get_doc(start.DOCTYPE, {"website": w.name})
		self.assertEqual((session.status, session.active_key, session.data), ("Completed", None, "{}"))
		self.assertTrue(api.get_start()["has_website"])
		with self.assertRaises(start.StartError):
			api.save_step(0, "business", {"name": "Second"})

	def test_needs_name_email_and_template(self):
		self.answer("business", {"name": "Only a name"})
		with self.assertRaises(start.StartError):
			api.create_draft()
		self.assertFalse(frappe.db.count("Studio Website"))

	def test_a_failure_leaves_nothing_and_can_be_repeated(self):
		logo = picture()
		self.fill(logo=logo)
		with patch.object(packages, "_menu_item", side_effect=ValueError("broken")), self.assertRaises(packages.PackageError):
			api.create_draft()
		self.assertEqual((frappe.db.count("Studio Website"), frappe.db.count("Studio Page")), (0, 0))
		state = api._payload()
		self.assertIn("broken", state["last_error"])
		self.assertEqual(state["data"]["business"]["name"], BUSINESS["name"], "the answers are kept")
		self.assertTrue(frappe.db.exists("Studio Asset", logo))
		self.assertTrue(api.create_draft()["created"])

	def test_starting_over_and_clean_up_remove_unused_logos(self):
		logo = picture()
		self.fill(logo=logo)
		api.start_over()
		self.assertFalse(frappe.db.exists("Studio Asset", logo))
		self.assertEqual(api._payload()["data"], {})
		second = picture((1, 2, 3))
		self.fill(logo=second)
		frappe.db.sql(f"update `tab{start.DOCTYPE}` set modified = date_sub(now(), interval 40 day)")
		start.purge()
		self.assertEqual((frappe.db.count(start.DOCTYPE), frappe.db.exists("Studio Asset", second)), (0, None))
