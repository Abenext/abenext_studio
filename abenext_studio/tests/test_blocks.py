"""The shared header and footer, and the addresses Frappe leaves to Studio."""

import json
from unittest.mock import patch

import frappe

from abenext_studio.api import blocks as api
from abenext_studio.api import components as components_api
from abenext_studio.api import editor
from abenext_studio.api import pages as pages_api
from abenext_studio.engine import blocks, packages, publish, routing
from abenext_studio.engine.render import render_page
from abenext_studio.engine.revisions import StudioConflictError
from abenext_studio.tests.test_data_model import StudioTestCase, attempt, reset_website
from abenext_studio.tests.test_templates import drop_website

DESIGNER = "dm-designer@example.com"
EDITOR = "dm-content@example.com"


class TestSharedBlocks(StudioTestCase):
	def setUp(self):
		super().setUp()
		reset_website()
		self.home = frappe.db.get_value("Studio Website", {}, "home_page")
		self.about = pages_api.create_page("About", "/about", "Included")["name"]
		self.landing = pages_api.create_page("Landing", "/landing", "Included")["name"]
		for page in (self.home, self.about):
			for component in ("site.header", "hero.split", "site.footer"):
				components_api.add_section(page, self.rev(page), component)
		components_api.add_section(self.landing, self.rev(self.landing), "hero.split")
		self.edit(self.about, "site.header", cta_label="Only on About")

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def rev(self, page):
		return frappe.db.get_value("Studio Page", page, "draft_rev")

	def row(self, page, component):
		return next(s for s in pages_api.get_page(page)["sections"] if s["component"] == component)

	def edit(self, page, component, **props):
		sections = pages_api.get_page(page)["sections"]
		row = next(s for s in sections if s["component"] == component)
		if "cta_label" in props:
			row["props"]["cta"] = {"label": props["cta_label"], "target": {"type": "url", "url": "https://example.com"}}
		return pages_api.save_page(page, self.rev(page), {"sections": sections})

	def share(self, component="site.header"):
		return api.share_section(self.home, self.rev(self.home), self.row(self.home, component)["section_id"])

	def html(self, page):
		return render_page(frappe.get_doc("Studio Page", page)).html

	def set_cta(self, label, base_rev=None):
		b = next(b for b in api.list_blocks() if b["area"] == "Header")
		props = {**b["values"]["props"], "cta": {"label": label, "target": {"type": "url", "url": "https://example.com"}}}
		return api.save_block(b["name"], base_rev or b["draft_rev"], {"props": props})

	def test_one_edit_changes_every_page(self):
		plan = {p["title"]: p["state"] for p in api.sharing_plan(self.home, self.row(self.home, "site.header")["section_id"])["pages"]}
		self.assertEqual(plan, {"About": "different", "Landing": "none"})
		before = self.html(self.home)
		out = self.share()
		self.assertEqual(out["changed"], 2)
		self.assertEqual(self.html(self.home).split("<body>")[1].split("<script nonce")[0], before.split("<body>")[1].split("<script nonce")[0])
		self.assertNotIn("Only on About", self.html(self.about))
		self.set_cta("Call the bakery")
		for page in (self.home, self.about):
			self.assertIn("Call the bakery", self.html(page))
		self.assertNotIn("Call the bakery", self.html(self.landing), "a page without a header stays without one")
		stored = frappe.db.get_value("Studio Page Section", {"parent": self.about, "block": out["block"]}, ["props", "mode"], as_dict=True)
		self.assertEqual((stored.props, stored.mode), (None, "Block reference"))
		with attempt(self, frappe.ValidationError):
			self.share()
		self.assertEqual(self.share("site.footer")["area"], "Footer")

	def test_a_page_can_keep_its_own(self):
		self.share()
		sections = pages_api.get_page(self.about)["sections"]
		sections[0].update(block=None)
		sections[0]["props"]["cta"] = {"label": "Own button", "target": {"type": "none"}}
		pages_api.save_page(self.about, self.rev(self.about), {"sections": sections})
		self.set_cta("Everywhere else")
		self.assertIsNone(self.row(self.about, "site.header")["block"])
		self.assertNotIn("Everywhere else", self.html(self.about))
		self.assertIn("Everywhere else", self.html(self.home))
		# and go back to the shared one
		sections = pages_api.get_page(self.about)["sections"]
		sections[0]["block"] = self.row(self.home, "site.header")["block"]
		pages_api.save_page(self.about, self.rev(self.about), {"sections": sections})
		self.assertIn("Everywhere else", self.html(self.about))

	def test_new_pages_get_the_shared_header_and_footer(self):
		self.share()
		self.share("site.footer")
		page = pages_api.create_page("Prices")
		self.assertEqual([s["component"] for s in page["sections"]], ["site.header", "site.footer"])
		self.assertTrue(all(s["block"] for s in page["sections"]))

	def test_publishing_uses_and_tracks_the_block(self):
		from abenext_studio.api import publish as publish_api

		block = self.share()["block"]
		self.set_cta("Published button")
		snap = publish.capture(self.website_name())
		home = next(p for p in snap["pages"] if p["name"] == self.home)
		self.assertIn("Published button", home["sections"][0]["props"])
		self.assertIn(f"Studio Block:{block}", snap["captured_revs"])
		self.assertIn("Studio Block", {c["doctype"] for c in publish_api.get_status()["pending"]} if "pending" in publish_api.get_status() else {c["doctype"] for c in publish_api._pending_changes(self.website_name())})

	def website_name(self):
		return frappe.db.get_value("Studio Website", {}, "name")

	def test_conflicts_problems_and_deleting(self):
		block = self.share()["block"]
		first = self.set_cta("One")
		with attempt(self, StudioConflictError):
			self.set_cta("Two", base_rev=first["draft_rev"] - 1)
		with attempt(self, frappe.ValidationError):
			api.save_block(block, first["draft_rev"], {"props": {"cta": {"label": "x", "target": {"type": "url", "url": "javascript:x"}}}})
		with attempt(self, frappe.ValidationError):
			api.save_block(block, first["draft_rev"], {"component": "hero.split"})
		with attempt(self, frappe.ValidationError):
			frappe.delete_doc("Studio Block", block)
		sections = pages_api.get_page(self.home)["sections"]
		sections[0]["block"] = "nope"
		with attempt(self, frappe.ValidationError):
			pages_api.save_page(self.home, self.rev(self.home), {"sections": sections})
		with attempt(self, frappe.ValidationError, "only headers and footers can be shared"):
			self.share("hero.split")

	def test_roles(self):
		frappe.set_user(EDITOR)
		with attempt(self, frappe.PermissionError):
			self.share()
		frappe.set_user(DESIGNER)
		block = self.share()["block"]
		frappe.set_user(EDITOR)
		self.set_cta("Words by the editor")
		row = next(b for b in api.list_blocks() if b["name"] == block)
		with attempt(self, frappe.PermissionError):
			api.save_block(block, row["draft_rev"], {"style": {"sticky": not row["values"]["style"].get("sticky", True)}})
		# saving the page's own words still works, although the block changed since
		sections = pages_api.get_page(self.home)["sections"]
		next(s for s in sections if s["component"] == "hero.split")["props"]["heading"] = "Own words"
		pages_api.save_page(self.home, self.rev(self.home), {"sections": sections})
		sections = pages_api.get_page(self.home)["sections"]
		sections[0]["block"] = None
		with attempt(self, frappe.PermissionError):
			pages_api.save_page(self.home, self.rev(self.home), {"sections": sections})

	def test_the_editor_gets_blocks_and_shows_unsaved_changes_to_them(self):
		block = self.share()["block"]
		data = editor.open_page(self.home)
		b = next(b for b in data["blocks"] if b["name"] == block)
		self.assertEqual(b["pages"], 2)
		self.assertEqual(data["page"]["sections"][0]["props"], b["values"]["props"])
		sections = data["page"]["sections"]
		sections[0]["props"]["cta"] = {"label": "Not saved yet", "target": {"type": "none"}}
		sections[0]["props"]["cta"]["target"] = {"type": "url", "url": "https://example.com"}
		html = next(s for s in editor.render_draft(self.home, json.dumps(sections))["sections"] if s["id"] == sections[0]["section_id"])["html"]
		self.assertIn("Not saved yet", html)

	def test_restoring_a_version_from_before_sharing(self):
		self.share()
		rev = frappe.get_all("Studio Revision", filters={"ref_name": self.about, "reason": "Manual"}, pluck="name", order_by="creation desc")[0]
		pages_api.restore_revision(self.about, rev, self.rev(self.about))
		self.assertIn("Only on About", self.html(self.about))

	def test_templates_share_what_their_pages_have_in_common(self):
		dev, frappe.conf.developer_mode = frappe.conf.developer_mode, 1
		try:
			drop_website()
			packages.create_website("elevate")
			shared = {b["area"]: b for b in api.list_blocks()}
			self.assertEqual(set(shared), {"Header", "Footer"})
			self.assertEqual(shared["Header"]["pages"], len(packages.load("elevate")["pages"]))
		finally:
			frappe.conf.developer_mode = dev
			drop_website()


class TestAboutAndContact(StudioTestCase):
	def test_studio_may_use_them_unless_another_app_does(self):
		for route in ("/about", "/contact"):
			self.assertEqual(routing.check_route(route), route)
		real = routing._www_routes
		with (
			patch.object(routing, "_www_routes", lambda app: {"/contact"} if app == "other_app" else real(app)),
			patch.object(frappe, "get_installed_apps", return_value=["frappe", "other_app", "abenext_studio"]),
			patch.object(frappe, "get_hooks", return_value=[]),
		):
			self.assertEqual(routing.reserved_owner("/contact"), "other_app")
			self.assertIsNone(routing.reserved_owner("/about"))

	def test_blocks_module_reads_a_site_that_isnt_updated_yet(self):
		with patch.object(frappe.db, "table_exists", return_value=False):
			self.assertEqual(blocks.load("x"), {})
