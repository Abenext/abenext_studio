"""Live preview of a template before it's installed (R69). Destructive like the other Studio suites."""

import copy
import difflib
import re
import tempfile
from unittest.mock import patch

import frappe

from abenext_studio.api import templates as templates_api
from abenext_studio.engine import packages, template_preview
from abenext_studio.engine.render import render_page
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_templates import _site_package, drop_website

EDITOR = "dm-content@example.com"


def comparable(html: str) -> str:
	"""A page without what must differ: nonces, generated section ids and the preview addresses."""
	html = re.sub(r'nonce="[^"]+"', "nonce", html)
	html = re.sub(r"\bs_[A-Za-z0-9]{10}\b", "s_id", html)
	return re.sub(r"/studio-preview/(?:page|template)/[^\"#]*", "PREVIEW", html)


class TestTemplatePreview(StudioTestCase):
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

	def setUp(self):
		super().setUp()
		drop_website()

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def get(self, path, **params):
		old = frappe.local.form_dict
		frappe.local.form_dict = frappe._dict(params)
		try:
			return StudioPreviewRenderer(path).render()
		finally:
			frappe.local.form_dict = old

	def test_every_page_renders_and_nothing_is_written(self):
		pkg = packages.load("elevate")
		before = copy.deepcopy(pkg)
		doctypes = frappe.get_all("DocType", filters={"module": ["like", "Studio %"], "issingle": 0, "istable": 0}, pluck="name")
		count = lambda: {d: frappe.db.count(d) for d in [*doctypes, "File"]}  # noqa: E731
		rows = count()
		for key in pkg["pages"]:
			rendered = template_preview.render(pkg, key)
			self.assertEqual(rendered.problems, [], key)
			self.assertNotIn('class="stu-unavailable"', rendered.html, key)
			self.assertIn("noindex", rendered.html)
			self.assertEqual(len(re.findall(r"<h1[ >]", rendered.html)), 1, f"{key}: one main heading")
		self.assertEqual(count(), rows)
		self.assertEqual(pkg, before, "the package isn't changed while rendering")
		self.assertIsNone(template_preview.render(pkg, "nope"))

	def test_preview_is_what_installing_gives(self):
		pkg = packages.load("elevate")
		shown = {key: comparable(template_preview.render(pkg, key).html) for key in pkg["pages"]}
		packages.create_website("elevate")
		for key in pkg["pages"]:
			page = frappe.get_doc("Studio Page", {"origin_id": f"elevate:{key}"})
			installed = comparable(render_page(page).html)
			diff = [d for d in difflib.ndiff(shown[key].replace(">", ">\n").split("\n"), installed.replace(">", ">\n").split("\n")) if d[:1] in "+-"]
			self.assertEqual(diff, [], key)

	def test_works_on_a_site_that_has_a_website_and_shows_none_of_it(self):
		reset_website()
		name = frappe.db.get_value("Studio Website", {}, "name")
		frappe.db.set_value("Studio Website", name, {"company_name": "Private Company Ltd", "contact_email": "me@private.example"})
		html = self.get("studio-preview/template/elevate").get_data(as_text=True)
		self.assertIn("Brightline", html)
		self.assertNotIn("Private Company", html)
		self.assertNotIn("private.example", html)

	def test_links_stay_inside_the_template(self):
		pkg = packages.load("elevate")
		html = template_preview.render(pkg, "home").html
		links = set(re.findall(r'href="(/[^"]*)"', html))
		self.assertTrue(links)
		for link in links:
			self.assertTrue(link.startswith("/studio-preview/template/elevate?page="), link)
		record = pkg["content"]["studio.case-study"][-1]
		page = template_preview.render(pkg, "work-detail", record["slug"]).html
		self.assertIn(frappe.utils.escape_html(record["title"]), page)

	def test_who_can_see_it(self):
		r = self.get("studio-preview/template/elevate", page="work")
		self.assertEqual(r.status_code, 200)
		self.assertIn("no-store", r.headers["Cache-Control"])
		self.assertIn("frame-ancestors 'self'", r.headers["Content-Security-Policy"])
		frappe.set_user(EDITOR)
		self.assertEqual(self.get("studio-preview/template/elevate").status_code, 200)
		frappe.set_user("Guest")
		self.assertEqual(self.get("studio-preview/template/elevate").status_code, 404)

	def test_unknown_names(self):
		for path, params in (
			("template/nope", {}),
			("template/..", {}),
			("template/elevate", {"page": "../manifest"}),
			("template-media/elevate", {"file": "../manifest.json"}),
			("template-media/elevate", {}),
			("template-media/nope", {"file": "a.png"}),
		):
			self.assertEqual(self.get(f"studio-preview/{path}", **params).status_code, 404, path)

	def test_pictures_of_a_template(self):
		with tempfile.TemporaryDirectory() as folder:
			_site_package(folder)
			with patch.object(packages, "package_dirs", return_value={"test-site": folder}):
				self.assertEqual(self.get("studio-preview/template/test-site").status_code, 404, "a business's own site data")
				manifest = packages._read_json(f"{folder}/manifest.json")
				real = packages.load_folder

				def as_template(path):
					pkg = real(path)
					pkg["manifest"] = {**manifest, "kind": "template"}
					return pkg

				with patch.object(packages, "load_folder", side_effect=as_template):
					html = self.get("studio-preview/template/test-site").get_data(as_text=True)
					self.assertIn("/studio-preview/template-media/test-site?file=pics/one.png", html)
					r = self.get("studio-preview/template-media/test-site", file="pics/one.png")
					self.assertEqual((r.status_code, r.mimetype), (200, "image/png"))
					self.assertIn("sandbox", r.headers["Content-Security-Policy"])
					for name in ("pics/../pics/one.png", "/etc/passwd", "media.json", "../media.json"):
						self.assertEqual(self.get("studio-preview/template-media/test-site", file=name).status_code, 404, name)

	def test_the_library_lists_it(self):
		self.assertIn("elevate", [t["id"] for t in templates_api.list_templates()["templates"]])
