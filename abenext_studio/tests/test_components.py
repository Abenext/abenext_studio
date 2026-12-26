"""Milestone 1.3: component and animation registries, schemas, field-level roles, rendering, previews,
and the Juniper Bakery engine-independence check (C4).

Like test_data_model, these tests delete and recreate the site's Studio website: run them on a test site.
"""

import json
import os
import re
import shutil
import tempfile

import frappe

from abenext_studio.api import components as components_api
from abenext_studio.api import pages as pages_api
from abenext_studio.engine import preview_tokens, semver
from abenext_studio.engine import schema as S
from abenext_studio.engine.css_check import check_css, check_js, component_scope
from abenext_studio.engine.registry import build, get_registry
from abenext_studio.engine.render import render_page
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.engine.sanitize import sanitize_rich_text
from abenext_studio.engine.sections import SectionValidationError
from abenext_studio.samples.loader import install as install_sample
from abenext_studio.tests.test_data_model import StudioTestCase, attempt, reset_website

ENGINE_COMPONENTS = frappe.get_app_path("abenext_studio", "components")
ENGINE_PRESETS = frappe.get_app_path("abenext_studio", "motion", "presets")
EXPECTED_COMPONENTS = {
	"collection.product-detail",
	"collection.products",
	"content.ticker",
	"content.value-strip",
	"hero.collage",
	"hero.blueprint",
	"content.capabilities",
	"showcase.close-up",
	"content.picture-rows",
	"media.gallery",
	"site.header", "site.footer", "hero.split", "features.grid", "cards.list", "cta.band",
	"content.rich-text", "content.stats", "media.image", "collection.cards", "collection.detail",
	"nav.header-mega", "nav.footer-columns", "timeline.progress", "content.split-list",
	"hero.product-stage", "features.service-grid", "showcase.app-demo-tabs", "form.enquiry", "collection.case-study-explorer",
	"hero.ecosystem", "hero.page", "cards.icon-grid", "content.two-panels", "content.problem-outcome", "content.faq",
	"nav.related-links", "form.site-search",
}  # fmt: skip
EXPECTED_PRESETS = {
	"reveal", "hover-lift", "counter", "rotator", "marquee", "path-draw", "scene-cycle", "demo-sequence",
}  # fmt: skip

# Identifiers that must never appear in a website that isn't Abenext's own (C4).
LEAK_PATTERNS = re.compile(
	r"abenext|\babx[-_]|design\s?360|threads\s?co|thethreadsco|ventureforce|\bvfg\b|erpnext", re.I
)
# Engine-served static files still live under the app's asset path in draft previews. Publishing
# (Milestone 1.4) rewrites them to content-addressed URLs; until then this one prefix is allowed.
ALLOWED_ASSET_PREFIX = "/assets/abenext_studio/"


class TestVersions(StudioTestCase):
	def test_semver(self):
		self.assertTrue(semver.satisfies("1.4.2", ">=1.0.0 <2.0.0"))
		self.assertFalse(semver.satisfies("2.0.0", ">=1.0.0 <2.0.0"))
		self.assertTrue(semver.satisfies("1.9.0", "^1.2"))
		self.assertFalse(semver.satisfies("1.1.0", "^1.2"))
		self.assertTrue(semver.satisfies("1.2.9", "~1.2.3"))
		self.assertFalse(semver.satisfies("1.3.0", "~1.2.3"))
		self.assertTrue(semver.satisfies("0.3.1", "^0.3"))
		self.assertFalse(semver.satisfies("0.4.0", "^0.3"))
		with self.assertRaises(semver.VersionError):
			semver.parse("1.0")


class TestRegistry(StudioTestCase):
	def test_engine_registry_is_complete_and_clean(self):
		reg = build()
		self.assertEqual(reg.problems, [], json.dumps(reg.problems, indent=1))
		self.assertEqual({cid for (cid, _m) in reg.components}, EXPECTED_COMPONENTS)
		self.assertEqual(set(reg.presets), EXPECTED_PRESETS)
		for comp in reg.list_latest():
			for prop, sub in comp.props_schema["properties"].items():
				self.assertIn(sub.get("x-role"), ("content", "design"), f"{comp.id}.{prop}")
			# defaults render-ready: valid against the schemas
			d = comp.default_section()
			self.assertEqual(S.validate(d["props"], comp.props_schema, "props"), [], comp.id)

	def _bad(self, mutate, files=None):
		"""Copy cta.band into a temp folder, apply a change, build, and return that component's errors."""
		tmp = tempfile.mkdtemp()
		try:
			folder = os.path.join(tmp, "cta.band")
			shutil.copytree(os.path.join(ENGINE_COMPONENTS, "cta.band"), folder)
			with open(os.path.join(folder, "component.json")) as f:
				manifest = json.load(f)
			mutate(manifest)
			with open(os.path.join(folder, "component.json"), "w") as f:
				json.dump(manifest, f)
			for name, content in (files or {}).items():
				with open(os.path.join(folder, name), "w") as f:
					f.write(content)
			if manifest.get("id") and manifest["id"] != "cta.band" and isinstance(manifest["id"], str):
				os.rename(folder, os.path.join(tmp, manifest["id"]))
			reg = build(
				component_sources=[("test_pack", tmp)], preset_sources=[("abenext_studio", ENGINE_PRESETS)]
			)
			self.assertEqual(reg.components, {}, "an invalid component must not be registered")
			self.assertEqual(len(reg.problems), 1)
			return " | ".join(reg.problems[0]["errors"])
		finally:
			shutil.rmtree(tmp)

	def test_invalid_manifests_are_rejected_with_clear_errors(self):
		def drop_role(m):
			del m["props_schema"]["properties"]["heading"]["x-role"]

		def no_max(m):
			del m["props_schema"]["properties"]["heading"]["maxLength"]

		def bad_preset(m):
			m["animations"]["targets"]["entrance"]["allowed"] = ["explode"]

		def bad_version(m):
			m["version"] = "1.0"

		def future_engine(m):
			m["engine"] = ">=2.0.0"

		def unknown_key(m):
			m["script"] = "alert(1)"

		def free_style(m):
			m["style_schema"]["properties"]["padding"] = {"type": "integer", "maximum": 400}

		def bad_default(m):
			m["defaults"]["props"]["heading"] = "x" * 500

		def missing_dep(m):
			m["requires"] = {"components": ["site.nothing@^1"]}

		cases = [
			(drop_role, None, "x-role"),
			(no_max, None, "needs maxLength"),
			(bad_preset, None, "'explode' isn't installed"),
			(bad_version, None, "version must be like 1.0.0"),
			(future_engine, None, "needs engine"),
			(unknown_key, None, "unknown keys: script"),
			(free_style, None, "must be a choice"),
			(bad_default, None, "defaults"),
			(missing_dep, None, "isn't installed"),
			(
				lambda m: None,
				{"style.css": ".other-thing { color: var(--stu-ink); }"},
				"must start with .stu-c-cta-band",
			),
			(lambda m: None, {"style.css": ".stu-c-cta-band { color: #ff0000; }"}, "theme colour tokens"),
			(
				lambda m: None,
				{"style.css": ".stu-c-cta-band { background: url(https://x.test/a.png); }"},
				"external resources",
			),
			(lambda m: None, {"style.css": "@import 'x.css';"}, "isn't allowed"),
			(lambda m: None, {"template.html": "{% include 'other.html' %}"}, "isn't allowed"),
			(lambda m: None, {"template.html": "{% if %}"}, "syntax error"),
			(
				lambda m: None,
				{"behaviour.js": 'StudioComponents.register("cta.band", function (el) { fetch("/x"); });'},
				"network requests",
			),
			(lambda m: None, {"behaviour.js": "eval('1')"}, "eval()"),
		]
		for mutate, files, expected in cases:
			errors = self._bad(mutate, files)
			self.assertIn(expected, errors, f"expected '{expected}' in: {errors}")

	def test_one_implementation_per_major(self):
		tmp = tempfile.mkdtemp()
		try:
			shutil.copytree(os.path.join(ENGINE_COMPONENTS, "cta.band"), os.path.join(tmp, "cta.band"))
			reg = build(
				component_sources=[("abenext_studio", ENGINE_COMPONENTS), ("other_pack", tmp)],
				preset_sources=[("abenext_studio", ENGINE_PRESETS)],
			)
			self.assertIn("already provided by abenext_studio", json.dumps(reg.problems))
			self.assertEqual(reg.get("cta.band", 1).app, "abenext_studio")
		finally:
			shutil.rmtree(tmp)

	def test_hook_registration(self):
		"""Apps add components through the studio_components hook (trusted code packs)."""
		from abenext_studio.engine import registry as registry_module

		tmp = tempfile.mkdtemp()
		pack = os.path.join(tmp, "studio_pack", "studio_pack", "components", "promo.band")
		shutil.copytree(os.path.join(ENGINE_COMPONENTS, "cta.band"), pack)
		with open(os.path.join(pack, "component.json")) as f:
			m = json.load(f)
		m["id"] = "promo.band"
		with open(os.path.join(pack, "component.json"), "w") as f:
			json.dump(m, f)
		for name in ("template.html", "style.css"):
			with open(os.path.join(pack, name)) as f:
				text = f.read().replace("stu-c-cta-band", "stu-c-promo-band")
			with open(os.path.join(pack, name), "w") as f:
				f.write(text)
		originals = (frappe.get_installed_apps, frappe.get_hooks, frappe.get_app_path)

		def apps(*a, **k):
			return [*originals[0](*a, **k), "studio_pack"]

		def hooks(hook=None, default=None, app_name=None):
			if app_name == "studio_pack":
				return {"studio_components": ["studio_pack/components", "../../etc"]}.get(hook, [])
			return originals[1](hook, default, app_name)

		def app_path(app, *parts):
			if app == "studio_pack":
				return os.path.join(tmp, "studio_pack", "studio_pack", *parts)
			return originals[2](app, *parts)

		frappe.get_installed_apps, frappe.get_hooks, frappe.get_app_path = apps, hooks, app_path
		try:
			sources = registry_module._sources("studio_components", "components")
			reg = build(component_sources=sources)
		finally:
			frappe.get_installed_apps, frappe.get_hooks, frappe.get_app_path = originals
			shutil.rmtree(tmp)
		self.assertEqual(
			[a for a, _p in sources].count("studio_pack"), 1, "paths outside the app are ignored"
		)
		self.assertEqual(reg.problems, [], json.dumps(reg.problems))
		self.assertEqual(reg.get("promo.band", 1).app, "studio_pack")


class TestSchemaAndSafety(StudioTestCase):
	def test_builtin_types(self):
		comp = get_registry().latest("hero.split")
		bad = {
			"heading": "Hi",
			"primary_cta": {"label": "Go", "target": {"type": "url", "url": "javascript:alert(1)"}},
			"image": {"src": "/private/files/secret.png", "alt": "x"},
		}
		errors = " | ".join(S.validate(bad, comp.props_schema, "props"))
		self.assertIn("props.primary_cta.target.url", errors)
		self.assertIn("private files can't be used", errors)
		errors = " | ".join(
			S.validate({"heading": "Hi", "image": {"src": "/files/a.png"}}, comp.props_schema, "props")
		)
		self.assertIn("describe the image, or mark it as decorative", errors)
		errors = " | ".join(S.validate({"heading": "Hi", "surprise": 1}, comp.props_schema, "props"))
		self.assertIn("props.surprise: isn't a known setting", errors)

	def test_rich_text_sanitiser(self):
		html = '<p onclick="x()">Hi <script>alert(1)</script><a href="javascript:alert(1)">bad</a> <a href="https://ok.example.com">ok</a><img src=x onerror=y><style>p{}</style></p>'
		out = sanitize_rich_text(html)
		for bad in ("<script", "onclick", "javascript:", "<img", "onerror", "<style"):
			self.assertNotIn(bad, out)
		self.assertIn('href="https://ok.example.com"', out)

	def test_css_and_js_checks(self):
		scope, label, kf = component_scope("hero.split")
		ok = ".stu-c-hero-split__a { color: var(--stu-ink); } @media (max-width: 600px) { .stu-c-hero-split--v-x .stu-c-hero-split__b { gap: 4px; } } @keyframes stu-c-hero-split-pulse { from { opacity: 0; } to { opacity: 1; } }"
		self.assertEqual(check_css(ok, scope_selector=scope, scope_label=label, keyframe_prefix=kf), [])
		self.assertTrue(
			check_css(
				"@keyframes pulse { to { opacity: 1 } }",
				scope_selector=scope,
				scope_label=label,
				keyframe_prefix=kf,
			)
		)
		self.assertTrue(
			check_css(
				".stu-c-hero-split, body { margin: 0 }",
				scope_selector=scope,
				scope_label=label,
				keyframe_prefix=kf,
			)
		)
		self.assertTrue(
			check_js(
				'StudioMotion.register("x", {}); document.cookie;', must_register='StudioMotion.register("x"'
			)
		)


class TestSectionsAgainstRegistry(StudioTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("dm-designer@example.com")
		page = pages_api.create_page("Components " + frappe.generate_hash(length=6).lower())
		self.page = page

	def save(self, sections, rev=None):
		return pages_api.save_page(self.page["name"], rev or self.page["draft_rev"], {"sections": sections})

	def test_new_section_gets_defaults_and_version(self):
		r = self.save([{"component": "features.grid"}])
		s = r["sections"][0]
		comp = get_registry().latest("features.grid")
		self.assertEqual(s["component_version"], comp.version)
		self.assertEqual(s["variant"], "cards")
		self.assertEqual(len(s["props"]["items"]), 3)

	def test_invalid_settings_report_field_paths(self):
		bad = [
			{"component": "hero.split", "props": {"heading": "x" * 200}},
			{"component": "cta.band", "props": {"heading": "Hi"}, "variant": "diagonal"},
			{"component": "content.stats", "props": {"stats": [{"value": "12abc", "label": "x"}]}},
			{"component": "cards.list", "props": {}, "style": {"columns": "7"}},
			{
				"component": "hero.split",
				"props": {"heading": "Hi"},
				"animation": {"entrance": {"preset": "rotator"}},
			},
			{
				"component": "hero.split",
				"props": {"heading": "Hi"},
				"animation": {"entrance": {"preset": "reveal", "options": {"duration": 99999}}},
			},
			{
				"component": "hero.split",
				"props": {"heading": "Hi"},
				"responsive": {"hide_on_mobile": ["heading"]},
			},
			{"component": "nothing.here"},
		]
		with attempt(self, SectionValidationError):
			self.save(bad)
		paths = [(e["idx"], e["path"]) for e in frappe.local.response["studio_errors"]]
		for expected in [
			(1, "props.heading"), (2, "variant"), (3, "props.stats[0].value"), (4, "style.columns"),
			(5, "animation.entrance.preset"), (6, "animation.entrance.options.duration"),
			(7, "responsive.hide_on_mobile"), (8, "component"),
		]:  # fmt: skip
			self.assertIn(expected, paths)

	def test_links_must_point_inside_the_website(self):
		with attempt(self, SectionValidationError):
			self.save(
				[
					{
						"component": "cta.band",
						"props": {
							"heading": "Hi",
							"primary_cta": {"label": "Go", "target": {"type": "page", "page": "not-a-page"}},
						},
					}
				]
			)

	def test_rich_text_sanitised_on_save(self):
		r = self.save(
			[{"component": "content.rich-text", "props": {"body": "<p>Hi<script>alert(1)</script></p>"}}]
		)
		self.assertEqual(r["sections"][0]["props"]["body"], "<p>Hialert(1)</p>")

	def test_unavailable_component_is_kept_but_frozen(self):
		r = self.save([{"component": "cta.band", "props": {"heading": "Hi"}}])
		sid = r["sections"][0]["section_id"]
		frappe.db.set_value("Studio Page Section", {"section_id": sid}, "component", "retired.thing")
		r2 = pages_api.save_page(self.page["name"], r["draft_rev"], {"seo_title": "Still saves"})
		self.assertEqual(r2["sections"][0]["component"], "retired.thing")
		html = render_page(frappe.get_doc("Studio Page", self.page["name"])).html
		self.assertIn("Unavailable component", html)
		frappe.set_user("dm-content@example.com")
		sections = r2["sections"]
		sections[0]["props"] = {"heading": "Changed"}
		with attempt(self, frappe.PermissionError):
			pages_api.save_page(self.page["name"], r2["draft_rev"], {"sections": sections})

	def test_field_level_roles(self):
		r = self.save([{"component": "site.footer"}])
		frappe.set_user("dm-content@example.com")
		sections = r["sections"]
		sections[0]["props"]["blurb"] = "Edited by content"
		r2 = pages_api.save_page(self.page["name"], r["draft_rev"], {"sections": sections})
		self.assertEqual(r2["sections"][0]["props"]["blurb"], "Edited by content")
		sections = r2["sections"]
		sections[0]["props"]["show_contact"] = False
		with attempt(self, frappe.PermissionError) as ctx:
			pages_api.save_page(self.page["name"], r2["draft_rev"], {"sections": sections})
		self.assertIn("props.show_contact", str(ctx.exception))
		sections = r2["sections"]
		sections[0]["props"]["show_contact"] = True
		sections[0]["responsive"] = {"hide_on_mobile": []}
		sections[0]["animation"] = {}
		frappe.set_user("dm-designer@example.com")
		r3 = pages_api.save_page(
			self.page["name"],
			r2["draft_rev"],
			{"sections": [{**sections[0], "props": {**sections[0]["props"], "show_contact": False}}]},
		)
		self.assertFalse(r3["sections"][0]["props"]["show_contact"])

	def test_add_section_api(self):
		r = components_api.add_section(self.page["name"], self.page["draft_rev"], "hero.split", "centered", 0)
		self.assertEqual(r["page"]["sections"][0]["variant"], "centered")
		self.assertEqual(r["page"]["sections"][0]["section_id"], r["section_id"])
		r2 = components_api.add_section(self.page["name"], r["page"]["draft_rev"], "cta.band")
		self.assertEqual([s["component"] for s in r2["page"]["sections"]], ["hero.split", "cta.band"])
		frappe.set_user("dm-content@example.com")
		with self.assertRaises(frappe.PermissionError):
			components_api.add_section(self.page["name"], r2["page"]["draft_rev"], "cta.band")


class TestApis(StudioTestCase):
	def test_library_apis(self):
		frappe.set_user("dm-content@example.com")
		lib = components_api.list_components()
		self.assertEqual({c["id"] for c in lib["components"]}, EXPECTED_COMPONENTS)
		self.assertNotIn("problems", lib)
		schema = components_api.get_component_schema("hero.split")
		self.assertEqual(schema["roles"]["heading"], "content")
		self.assertIn("rotator", schema["animations"]["words"]["allowed"])
		presets = components_api.list_presets()
		self.assertEqual({p["id"] for p in presets}, EXPECTED_PRESETS)
		self.assertTrue(next(p for p in presets if p["id"] == "rotator")["loops"])
		check = components_api.validate_section("cta.band", props={"heading": ""})
		self.assertFalse(check["valid"])
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			components_api.list_components()


class TestJuniperBakery(StudioTestCase):
	"""C4: an unrelated website renders from generic components only, with no Abenext identifiers."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.result = install_sample("juniper_bakery")
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def rendered(self):
		for key, name in self.result["pages"].items():
			yield key, render_page(frappe.get_doc("Studio Page", name))

	def test_installs_idempotently(self):
		again = install_sample("juniper_bakery")
		self.assertEqual(again["pages"], self.result["pages"])
		home = frappe.get_doc("Studio Page", self.result["pages"]["home"])
		self.assertEqual(len(home.sections), 9)

	def test_every_page_renders_from_registered_components(self):
		for key, page in self.rendered():
			self.assertEqual(page.problems, [], key)
			self.assertNotIn("Unavailable component", page.html, key)
			self.assertIn('<main id="main"', page.html)
			self.assertEqual(page.html.count("<h1"), 1, f"{key}: one main heading")

	def test_no_abenext_identifiers_in_output(self):
		for key, page in self.rendered():
			text = page.html.replace(ALLOWED_ASSET_PREFIX, "/assets/")
			leaks = sorted({m.group(0) for m in LEAK_PATTERNS.finditer(text)})
			self.assertEqual(leaks, [], f"{key} page leaks: {leaks}")
			self.assertNotIn("/images/abenext", page.html)
			self.assertIn("#9a3a18", page.html)  # Juniper's own brand colour reached the page

	def test_output_safety(self):
		for key, page in self.rendered():
			html = page.html
			self.assertNotRegex(html, r"<script(?![^>]*nonce=)", key)
			self.assertNotRegex(html, r"<style(?![^>]*nonce=)", key)
			self.assertNotRegex(html, r"\sstyle=\"", key)  # no inline style attributes (CSP)
			self.assertNotRegex(html, r"\son[a-z]+=", key)  # no inline event handlers
			self.assertNotRegex(html, r"<(?:script|link)[^>]+(?:src|href)=\"https?://", key)
			self.assertIn('<meta name="robots" content="noindex, nofollow">', html)
			self.assertEqual(html.count(f'nonce="{page.nonce}"'), 3)

	def test_motion_is_data_not_code(self):
		_key, page = next(self.rendered())
		opts = re.findall(r'data-stu-opts="([^"]*)"', page.html)
		self.assertTrue(opts)
		for raw in opts:
			value = json.loads(raw.replace("&#34;", '"'))
			self.assertIsInstance(value, dict)
		self.assertIn('data-stu-anim="rotator"', page.html)
		self.assertIn('data-stu-anim="counter"', page.html)
		self.assertNotIn('data-stu-anim="marquee"', page.html)
		self.assertNotIn('StudioMotion.register("marquee"', page.html)  # only presets in use are shipped

	def test_preview_access_and_headers(self):
		name = self.result["pages"]["home"]
		frappe.set_user("Guest")
		resp = StudioPreviewRenderer(f"studio-preview/page/{name}").render()
		self.assertEqual(resp.status_code, 404)
		frappe.set_user("dm-content@example.com")
		r = StudioPreviewRenderer(f"studio-preview/page/{name}")
		self.assertTrue(r.can_render())
		self.assertEqual(r.render().status_code, 404, "a draft preview needs a signed link")
		frappe.form_dict["t"] = preview_tokens.make("draft", name)
		resp = r.render()
		frappe.form_dict.pop("t", None)
		self.assertEqual(resp.status_code, 200)
		self.assertIn("no-store", resp.headers["Cache-Control"])
		self.assertIn("noindex", resp.headers["X-Robots-Tag"])
		csp = resp.headers["Content-Security-Policy"]
		self.assertIn("frame-ancestors 'self'", csp)
		self.assertIn("default-src 'none'", csp)
		self.assertEqual(StudioPreviewRenderer("studio-preview/page/nope").render().status_code, 404)
		self.assertEqual(StudioPreviewRenderer("studio-preview/motion/reveal").render().status_code, 200)
		self.assertEqual(
			StudioPreviewRenderer("studio-preview/component/hero.split").render().status_code, 200
		)
		self.assertFalse(StudioPreviewRenderer("studio/pages").can_render())
