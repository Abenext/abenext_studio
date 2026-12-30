"""Milestone 1.5: media library (private originals, WebP sizes, promotion at publish) and collections
(generated DocTypes with the D3 safeguards, records, collection sections and detail pages).

Destructive like the other Studio suites: run on a test site.
"""

import hashlib
import io
import json
import os
import re

import frappe
from PIL import Image, ImageDraw

from abenext_studio.api import content as content_api
from abenext_studio.api import media as media_api
from abenext_studio.api import publish as publish_api
from abenext_studio.engine import content, media
from abenext_studio.engine import publish as engine
from abenext_studio.engine.assets import path_for
from abenext_studio.engine.revisions import StudioConflictError
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.samples.loader import install as install_sample
from abenext_studio.tests.test_data_model import StudioTestCase, _user, attempt, reset_website
from abenext_studio.tests.test_publishing import html_of, serve

USERS_15 = {
	"dm-media@example.com": ["Media Manager"],
	"dm-outsider@example.com": ["Blogger"],
}
PUBLIC_MEDIA = re.compile(rb"/files/studio/a/([0-9a-f]{64})\.webp")


def image_bytes(w=1800, h=1200, fmt="PNG", color=(214, 64, 108), exif=None) -> bytes:
	im = Image.new("RGB", (w, h), (250, 247, 242))
	d = ImageDraw.Draw(im)
	d.ellipse((w // 4, h // 4, 3 * w // 4, 3 * h // 4), fill=color)
	d.rectangle((0, 0, w // 6, h), fill=(30, 41, 59))
	buf = io.BytesIO()
	kwargs = {"exif": exif} if exif is not None else {}
	im.save(buf, fmt, **kwargs)
	return buf.getvalue()


def preview_media(name, width=480):
	frappe.form_dict.w = str(width)
	try:
		return StudioPreviewRenderer(f"studio-preview/media/{name}").render()
	finally:
		frappe.form_dict.pop("w", None)


def wipe_content():
	frappe.set_user("Administrator")
	for ct in content.installed():
		frappe.db.delete(ct["doctype"])
	for name in frappe.get_all("Studio Asset", pluck="name"):
		frappe.flags.studio_deleting_website = True
		try:
			frappe.delete_doc("Studio Asset", name, force=True, ignore_permissions=True)
		finally:
			frappe.flags.studio_deleting_website = False


class ContentMediaCase(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for email, roles in USERS_15.items():
			_user(email, roles)
		wipe_content()
		content.install_standard()
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		engine.TEST_HOOKS.clear()
		wipe_content()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def upload(self, data=None, name="photo.png", alt="A pink circle on a cream background", **kw):
		asset = media.create_asset(data or image_bytes(**kw), name, alt=alt, website=self.website)
		return asset


class TestMediaPipeline(ContentMediaCase):
	def test_upload_keeps_the_original_private_and_makes_webp_sizes(self):
		asset = self.upload()
		self.assertEqual(
			(asset.width, asset.height, asset.status, asset.mime), (1800, 1200, "Ready", "image/png")
		)
		widths = [d.width for d in sorted(asset.derivatives, key=lambda d: d.width)]
		self.assertEqual(widths, [480, 960, 1600, 1800], "sizes never exceed the original")
		original = frappe.get_doc("File", asset.file)
		self.assertTrue(original.is_private)
		self.assertTrue(original.file_url.startswith("/private/files/"))
		for d in asset.derivatives:
			path = media.private_path(d.sha256)
			self.assertTrue(path.startswith(frappe.get_site_path("private")))
			with open(path, "rb") as f:
				data = f.read()
			self.assertEqual(hashlib.sha256(data).hexdigest(), d.sha256)
			with Image.open(io.BytesIO(data)) as im:
				self.assertEqual(im.format, "WEBP")
				self.assertEqual(im.size[0], d.width)
		self.assertFalse(
			any(
				name.startswith(asset.derivatives[0].sha256)
				for name in os.listdir(frappe.get_site_path("public", "files"))
			),
			"sizes aren't written to the public folder",
		)

	def test_sizes_drop_metadata_and_apply_orientation(self):
		exif = Image.Exif()
		exif[0x0112] = 6  # rotated 90°: displayed portrait
		exif[0x010F] = "Example Camera Co"
		asset = self.upload(image_bytes(1200, 800, "JPEG", exif=exif.tobytes()), "rotated.jpg")
		self.assertEqual((asset.width, asset.height), (800, 1200))
		data = media.read_private(asset.derivatives[0].sha256)
		with Image.open(io.BytesIO(data)) as im:
			self.assertFalse(im.getexif(), "no EXIF in published sizes")
			self.assertNotIn(b"Example Camera", data)

	def test_unsafe_or_unsupported_files_are_refused(self):
		svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
		html_as_png = b"<html><script>alert(1)</script></html>"
		truncated = image_bytes()[:400]
		frames = [Image.new("RGB", (64, 64), c) for c in ((255, 0, 0), (0, 0, 255))]
		buf = io.BytesIO()
		frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:])
		bomb = io.BytesIO()
		Image.new("1", (9000, 9000)).save(bomb, "PNG")  # 81 million pixels, a few kilobytes
		for data, name, message in (
			(svg, "logo.svg", "SVG"),
			(html_as_png, "photo.png", "isn't a JPEG"),
			(truncated, "photo.png", "damaged"),
			(buf.getvalue(), "spin.gif", "Animated"),
			(bomb.getvalue(), "bomb.png", "too many pixels"),
			(image_bytes(10, 10), "tiny.png", "too small"),
			(b"", "empty.png", "empty"),
		):
			with self.assertRaises(media.MediaError, msg=name) as cm:
				media.process(data)
			self.assertIn(message, str(cm.exception), name)

	def test_size_limit_and_quota(self):
		noisy = Image.effect_noise((1400, 1400), 80).convert("RGB")
		buf = io.BytesIO()
		noisy.save(buf, "PNG")
		self.assertGreater(len(buf.getvalue()), 1024 * 1024)
		frappe.db.set_single_value("Studio Settings", "media_max_upload_mb", 1)
		try:
			with self.assertRaisesRegex(media.MediaError, "larger than 1 MB"):
				media.process(buf.getvalue())
		finally:
			frappe.db.set_single_value("Studio Settings", "media_max_upload_mb", 15)
		frappe.db.set_single_value("Studio Settings", "media_quota_mb", 1)
		try:
			used = media.used_bytes()
			self.assertGreaterEqual(used, 0)
			with attempt(self, media.MediaError):
				media.create_asset(buf.getvalue(), "big.png", alt="x")
		finally:
			frappe.db.set_single_value("Studio Settings", "media_quota_mb", 2048)

	def test_draft_images_are_never_public(self):
		asset = self.upload()
		frappe.set_user("Guest")
		self.assertEqual(preview_media(asset.name).status_code, 404, "visitors can't see draft media")
		frappe.set_user("dm-outsider@example.com")
		self.assertEqual(
			preview_media(asset.name).status_code, 404, "users without a Studio role can't either"
		)
		frappe.set_user("dm-content@example.com")
		r = preview_media(asset.name, 900)
		self.assertEqual(r.status_code, 200)
		self.assertEqual(r.mimetype, "image/webp")
		self.assertIn("private", r.headers["Cache-Control"])
		self.assertIn("noindex", r.headers["X-Robots-Tag"])
		self.assertEqual(hashlib.sha256(r.get_data()).hexdigest(), media.pick(asset.derivatives, 900).sha256)
		frappe.set_user("Administrator")
		original = frappe.get_doc("File", asset.file)
		frappe.set_user("Guest")
		self.assertFalse(original.is_downloadable(), "the private original needs a login")

	def test_pipeline_fields_and_status_are_protected(self):
		asset = self.upload()
		with attempt(self, frappe.ValidationError):
			frappe.get_doc({"doctype": "Studio Asset", "title": "Sneaky"}).insert(ignore_permissions=True)
		doc = frappe.get_doc("Studio Asset", asset.name)
		doc.sha256 = "0" * 64
		with attempt(self, frappe.ValidationError):
			doc.save()
		doc = frappe.get_doc("Studio Asset", asset.name)
		doc.status = "Archived"
		with attempt(self, frappe.ValidationError):
			doc.save()
		doc = frappe.get_doc("Studio Asset", asset.name)
		doc.alt = "x" * 251
		with attempt(self, frappe.ValidationError):
			doc.save()

	def test_role_rules(self):
		asset = self.upload()
		frappe.set_user("dm-content@example.com")
		changed = media_api.update_asset(asset.name, {"alt": "A pink circle", "credit": "Studio test"})
		self.assertEqual(changed["credit"], "Studio test")
		for fn in (media_api.archive_asset, media_api.delete_asset):
			with self.assertRaises(frappe.PermissionError):
				fn(asset.name)
		with self.assertRaises(frappe.ValidationError):
			media_api.update_asset(asset.name, {"sha256": "0" * 64})
		frappe.set_user("dm-publisher@example.com")
		with self.assertRaises(frappe.PermissionError):
			media_api.update_asset(asset.name, {"alt": "No"})
		frappe.set_user("dm-media@example.com")
		self.assertEqual(media_api.archive_asset(asset.name)["status"], "Archived")
		self.assertEqual(media_api.restore_asset(asset.name)["status"], "Ready")
		self.assertEqual(media_api.delete_asset(asset.name), {"deleted": asset.name})

	def test_identical_images_share_sizes_and_deleting_keeps_shared_files(self):
		data = image_bytes(900, 600)
		a = self.upload(data, "a.png")
		b = self.upload(data, "b.png")
		shared = a.derivatives[0].sha256
		self.assertEqual(shared, b.derivatives[0].sha256)
		frappe.delete_doc("Studio Asset", a.name)
		self.assertTrue(os.path.isfile(media.private_path(shared)), "b still uses the file")
		frappe.delete_doc("Studio Asset", b.name)
		self.assertFalse(os.path.isfile(media.private_path(shared)))


class TestCollections(ContentMediaCase):
	def ct(self, key="studio.event", label="Event", fields=None):
		return frappe.get_doc(
			{"doctype": "Studio Content Type", "key": key, "label": label, "fields": fields or []}
		)

	def test_standard_collections_are_safe_generated_doctypes(self):
		self.assertEqual(content.install_standard(), [], "installing again changes nothing")
		for key, name in (
			("studio.service", "Studio Service"),
			("studio.industry", "Studio Industry"),
			("studio.case-study", "Studio Case Study"),
		):
			dt = frappe.get_doc("DocType", name)
			self.assertEqual((dt.custom, dt.module), (1, "Studio Content"), key)
			names = {f.fieldname for f in dt.fields}
			self.assertTrue(set(content.STANDARD_FIELDNAMES) <= names, key)
			self.assertTrue(frappe.get_meta(name).get_field("slug").unique)
			roles = {p.role for p in dt.permissions}
			self.assertTrue(
				roles <= set(content.ROLE_PERMISSIONS and [r for r, _p in content.ROLE_PERMISSIONS])
			)
			for f in dt.fields:
				self.assertNotIn(f.fieldtype, ("Code", "HTML", "Password", "Dynamic Link", "HTML Editor"))
		link = frappe.get_meta("Studio Case Study").get_field("industry")
		self.assertEqual((link.fieldtype, link.options), ("Link", "Studio Industry"))
		image = frappe.get_meta("Studio Service").get_field("image")
		self.assertEqual((image.fieldtype, image.options), ("Link", "Studio Asset"))

	def test_unsafe_definitions_are_refused(self):
		cases = (
			[{"fieldname": "code", "label": "Code", "fieldtype": "Code"}],
			[{"fieldname": "html", "label": "HTML", "fieldtype": "HTML"}],
			[{"fieldname": "secret", "label": "Secret", "fieldtype": "Password"}],
			[{"fieldname": "user", "label": "User", "fieldtype": "Link", "options": "User"}],
			[{"fieldname": "name", "label": "Name", "fieldtype": "Data"}],
			[{"fieldname": "Bad Name", "label": "Bad", "fieldtype": "Data"}],
			[{"fieldname": "pick", "label": "Pick", "fieldtype": "Select", "options": ""}],
		)
		for fields in cases:
			with attempt(self, frappe.ValidationError, msg=fields[0]["fieldtype"]):
				self.ct(fields=fields).insert()
		with attempt(self, frappe.ValidationError):
			self.ct(key="Not a key").insert()
		with attempt(self, content.CollectionError, msg="Studio Page belongs to Studio"):
			self.ct(key="studio.page-copy", label="Page").insert()

	def test_only_studio_administrators_create_collections(self):
		frappe.set_user("dm-designer@example.com")
		with attempt(self, frappe.PermissionError):
			self.ct(key="studio.offer", label="Offer").insert()
		with self.assertRaises(frappe.PermissionError):
			content_api.install_standard_collections()

	def test_collections_only_grow(self):
		if frappe.db.exists("Studio Content Type", "studio.award"):
			frappe.delete_doc("Studio Content Type", "studio.award", force=True)
		ct = self.ct(
			key="studio.award",
			label="Award",
			fields=[
				{"fieldname": "year", "label": "Year", "fieldtype": "Int"},
				{"fieldname": "level", "label": "Level", "fieldtype": "Select", "options": "Gold\nSilver"},
			],
		)
		ct.insert()
		try:
			self.assertTrue(frappe.db.table_exists("Studio Award"))
			ct.append("fields", {"fieldname": "note", "label": "Note", "fieldtype": "Small Text"})
			ct.fields[1].options = "Gold\nSilver\nBronze"
			ct.save()
			meta = frappe.get_meta("Studio Award")
			self.assertTrue(meta.get_field("note"))
			self.assertIn("Bronze", meta.get_field("level").options)
			for change in ("remove", "retype", "drop_choice"):
				doc = frappe.get_doc("Studio Content Type", "studio.award")
				if change == "remove":
					doc.fields = [f for f in doc.fields if f.fieldname != "year"]
				elif change == "retype":
					doc.fields[0].fieldtype = "Data"
				else:
					doc.fields[1].options = "Gold"
				with attempt(self, content.CollectionError, msg=change):
					doc.save()
			self.assertEqual(frappe.get_meta("Studio Award").get_field("year").fieldtype, "Int")
		finally:
			frappe.delete_doc("Studio Content Type", "studio.award", force=True)
		self.assertFalse(frappe.db.exists("DocType", "Studio Award"))

	def test_record_rules(self):
		frappe.set_user("dm-content@example.com")
		r = content_api.save_record(
			"studio.service",
			{
				"title": "Celebration Cakes!",
				"summary": "  Made to order.  ",
				"body": '<p>Hello <script>alert(1)</script><a href="javascript:x">x</a></p>',
				"studio_status": "Nope",
			},
		)
		self.assertEqual(r["slug"], "celebration-cakes")
		self.assertEqual(r["studio_status"], "Draft")
		self.assertEqual(r["values"]["summary"], "Made to order.")
		self.assertNotIn("script", r["values"]["body"])
		self.assertNotIn("javascript", r["values"]["body"])
		self.assertEqual(r["draft_rev"], 1)
		with self.assertRaises(frappe.DuplicateEntryError):
			content_api.save_record("studio.service", {"title": "Other", "slug": "celebration-cakes"})
		with self.assertRaises(frappe.ValidationError):
			content_api.save_record("studio.service", {"title": "Bad slug", "slug": "Not OK"})
		with self.assertRaises(frappe.ValidationError):
			content_api.save_record("studio.service", {"title": "x", "owner": "Administrator"})
		updated = content_api.save_record(
			"studio.service", {"studio_status": "Approved"}, r["name"], r["draft_rev"]
		)
		self.assertEqual((updated["draft_rev"], updated["studio_status"]), (2, "Approved"))
		with self.assertRaises(StudioConflictError):
			content_api.save_record("studio.service", {"title": "Stale"}, r["name"], r["draft_rev"])
		doc = frappe.get_doc("Studio Service", r["name"])
		doc.published_rev = 99
		doc.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("Studio Service", r["name"], "published_rev"), 0, "not editable")
		with self.assertRaises(frappe.PermissionError):
			content_api.delete_record("studio.service", r["name"])
		frappe.set_user("dm-outsider@example.com")
		with self.assertRaises(frappe.PermissionError):
			content_api.list_records("studio.service")
		frappe.set_user("Administrator")
		frappe.delete_doc("Studio Service", r["name"])


class TestPublishContentAndMedia(ContentMediaCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_user("dm-publisher@example.com", ["Website Publisher"])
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
		for name in frappe.get_all("Studio Page", filters={"page_type": "Collection detail"}, pluck="name"):
			frappe.delete_doc("Studio Page", name, force=True)
		self.home = frappe.db.get_value("Studio Website", self.website, "home_page")
		self.restore = {
			name: frappe.get_doc("Studio Page", name).as_dict()["sections"]
			for name in frappe.get_all("Studio Page", filters={"website": self.website}, pluck="name")
		}

	def tearDown(self):
		frappe.set_user("Administrator")
		keep = {
			"section_id",
			"label",
			"mode",
			"component",
			"component_version",
			"variant",
			"anchor",
			"visibility",
			"hidden",
			"props",
			"style",
			"animation",
			"responsive",
			"origin_id",
		}
		for name, sections in self.restore.items():
			if not frappe.db.exists("Studio Page", name):
				continue
			page = frappe.get_doc("Studio Page", name)
			page.set("sections", [{k: v for k, v in s.items() if k in keep} for s in sections])
			page.save()
		super().tearDown()

	def service(self, title, status="Approved", **values):
		r = content_api.save_record("studio.service", {"title": title, "studio_status": status, **values})
		return r

	def add_sections(self, *rows, page=None):
		doc = frappe.get_doc("Studio Page", page or self.home)
		footer = doc.sections[-1].as_dict()
		doc.sections = doc.sections[:-1]
		for i, row in enumerate(rows):
			doc.append("sections", {"section_id": f"s_t15{i}x{frappe.generate_hash(length=6)}", **row})
		keep = {
			"section_id",
			"label",
			"mode",
			"component",
			"component_version",
			"variant",
			"anchor",
			"visibility",
			"hidden",
			"props",
			"style",
			"animation",
			"responsive",
			"origin_id",
		}
		doc.append("sections", {k: v for k, v in footer.items() if k in keep})
		doc.save()
		return doc

	def cards(self, key="studio.service"):
		return {
			"component": "collection.cards",
			"component_version": "1.0.0",
			"variant": "grid",
			"props": json.dumps(
				{"heading": "Our services", "collection": key, "limit": 6, "link_label": "Read more"}
			),
		}

	def image_section(self, asset, alt=None, decorative=False):
		image = {"asset": asset}
		if alt is not None:
			image["alt"] = alt
		if decorative:
			image["decorative"] = True
		return {
			"component": "media.image",
			"component_version": "1.0.0",
			"variant": "contained",
			"props": json.dumps({"image": image, "caption": "Fresh from the oven"}),
		}

	def detail_page(self):
		frappe.set_user("dm-designer@example.com")
		page = content_api.create_detail_page("studio.service", "/services/{slug}")
		frappe.set_user("Administrator")
		frappe.db.set_value("Studio Page", page["name"], "status", "Included")
		return page["name"]

	def publish(self):
		report = engine.validate_snapshot(engine.capture(self.website))
		self.assertEqual(report["errors"], [], "the test website is publishable")
		return engine.publish(self.website)

	def test_published_images_are_content_addressed_copies_and_drafts_stay_private(self):
		asset = self.upload()
		self.add_sections(self.image_section(asset.name))
		frappe.set_user("dm-content@example.com")
		page = frappe.get_doc("Studio Page", self.home)
		from abenext_studio.engine.render import render_page

		draft_html = render_page(page).html
		self.assertIn(
			f"/studio-preview/media/{asset.name}?w=", draft_html, "previews use the private endpoint"
		)
		self.assertNotIn("/files/studio/a/", draft_html.split("<body>")[1].split("<script")[0])
		frappe.set_user("Administrator")
		pub = self.publish()
		html = html_of(serve("/"))
		self.assertNotIn(b"/studio-preview/", html, "nothing on the public page points at drafts")
		self.assertNotIn(asset.name.encode(), html)
		shas = set(PUBLIC_MEDIA.findall(html))
		self.assertTrue({d.sha256.encode() for d in asset.derivatives} <= shas, "every size is in the srcset")
		self.assertIn(
			b'alt="A pink circle on a cream background"', html, "alt text comes from the media library"
		)
		self.assertIn(b"srcset=", html)
		for sha in shas:
			path = path_for(f"/files/studio/a/{sha.decode()}.webp")
			with open(path, "rb") as f:
				self.assertEqual(hashlib.sha256(f.read()).hexdigest(), sha.decode())
		rows = frappe.get_all(
			"Studio Publication Asset",
			filters={"publication": pub, "source": ["like", f"asset:{asset.name}@%"]},
			pluck="sha256",
		)
		self.assertEqual(set(rows), {d.sha256 for d in asset.derivatives})
		refs = media.references(asset.name)
		self.assertEqual([p.name for p in refs["pages"]], [self.home])
		self.assertEqual([p.name for p in refs["publications"]], [pub])
		with attempt(self, frappe.ValidationError, msg="still in use"):
			frappe.delete_doc("Studio Asset", asset.name)

	def test_replacing_an_image_never_changes_a_retained_publication(self):
		asset = self.upload()
		self.add_sections(self.image_section(asset.name))
		v1 = self.publish()
		home_v1 = html_of(serve("/"))
		media.replace_asset(
			frappe.get_doc("Studio Asset", asset.name),
			image_bytes(1600, 1000, color=(20, 120, 90)),
			"green.png",
		)
		changes = publish_api._pending_changes(self.website)
		self.assertIn(
			"Studio Asset", [c["doctype"] for c in changes], "a replaced image is an unpublished change"
		)
		v2 = self.publish()
		home_v2 = html_of(serve("/"))
		self.assertNotEqual(home_v1, home_v2)
		frappe.set_user("dm-publisher@example.com")
		publish_api.rollback(v1, v2)
		frappe.set_user("Administrator")
		self.assertEqual(html_of(serve("/")), home_v1, "rollback shows the original image again")
		pub = frappe.get_doc("Studio Publication", v1)
		self.assertEqual(engine.verify_integrity(pub), [])

	def test_image_problems_block_publishing(self):
		asset = self.upload(alt=None)
		self.add_sections(self.image_section(asset.name))
		report = engine.validate_snapshot(engine.capture(self.website))
		self.assertTrue(any("alternative text" in e["message"] for e in report["errors"]))
		self.add_sections(self.image_section(asset.name, decorative=True))
		frappe.db.set_value("Studio Asset", asset.name, "alt", "Described now")
		frappe.db.set_value("Studio Asset", asset.name, "status", "Archived")
		report = engine.validate_snapshot(engine.capture(self.website))
		self.assertTrue(any("archived" in e["message"] for e in report["errors"]))
		self.assertFalse(report["ok"])
		live = frappe.db.get_value("Studio Website", self.website, "live_publication")
		with self.assertRaises(engine.PublishValidationError):
			engine.publish(self.website)
		self.assertEqual(frappe.db.get_value("Studio Website", self.website, "live_publication"), live)

	def test_collections_publish_approved_records_with_detail_pages(self):
		cake = self.service(
			"Celebration cakes",
			summary="Made to order for every occasion.",
			body="<p>Tiered, layered and lovely.</p>",
		)
		self.service("Bread subscriptions", summary="A fresh loaf every Saturday.", seo_title="Weekly bread delivery",
			seo_description="Fresh bread at your door.")  # fmt: skip
		self.service("Secret menu", status="Draft", summary="Not ready yet.")
		self.service("Old classes", status="Archived")
		self.add_sections(self.cards())
		detail = self.detail_page()
		# preview: drafts are shown and labelled, archived records are not
		from abenext_studio.engine.render import render_page

		preview = render_page(frappe.get_doc("Studio Page", self.home)).html
		self.assertIn("Secret menu", preview)
		self.assertIn("Draft: not published yet", preview)
		self.assertNotIn("Old classes", preview)
		detail_preview = render_page(frappe.get_doc("Studio Page", detail), record=cake["name"]).html
		self.assertIn("Tiered, layered and lovely.", detail_preview)
		pub = self.publish()
		home = html_of(serve("/")).decode()
		self.assertIn("Celebration cakes", home)
		self.assertIn('href="/services/celebration-cakes"', home)
		self.assertNotIn("Secret menu", home)
		self.assertNotIn("Old classes", home)
		self.assertNotIn("Draft: not published", home)
		page = html_of(serve("/services/celebration-cakes")).decode()
		self.assertIn("<h1", page)
		self.assertIn("Celebration cakes", page)
		self.assertIn("Tiered, layered and lovely.", page)
		self.assertIn("<title>Celebration cakes · ", page)
		bread = html_of(serve("/services/bread-subscriptions")).decode()
		self.assertIn("<title>Weekly bread delivery</title>", bread, "a record's own search engine title")
		self.assertIn('<meta name="description" content="Fresh bread at your door.">', bread)
		self.assertEqual(bread.count("Weekly bread delivery"), 2, "title and og:title only, never on the page")
		self.assertIsNone(serve("/services/secret-menu"), "drafts get no page")
		routes = engine.read_manifest(frappe.get_doc("Studio Publication", pub))["routes"]
		self.assertEqual(routes["/services/celebration-cakes"]["record"], cake["name"])
		self.assertNotIn("/services/{slug}", routes)
		self.assertEqual(
			frappe.db.get_value("Studio Service", cake["name"], "published_rev"), cake["draft_rev"]
		)
		content_api.save_record("studio.service", {"summary": "Changed"}, cake["name"], cake["draft_rev"])
		self.assertIn(
			"Service: Celebration cakes", [c["label"] for c in publish_api._pending_changes(self.website)]
		)

	def test_collection_problems_block_publishing(self):
		self.service("Sample cake", is_sample=1)
		self.service("Visit us")  # its detail route would be /services/visit-us: fine
		self.add_sections(self.cards("studio.missing"))
		detail = self.detail_page()
		report = engine.validate_snapshot(engine.capture(self.website))
		errors = report["errors"]
		messages = " | ".join(e["message"] for e in errors)
		self.assertNotIn("example content", messages)
		self.assertIn("example content", " | ".join(w["message"] for w in report["warnings"]))
		self.assertIn("studio.missing isn't installed", messages)
		# a record whose page would take an existing route
		frappe.db.set_value("Studio Page", detail, "route", "/{slug}")
		other = frappe.get_doc("Studio Page", detail)
		with attempt(self, frappe.ValidationError, msg="detail pages need a route of their own"):
			other.save()
		about = frappe.db.get_value("Studio Page", {"route": "/about-us"}, "name")
		self.add_sections(
			{
				"component": "collection.detail",
				"component_version": "1.0.0",
				"variant": "stacked",
				"props": "{}",
			},
			page=about,
		)
		errors = engine.validate_snapshot(engine.capture(self.website))["errors"]
		self.assertTrue(any("collection detail page" in e["message"] for e in errors))

	def test_detail_routes_cant_collide_with_pages(self):
		frappe.set_user("dm-designer@example.com")
		with self.assertRaises(frappe.ValidationError):
			content_api.create_detail_page("studio.service", "/api/{slug}")
		frappe.set_user("Administrator")
		about = frappe.db.get_value("Studio Page", {"route": "/about-us"}, "name")
		frappe.db.set_value("Studio Page", about, "route", "/services/x")
		frappe.db.set_value("Studio Route", {"ref_name": about}, "route", "/services/x")
		try:
			self.service("X", slug="x")
			self.detail_page()
			errors = engine.validate_snapshot(engine.capture(self.website))["errors"]
			self.assertTrue(any("/services/x is also used" in e["message"] for e in errors))
		finally:
			frappe.db.set_value("Studio Page", about, "route", "/about-us")
			frappe.db.set_value("Studio Route", {"ref_name": about}, "route", "/about-us")
