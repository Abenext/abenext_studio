"""Branding: palettes that are always readable, fonts and icons that reach visitors, logo fallback, saving."""

import json
import random
import re

import frappe

from abenext_studio.api import branding as api
from abenext_studio.api import components as components_api
from abenext_studio.api import pages as pages_api
from abenext_studio.engine import assets, brand, fonts, media, palette
from abenext_studio.engine.render import render_page
from abenext_studio.engine.revisions import StudioConflictError
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.engine.theme import collect_errors, contrast_ratio, contrast_report, default_tokens
from abenext_studio.tests.test_content_media import image_bytes
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase, serve

EDITOR = "dm-content@example.com"


def tokens(**families):
	t = default_tokens()
	t["type"]["families"].update(families)
	return t


class TestPalette(frappe.tests.utils.FrappeTestCase):
	def test_every_palette_can_be_published(self):
		rng = random.Random(7)
		colors = ["#ffff00", "#ffffff", "#000000", "#777777", "#f2115c", "#00ff00", "#fde047"]
		colors += [f"#{rng.randrange(1 << 24):06x}" for _ in range(300)]
		for i, color in enumerate(colors):
			ink = colors[-i] if i % 3 == 0 else None
			t = {**default_tokens(), "colors": palette.derive(color, ink)}
			self.assertEqual(collect_errors(t), [], color)
			report = contrast_report(t)
			self.assertTrue(report["ok"], (color, ink, [c for c in report["checks"] if not c["pass"]]))
			self.assertEqual(report["warnings"], 0, (color, ink))

	def test_a_readable_brand_colour_is_kept_exactly(self):
		self.assertEqual(palette.derive("#c20d49")["brand"], "#c20d49")
		self.assertNotEqual(palette.derive("#fde047")["brand"], "#fde047")
		self.assertTrue(api.make_palette("#fde047")["adjusted"])
		self.assertFalse(api.make_palette("#C20D49")["adjusted"])
		with self.assertRaises(frappe.ValidationError):
			api.make_palette("red;}")

	def test_suggestions_fix_what_fails(self):
		t = default_tokens()
		t["colors"].update({"ink-subtle": "#cccccc", "action": "#ffcc00"})
		found = {s["token"]: s["to"] for s in brand.check(t)["suggestions"]}
		self.assertEqual(set(found), {"ink-subtle", "action"})
		t["colors"].update(found)
		self.assertTrue(contrast_report(t)["ok"])
		self.assertGreaterEqual(contrast_ratio("#ffffff", found["action"]), 4.5)

	def test_presets_are_valid_themes(self):
		for scale in brand.SCALES.values():
			for corners in brand.CORNERS.values():
				for density in brand.DENSITY.values():
					t = default_tokens()
					t["type"]["scale"], t["shape"]["radius"], t["space"]["section"] = scale, corners, density
					self.assertEqual(collect_errors(t), [])


class TestFonts(frappe.tests.utils.FrappeTestCase):
	def test_only_the_theme_s_fonts_are_sent(self):
		css = fonts.css(tokens(heading="Manrope, sans-serif", body="'Inter', sans-serif"))
		self.assertEqual(set(re.findall(r"font-family:'([^']+)'", css)), {"Manrope", "Inter"})
		self.assertEqual(fonts.css(default_tokens()), "", "system fonts need no files")

	def test_the_library_is_complete(self):
		import os

		self.assertGreaterEqual(len(fonts.library()), 15)
		for font in fonts._by_name().values():
			self.assertTrue(os.path.isfile(os.path.join(fonts.FOLDER, f"LICENSE-{font['id']}.txt")), font["id"])
			for face in font["faces"]:
				self.assertTrue(os.path.isfile(os.path.join(fonts.FOLDER, face["file"])), face["file"])
			self.assertEqual(collect_errors(tokens(heading=fonts.stack(font))), [], font["id"])

	def test_unknown_fonts_are_named(self):
		self.assertEqual(fonts.missing(tokens(heading="Gotham, sans-serif", body="Georgia, serif")), ["Gotham"])


class TestBranding(PublishingCase):
	def asset(self, name="logo", size=(600, 200), **kw):
		return media.create_asset(image_bytes(*size, **kw), f"{name}.png", title=name, alt=f"{name} picture").name

	def save(self, identity=None, tokens=None):
		b = api.get_branding()
		return api.save_branding(b["website_rev"], json.dumps(identity) if identity else None, b["theme"]["draft_rev"], json.dumps(tokens) if tokens else None)

	def test_visitors_get_the_fonts(self):
		self.save(tokens=tokens(heading="'Lora', serif", body="'Inter', sans-serif"))
		self.publish()
		html = serve("/").get_data(as_text=True)
		preloads = re.findall(r'<link rel="preload" as="font"[^>]+href="([^"]+)"', html)
		self.assertEqual(len(preloads), 2)
		css_url = re.search(r'rel="stylesheet" href="([^"]+)"', html)[1]
		with open(assets.path_for(css_url), encoding="utf-8") as f:
			css = f.read()
		urls = re.findall(r"url\(([^)]+)\)", css)
		self.assertTrue(set(preloads) <= set(urls))
		for url in urls:
			self.assertTrue(url.startswith(assets.PUBLIC_PREFIX), url)
			with open(assets.path_for(url), "rb") as f:
				self.assertEqual(f.read(4), b"wOF2")
		pub = frappe.get_last_doc("Studio Publication")
		self.assertTrue(frappe.db.exists("Studio Publication Asset", {"publication": pub.name, "kind": "font"}))

	def test_browser_icon(self):
		self.save({"favicon": self.asset("icon", (400, 300))})
		self.publish()
		html = serve("/").get_data(as_text=True)
		from PIL import Image

		for pattern, side in ((r'rel="icon" type="image/png" sizes="32x32" href="([^"]+)"', 32), (r'rel="apple-touch-icon" href="([^"]+)"', 180)):
			with Image.open(assets.path_for(re.search(pattern, html)[1])) as im:
				self.assertEqual((im.size, im.format), ((side, side), "PNG"))
		self.assertNotIn('href="data:,"', html)

	def test_the_logo_shows_where_a_header_has_none(self):
		page = frappe.get_doc("Studio Page", pages_api.create_page("Logo page")["name"])
		home = page.name
		components_api.add_section(home, page.draft_rev, "site.header")
		logo, dark = self.asset("logo"), self.asset("white")
		html = lambda: render_page(frappe.get_doc("Studio Page", home)).html  # noqa: E731
		self.assertNotIn("stu-c-site-header__logo\"", html())
		self.save({"organization_logo": logo, "logo_on_dark": dark})
		self.assertIn(f"/media/{logo}", html())
		page.reload()
		page.sections[0].style = json.dumps({"surface": "dark"})
		page.save()
		self.assertIn(f"/media/{dark}", html())
		self.assertNotIn(f"/media/{logo}", html())
		uses = media.references(dark)["pages"]
		self.assertTrue(uses and "Branding" in uses[0]["title"], "an image in use can't be deleted by accident")

	def test_saving_is_all_or_nothing_and_never_overwrites(self):
		b = api.get_branding()
		before = b["identity"]["website_name"]
		with attempt(self, StudioConflictError):
			api.save_branding(b["website_rev"], json.dumps({"website_name": "New name"}), b["theme"]["draft_rev"] - 1, json.dumps(default_tokens()))
		self.assertEqual(api.get_branding()["identity"]["website_name"], before)
		with attempt(self, frappe.ValidationError):
			self.save({"primary_domain": "evil.example"})

	def test_roles(self):
		logo = self.asset("roles")
		frappe.set_user(EDITOR)
		self.save({"tagline": "Fresh every day"})
		with attempt(self, frappe.PermissionError):
			self.save(tokens=default_tokens())
		with attempt(self, frappe.PermissionError):
			self.save({"organization_logo": logo})
		frappe.set_user("Guest")
		with attempt(self, frappe.PermissionError):
			api.get_branding()

	def test_sample_page(self):
		old = frappe.local.form_dict
		frappe.local.form_dict = frappe._dict()
		try:
			r = StudioPreviewRenderer("studio-preview/brand/sample").render()
			html = r.get_data(as_text=True)
			self.assertEqual(r.status_code, 200)
			self.assertIn("A headline in your brand", html)
			self.assertNotIn("style=", re.sub(r"<style.*?</style>|<script.*?</script>", "", html, flags=re.S))
			frappe.set_user("Guest")
			self.assertEqual(StudioPreviewRenderer("studio-preview/brand/sample").render().status_code, 404)
		finally:
			frappe.local.form_dict = old

	def test_unfinished_tokens_are_explained(self):
		self.assertTrue(api.check_tokens(json.dumps({"colors": {}}))["errors"])
