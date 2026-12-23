"""2.12: SVG pictures and a business's own fonts (R89, R90). What gets in, what never does, and who sees it."""

import base64
import io
import json
import re
import unittest

import frappe

from abenext_studio.api import branding
from abenext_studio.engine import fonts, media, own_fonts, review, svg
from abenext_studio.engine import publish as engine
from abenext_studio.engine.assets import path_for
from abenext_studio.engine.language import LANGUAGES
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_content_media import image_bytes, preview_media
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase, html_of, serve

LATIN = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
LOGO = (
	'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 50"><defs><linearGradient id="g"><stop offset="0" stop-color="#f00"/>'
	'</linearGradient><style>.a{fill:url(#g);stroke:#123456}</style></defs><path class="a" d="M0 0h200v50H0z"/></svg>'
)


def wrap(inner: str, attrs: str = 'viewBox="0 0 10 10"') -> bytes:
	return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" {attrs}>{inner}</svg>'.encode()


def cleaned(inner: str) -> str:
	return svg.clean(wrap(inner + '<rect width="1" height="1"/>'))["data"].decode()


def make_font(family="Oasis Brand", weight=400, letters=LATIN, embedding=0, italic=False, flavor=None) -> bytes:
	from fontTools.fontBuilder import FontBuilder
	from fontTools.pens.ttGlyphPen import TTGlyphPen

	pen = TTGlyphPen(None)
	pen.moveTo((50, 0))
	for point in ((50, 700), (450, 700), (450, 0)):
		pen.lineTo(point)
	pen.closePath()
	box = pen.glyph()
	names = [".notdef", *(f"g{ord(c):x}" for c in dict.fromkeys(letters))]
	fb = FontBuilder(1000, isTTF=True)
	fb.setupGlyphOrder(names)
	fb.setupCharacterMap({ord(c): f"g{ord(c):x}" for c in letters})
	fb.setupGlyf({n: box for n in names})
	fb.setupHorizontalMetrics({n: (500, 50) for n in names})
	fb.setupHorizontalHeader(ascent=800, descent=-200)
	fb.setupNameTable({"familyName": family, "styleName": "Regular"})
	fb.setupOS2(usWeightClass=weight, fsType=embedding, fsSelection=1 if italic else 64)
	fb.setupPost()
	fb.font.flavor = flavor
	out = io.BytesIO()
	fb.save(out)
	return out.getvalue()


class TestCleanSvg(unittest.TestCase):
	def test_a_logo_stays_a_logo(self):
		out = svg.clean(LOGO.encode())
		text = out["data"].decode()
		self.assertEqual((out["width"], out["height"], out["has_text"]), (1200, 300, False))
		for part in ('viewBox="0 0 200 50"', "linearGradient", ".a{fill:url(#g);stroke:#123456}", 'd="M0 0h200v50H0z"', 'width="1200"'):
			self.assertIn(part, text)
		self.assertEqual(svg.clean(out["data"])["data"], out["data"], "cleaning twice changes nothing")

	def test_nothing_that_runs_or_calls_out_gets_through(self):
		pixel = base64.b64encode(b"<svg onload=alert(1)>").decode()
		for hostile in (
			"<script>alert(1)</script>",
			'<g onload="alert(1)" onclick="alert(1)"/>',
			'<a xlink:href="javascript:alert(1)"><rect width="2" height="2"/></a>',
			"<foreignObject><iframe xmlns='http://www.w3.org/1999/xhtml' src='https://evil.example'/></foreignObject>",
			'<image href="https://evil.example/track.png"/>',
			'<image href="//evil.example/track.png"/>',
			'<image href="data:image/svg+xml;base64,PHN2Zz4="/>',
			f'<image href="data:image/png;base64,{pixel}"/>',
			'<use href="https://evil.example/x.svg#a"/>',
			'<rect fill="url(https://evil.example/#a)" width="1" height="1"/>',
			'<rect style="fill:url( \'//evil.example/a\' )" width="1" height="1"/>',
			r'<rect style="fill:\75 rl(//evil.example)" width="1" height="1"/>',
			"<style>@import '//evil.example/a.css'; rect{background:url(//evil.example)}</style>",
			"<style>@font-face{font-family:x;src:url(//evil.example/f)} rect{fill:image-set('//evil.example')}</style>",
			'<animate attributeName="href" values="javascript:alert(1)"/>',
			'<set attributeName="onload" to="alert(1)"/>',
			'<handler xmlns="http://www.w3.org/2001/xml-events">alert(1)</handler>',
			'<feImage href="https://evil.example/x"/>',
			'<html:script xmlns:html="http://www.w3.org/1999/xhtml">alert(1)</html:script>',
		):
			out = cleaned(hostile).lower()
			for bad in ("evil", "alert", "script", "onload", "onclick", "foreignobject", "iframe", "import", "font-face", "animate", "\\"):
				self.assertNotIn(bad, out, hostile)

	def test_colours_survive_next_to_things_that_go(self):
		out = cleaned("<style>/* logo */ @charset 'utf-8'; @import '//evil.example/a.css'; .m, #n > path { fill: #0f766e; behavior: url(x) }</style>")
		self.assertIn("<style>.m, #n &gt; path{fill:#0f766e}</style>", out)
		self.assertNotIn("evil", out)

	def test_text_cannot_break_out(self):
		out = cleaned("<text>&lt;script&gt;alert(1)&lt;/script&gt; <a href='x'>Ali</a> &amp; Co</text>")
		self.assertNotIn("<script", out)
		self.assertIn("&lt;script&gt;", out)
		self.assertIn("&amp; Co", out)

	def test_tricks_and_broken_files_are_refused(self):
		laughs = b'<!DOCTYPE svg [<!ENTITY a "ha"><!ENTITY b "&a;&a;">]>' + wrap("<text>&b;</text>")
		copies = "".join(f'<g id="a{i}">' + f'<use href="#a{i + 1}"/>' * 10 + "</g>" for i in range(8)) + '<g id="a8"><rect/></g>'
		chain = "".join(f'<g id="a{i}"><use href="#a{i + 1}"/></g>' for i in range(5000))
		for data, message in (
			(laughs, "shortcuts"),
			(wrap(copies), "too many parts"),
			(wrap(chain), "too many parts"),
			(wrap('<g id="a"><use href="#a"/></g>'), "refers to itself"),
			(wrap("<rect/>", 'width="100%"'), "how large"),
			(wrap("<rect/>", 'viewBox="0 0 9000 1"'), "too narrow"),
			(wrap("<script>alert(1)</script>"), "no drawing"),
			(b"<svg><path", "damaged"),
			(LOGO.encode("utf-16"), "UTF-8"),
			(b"<svg>" + b" " * svg.MAX_BYTES, "larger than 1 MB"),
		):
			with self.assertRaisesRegex(svg.SvgError, message):
				svg.clean(data)

	def test_drawing_programs(self):
		"""An old doctype, units, editor data, a stored picture and copied symbols."""
		picture = base64.b64encode(image_bytes(20, 20)).decode()
		text = (
			'<?xml version="1.0" encoding="utf-8"?><!-- Generator --><!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'
			+ wrap(
				'<sodipodi:namedview xmlns:sodipodi="http://sodipodi.example"/><symbol id="s"><circle r="4"/></symbol><use xlink:href="#s"/>'
				f'<image width="5" height="5" xlink:href="data:image/png;base64,{picture}"/><switch><g><path d="M0 0"/></g></switch>',
				'width="10mm" height="5mm"',
			).decode()
		)
		self.assertTrue(svg.looks_like(text.encode()))
		out = svg.clean(text.encode())
		result = out["data"].decode()
		self.assertEqual((out["width"], out["height"]), (1200, 600))
		self.assertIn('viewBox="0 0 37.7953 18.8976"', result)
		self.assertIn('href="#s"', result)
		self.assertIn("data:image/png;base64,", result)
		self.assertNotIn("sodipodi", result)


class TestReadFont(unittest.TestCase):
	def test_the_file_says_what_it_is(self):
		for flavor in (None, "woff", "woff2"):
			info = own_fonts.read(make_font(weight=700, italic=True, flavor=flavor))
			self.assertEqual((info["family"], info["weight"], info["style"], info["arabic"]), ("Oasis Brand", "700", "italic", False))
			self.assertTrue(info["data"].startswith(b"wOF2"))

	def test_letters(self):
		arabic = own_fonts.read(make_font(letters=LATIN + own_fonts.ARABIC))
		both = own_fonts.read(make_font(letters=LATIN + own_fonts.ARABIC + own_fonts.URDU))
		self.assertEqual((arabic["arabic"], arabic["urdu"], both["urdu"]), (True, False, True))

	def test_names_are_safe_in_css(self):
		self.assertEqual(own_fonts.read(make_font(family="Bad';}*{x:y"))["family"], "Bad x y")

	def test_refused(self):
		good = make_font()
		for data, message in (
			(make_font(embedding=2), "doesn't allow it on websites"),
			(make_font(letters="!?"), "no Latin or Arabic"),
			(good[: len(good) // 2], "damaged"),
			(b"<html>", "isn't a font"),
			(b"wOF2" + b"\0" * 12 + b"\xff\xff\xff\xff" + b"\0" * 40, "too large"),
			(b"\x00\x01\x00\x00" + b"\0" * own_fonts.MAX_BYTES, "larger than 5 MB"),
		):
			with self.assertRaisesRegex(own_fonts.FontError, message):
				own_fonts.read(data)


class TestOnTheWebsite(PublishingCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def add_font(self, **kw) -> str:
		return own_fonts.add(make_font(**kw), "oasis.ttf")

	def use_font(self, families: str):
		theme = frappe.get_doc("Studio Theme", frappe.db.get_value("Studio Website", self.website, "theme"))
		tokens = json.loads(theme.tokens)
		tokens["type"]["families"]["heading"] = families
		theme.tokens = json.dumps(tokens)
		theme.save(ignore_permissions=True)

	def logo(self, field="organization_logo"):
		asset = media.create_asset(LOGO.replace("<path", "<script>alert(1)</script><path").encode(), "logo.svg", alt="Oasis", website=self.website)
		doc = frappe.get_doc("Studio Website", self.website)
		doc.set(field, asset.name)
		doc.save(ignore_permissions=True)
		return asset

	def test_an_svg_is_kept_only_in_its_safe_form(self):
		asset = self.logo()
		self.assertEqual((asset.mime, len(asset.derivatives), asset.derivatives[0].format), ("image/svg+xml", 1, "svg"))
		original = frappe.get_doc("File", asset.file)
		self.assertTrue(original.is_private)
		self.assertNotIn("script", str(original.get_content()))
		res = preview_media(asset.name)
		self.assertEqual((res.status_code, res.mimetype), (200, "image/svg+xml"))
		self.assertIn("sandbox", res.headers["Content-Security-Policy"])
		frappe.set_user("Guest")
		self.assertEqual(preview_media(asset.name).status_code, 404)

	def test_text_in_a_drawing_gets_a_note(self):
		words = media.create_asset(wrap("<text>Oasis</text>"), "words.svg", website=self.website)
		self.assertIn("outlines", media.asset_payload(words)["note"])
		self.assertIsNone(media.asset_payload(self.logo())["note"])

	def test_a_picture_can_become_an_svg_and_back(self):
		asset = media.create_asset(image_bytes(900, 600), "a.png", website=self.website)
		media.replace_asset(asset, LOGO.encode(), "a.svg")
		sha = asset.derivatives[0].sha256
		self.assertTrue(media.private_path(sha).endswith(".svg"))
		media.replace_asset(asset, image_bytes(900, 600), "a.png")
		self.assertEqual(asset.mime, "image/png")
		self.assertRaises(media.MediaError, media.read_private, sha)

	def test_visitors_get_the_svg_logo_and_icon(self):
		self.logo("favicon")
		self.publish("icon")
		html = html_of(serve("/")).decode()
		url = re.search(r'<link rel="icon" type="image/svg\+xml" href="(/files/studio/a/[0-9a-f]{64}\.svg)">', html)[1]
		with open(path_for(url), "rb") as f:
			self.assertNotIn(b"script", f.read())

	def test_a_font_family_is_collected_from_its_files(self):
		name = self.add_font()
		self.assertEqual(self.add_font(weight=700), name)
		self.add_font(weight=700, letters=LATIN + "é")
		doc = frappe.get_doc("Studio Font", name)
		self.assertEqual([f.weight for f in doc.files], ["400", "700"], "the same weight is replaced")
		self.assertEqual(doc.confirmed_by, "Administrator")
		with attempt(self, own_fonts.FontError):
			self.add_font(family="Inter")

	def test_visitors_get_the_own_font_and_keep_it(self):
		name = self.add_font(family="Keep Me")
		self.use_font("'Keep Me', sans-serif")
		self.assertEqual(fonts.missing(json.loads(frappe.get_all("Studio Theme", pluck="tokens")[0])), [])
		publication = self.publish("font")
		html = html_of(serve("/")).decode()
		url = re.search(r'rel="preload" as="font"[^>]*href="(/files/studio/a/[0-9a-f]{64}\.woff2)"', html)[1]
		with attempt(self, frappe.ValidationError):
			frappe.delete_doc("Studio Font", name)
		self.use_font("system-ui, sans-serif")
		sha = frappe.get_doc("Studio Font", name).files[0].sha256
		frappe.delete_doc("Studio Font", name)
		self.assertRaises(media.MediaError, media.read_private, sha)
		with open(path_for(url), "rb") as f:
			self.assertTrue(f.read().startswith(b"wOF2"))
		self.assertEqual(engine.verify_integrity(frappe.get_doc("Studio Publication", publication)), [])

	def test_draft_fonts_are_private(self):
		name = self.add_font(family="Secret Sans")
		sha = frappe.get_doc("Studio Font", name).files[0].sha256
		self.use_font("'Secret Sans', sans-serif")
		get = lambda user: (frappe.set_user(user), StudioPreviewRenderer(f"studio-preview/font/{sha}").render())[1]
		self.assertEqual((get("Administrator").status_code, get("Administrator").mimetype), (200, "font/woff2"))
		self.assertEqual(get("Guest").status_code, 404)
		self.assertEqual(StudioPreviewRenderer("studio-preview/font/" + "0" * 64).render().status_code, 404)

	def test_a_client_reviewing_sees_the_font_and_no_other(self):
		from abenext_studio.api import reviews

		name = self.add_font(family="Review Sans")
		sha = frappe.get_doc("Studio Font", name).files[0].sha256
		self.use_font("'Review Sans', sans-serif")
		link = frappe.get_all("Studio Review Link", pluck="name", limit=1) or None
		if not link:
			reviews.create_link("Client")
			link = frappe.get_all("Studio Review Link", pluck="name", limit=1)
		base = review.path_for(link[0])
		frappe.set_user("Guest")
		home = frappe.db.get_value("Studio Website", self.website, "home_page")

		def visit(path, **args):
			frappe.form_dict.update(args)
			try:
				return review.StudioReviewRenderer(path.strip("/")).render()
			finally:
				for key in args:
					frappe.form_dict.pop(key, None)

		html = visit(f"{base}/page/{home}").get_data(as_text=True)
		signature = re.search(rf"/font/{sha}\?s=([0-9a-f]+)", html)[1]
		self.assertEqual(visit(f"{base}/font/{sha}", s=signature).status_code, 200)
		self.assertEqual(visit(f"{base}/font/{sha}").status_code, 404)

	def test_an_arabic_font_without_urdu_letters_is_completed(self):
		self.add_font(family="Gulf Sans", letters=LATIN + own_fonts.ARABIC)
		families = {r: "'Gulf Sans', sans-serif" for r in ("body", "heading", "mono")}
		tokens = {"type": {"families": families}}
		self.assertIsNone(LANGUAGES["Arabic"].companion(tokens))
		self.assertEqual(LANGUAGES["Urdu"].companion(tokens), "Noto Nastaliq Urdu")

	def test_only_designers_change_fonts(self):
		name = self.add_font()
		for user in ("dm-content@example.com",):
			if not frappe.db.exists("User", user):
				continue
			frappe.set_user(user)
			with attempt(self, frappe.PermissionError):
				branding.upload_fonts(confirmed=1)
			with attempt(self, frappe.PermissionError):
				branding.delete_font(name)
		frappe.set_user("Administrator")
		with self.assertRaisesRegex(frappe.ValidationError, "licence"):
			branding.upload_fonts()
