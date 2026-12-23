"""2.11: Arabic and Urdu websites (R88). Direction, fixed words, letters, and English websites that stay as they were."""

import glob
import gzip
import os
import re
import unittest

import frappe

from abenext_studio.engine import fonts, language
from abenext_studio.engine import publish as engine
from abenext_studio.engine.routing import LATIN, slugify
from abenext_studio.tests.test_publishing import PublishingCase, html_of, serve

APP = os.path.dirname(os.path.dirname(__file__))
AR, UR = language.LANGUAGES["Arabic"], language.LANGUAGES["Urdu"]


def read(pattern):
	for path in sorted(glob.glob(os.path.join(APP, pattern))):
		with open(path, encoding="utf-8") as f:
			yield os.path.relpath(path, APP), f.read()


def theme(body, heading=None):
	mono = "'JetBrains Mono', monospace"
	return {"type": {"families": {"body": body, "heading": heading or body, "mono": mono}}}


class TestWords(unittest.TestCase):
	def test_every_fixed_word_has_a_translation(self):
		used = set()
		for _path, text in read("components/*/template.html"):
			used |= set(re.findall(r'word\("([^"]+)"\)', text))
		for _path, text in read("e[n]gine/*.py"):
			used |= set(re.findall(r'lang\.word\(["\']([^"\']+)["\']\)', text))
		for _path, text in read("api/forms.py"):
			used |= set(re.findall(r'\bword\("([^"]+)"\)', text))
		self.assertGreater(len(used), 25)
		self.assertEqual(sorted(used - set(language.WORDS)), [])

	def test_every_script_word_has_a_translation(self):
		used = set()
		for pattern in ("components/*/behaviour.js", "runtime/forms.js", "motion/core.js"):
			for _path, text in read(pattern):
				for call in re.findall(r"\bword\((.+?)\)[;.,: )]", text):
					used |= set(re.findall(r'"([^"]+)"', call))
		self.assertEqual(used, set(language.SCRIPT_WORDS))

	def test_translations_are_complete(self):
		for text, pair in {**language.WORDS, **language.SCRIPT_WORDS}.items():
			self.assertEqual(len(pair), 2, text)
			for value in pair:
				self.assertRegex(value, "[\u0600-\u06ff]", text)
				self.assertEqual(re.findall(r"\{\d\}", value), re.findall(r"\{\d\}", text), text)

	def test_an_unknown_word_or_language_is_english(self):
		self.assertEqual(AR.word("Something new"), "Something new")
		self.assertIs(language.of(frappe._dict(language="Klingon")), language.ENGLISH)
		self.assertIs(language.of(None), language.ENGLISH)


class TestLetters(unittest.TestCase):
	def test_the_brand_font_stays_first(self):
		t = AR.tokens(theme("'Inter', system-ui, sans-serif"))["type"]["families"]
		self.assertEqual(t["body"], "'Inter', 'Cairo', system-ui, sans-serif")
		self.assertIn("'Noto Nastaliq Urdu'", UR.tokens(theme("'Inter', sans-serif"))["type"]["families"]["heading"])

	def test_a_font_with_arabic_letters_needs_no_other(self):
		own = theme("'Tajawal', sans-serif")
		self.assertIsNone(AR.companion(own))
		self.assertEqual(AR.tokens(own)["type"]["families"]["body"], "'Tajawal', sans-serif")
		self.assertEqual(AR.companion(theme("'Tajawal', sans-serif", "'Inter', sans-serif")), "Cairo")

	def test_english_is_left_alone(self):
		t = theme("'Inter', sans-serif")
		self.assertIs(language.ENGLISH.tokens(t), t)
		self.assertEqual((language.ENGLISH.companion(t), language.ENGLISH.stylesheets(t)), (None, []))
		self.assertEqual(language.ENGLISH.attributes, 'lang="en"')

	def test_nastaliq_gets_its_own_line_spacing(self):
		t = theme("'Inter', sans-serif")
		self.assertEqual(UR.stylesheets(t), ["rtl.css", "nastaliq.css"])
		self.assertEqual(AR.stylesheets(t), ["rtl.css"])
		self.assertEqual(UR.stylesheets(theme("'Noto Sans Arabic', sans-serif")), ["rtl.css"])

	def test_fonts_say_which_letters_they_have(self):
		arabic = {f["name"] for f in fonts.library() if "arabic" in f["scripts"]}
		self.assertTrue({"Cairo", "Tajawal", "Noto Nastaliq Urdu"} <= arabic)
		self.assertNotIn("Inter", arabic)


class TestAddresses(unittest.TestCase):
	def test_arabic_and_urdu_titles_give_addresses(self):
		self.assertEqual(slugify("من نحن"), "mn-nhn")
		self.assertEqual(slugify("ہمارے بارے میں"), "hmare-bare-myn")
		self.assertEqual(slugify("اتّصل بنا"), "atsl-bna")
		self.assertEqual(slugify("About us"), "about-us")

	def test_the_shell_uses_the_same_letters(self):
		path = os.path.join(os.path.dirname(APP), "frontend/src/lib/format.js")
		if not os.path.exists(path):
			self.skipTest("the shell's source isn't installed")
		with open(path, encoding="utf-8") as f:
			line = re.search(r"const LATIN = \{(.*?)\};", f.read()).group(1)
		self.assertEqual(dict(re.findall(r'(\S): "(\w+)"', line)), LATIN)


class TestSectionStyles(unittest.TestCase):
	def test_sections_use_start_and_end(self):
		"""Left and right are only for things that don't follow the reading direction."""
		allowed = {("components/nav.header-mega/style.css", "left: 50%")}
		rule = re.compile(r"(?<![\w-])((?:margin-|padding-|border-)?(?:left|right)(?:-width|-color)?\s*:\s*[^;}]+|(?:text-align|float)\s*:\s*(?:left|right))")
		found = set()
		for pattern in ("components/*/style.css", "runtime/base.css", "runtime/consent.css", "motion/core.css", "motion/presets/*.css"):
			for path, text in read(pattern):
				found |= {(path, m.strip()) for m in rule.findall(text)}
		self.assertEqual(found - allowed, set())


class TestPublishedLanguage(PublishingCase):
	def setUp(self):
		super().setUp()
		self.addCleanup(self.use, "English")

	def use(self, name):
		doc = frappe.get_doc("Studio Website", self.website)
		doc.language = name
		doc.save(ignore_permissions=True)

	def test_an_arabic_website(self):
		self.use("Arabic")
		name = self.publish("arabic")
		html = html_of(serve("/")).decode()
		self.assertIn('<html lang="ar" dir="rtl"', html)
		self.assertIn("تخطَّ إلى المحتوى", html)
		self.assertNotIn("Skip to content", html)
		with gzip.open(os.path.join(engine.publication_dir(self.website, frappe.db.get_value("Studio Publication", name, "seq")), "404.html.gz"), "rt", encoding="utf-8") as f:
			missing = f.read()
		self.assertIn("الصفحة غير موجودة", missing)
		self.assertNotIn("Page not found", missing)
		self.assertEqual(engine.read_manifest(frappe.get_doc("Studio Publication", name))["language"], "Arabic")
		self.assertEqual(language.current().name, "Arabic")

	def test_visitors_keep_the_published_language(self):
		self.publish("english")
		self.use("Urdu")
		self.assertEqual(language.current().name, "English", "the draft's language isn't live yet")

	def test_an_english_website_carries_nothing_of_it(self):
		self.publish("english")
		html = html_of(serve("/")).decode()
		self.assertIn('<html lang="en"', html)
		self.assertNotIn("dir=", html.split(">")[1])
		self.assertNotIn("stu-flip", html)
		self.assertNotIn("Cairo", html)
