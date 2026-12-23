"""Revision history, the Settings screen and the Integrations screen.

Destructive like the other Studio suites: run on a test site.
"""

import json
from unittest.mock import patch

import frappe
from frappe.utils import add_to_date, now_datetime

from abenext_studio.api import content as content_api
from abenext_studio.api import forms, integrations
from abenext_studio.api import menus as menus_api
from abenext_studio.api import pages as pages_api
from abenext_studio.api import publish as publish_api
from abenext_studio.api import revisions as api
from abenext_studio.api import settings as settings_api
from abenext_studio.api import theme as theme_api
from abenext_studio.api import website as website_api
from abenext_studio.engine import content as collections
from abenext_studio.engine import enquiries, preview_tokens
from abenext_studio.engine.revisions import StudioConflictError
from abenext_studio.engine.runtime import StudioPreviewRenderer
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_enquiry_form import request
from abenext_studio.tests.test_publishing import PublishingCase

DESIGNER, EDITOR, ADMIN = "dm-designer@example.com", "dm-content@example.com", "dm-admin@example.com"


def versions(doctype, name):
	return api.list_versions(doctype, name)["versions"]


def rows(changes):
	return {(c["kind"], c["what"]) for c in changes["changes"]}


class HistoryCase(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reset_website()
		collections.install_standard()
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user(DESIGNER)
		self.website = frappe.db.get_value("Studio Website", {}, "name")

	def page(self, title=None):
		return pages_api.create_page(title or "History " + frappe.generate_hash(length=6).lower())


class TestHistory(HistoryCase):
	def test_every_kind_of_draft_is_listed_once(self):
		page = self.page()
		docs = api.list_documents()
		keys = [(d["doctype"], d["name"]) for d in docs]
		self.assertEqual(len(keys), len(set(keys)))
		self.assertIn(("Studio Page", page["name"]), keys)
		for doctype in ("Studio Theme", "Studio Menu", "Studio Website"):
			self.assertIn(doctype, {d["doctype"] for d in docs})

	def test_the_first_edit_keeps_the_state_before_it(self):
		menu = menus_api.list_menus()[0]
		frappe.db.delete("Studio Revision", {"ref_name": menu["name"]})
		before = [i["label"] for i in menu["items"]]
		menus_api.save_menu(menu["name"], menu["draft_rev"], [{"label": "Prices", "link_type": "External URL", "url": "/prices"}])
		kept = versions("Studio Menu", menu["name"])
		first = json.loads(frappe.db.get_value("Studio Revision", kept[-1]["name"], "data"))
		self.assertEqual([i["label"] for i in first["items"]], before)

	def test_the_end_of_an_earlier_editing_round_is_kept(self):
		page = self.page()
		saved = pages_api.save_page(page["name"], page["draft_rev"], {"title": "End of round one"})
		self.assertEqual(len(versions("Studio Page", page["name"])), 1)  # nothing extra while editing goes on
		earlier = add_to_date(now_datetime(), hours=-3)
		frappe.db.set_value("Studio Page", page["name"], "modified", earlier, update_modified=False)
		frappe.db.set_value("Studio Revision", {"ref_name": page["name"]}, "creation", add_to_date(earlier, minutes=-5))
		pages_api.save_page(page["name"], saved["draft_rev"], {"title": "Round two"})
		titles = [
			json.loads(frappe.db.get_value("Studio Revision", v["name"], "data"))["title"]
			for v in versions("Studio Page", page["name"])
		]
		self.assertIn("End of round one", titles)

	def test_another_persons_last_state_is_kept_with_their_name(self):
		page = self.page()
		saved = pages_api.save_page(page["name"], page["draft_rev"], {"seo_title": "By the designer"})
		frappe.set_user(EDITOR)
		pages_api.save_page(page["name"], saved["draft_rev"], {"seo_title": "By the editor"})
		kept = versions("Studio Page", page["name"])
		self.assertEqual((kept[0]["draft_rev"], kept[0]["author"]), (saved["draft_rev"], DESIGNER))

	def test_compare_says_what_is_different_in_words(self):
		page = self.page("Compare me")
		full = pages_api.get_page(page["name"])
		sections = [
			*full["sections"],
			{"component": "form.enquiry", "label": "Write to us", "props": {"heading": "Old heading"}},
		]
		saved = pages_api.save_page(page["name"], full["draft_rev"], {"sections": sections, "seo_title": "Old"})
		version = pages_api.save_version(page["name"])["revision"]
		self.assertEqual(api.compare(version)["changes"], [])
		changed = saved["sections"]
		changed[-1]["props"]["heading"] = "New heading"
		changed.insert(0, {"component": "form.enquiry", "label": "Another form", "props": {}})
		pages_api.save_page(page["name"], saved["draft_rev"], {"sections": changed, "seo_title": "New"})
		found = api.compare(version)
		self.assertIn(("changed", "Search title"), rows(found))
		heading = next(c for c in found["changes"] if c["what"] == "Heading")
		self.assertEqual((heading["where"], heading["version"], heading["now"]), ("Write to us", "Old heading", "New heading"))
		self.assertIn("Another form", [c["where"] for c in found["changes"] if c["kind"] == "added"])

	def test_restore_a_page_keeps_its_address_and_the_draft_it_replaced(self):
		page = self.page()
		version = pages_api.save_version(page["name"])["revision"]
		route = "/moved-" + frappe.generate_hash(length=5).lower()
		saved = pages_api.save_page(page["name"], page["draft_rev"], {"title": "Changed", "route": route})
		with self.assertRaises(StudioConflictError):
			api.restore(version, page["draft_rev"])
		done = api.restore(version, saved["draft_rev"])
		self.assertEqual(done["left_out"], [])
		now = pages_api.get_page(page["name"])
		self.assertEqual((now["title"], now["route"]), (page["title"], route))
		self.assertIn("Pre-restore", [v["reason"] for v in versions("Studio Page", page["name"])])
		self.assertEqual(api.compare(version)["changes"], [])

	def test_restore_a_menu_leaves_out_links_to_deleted_pages(self):
		page, menu = self.page("Short lived"), menus_api.list_menus()[0]
		items = [
			{"item_id": "a", "label": "Gone soon", "link_type": "Page", "page": page["name"]},
			{"label": "Stays", "link_type": "External URL", "url": "/stays"},
		]
		saved = menus_api.save_menu(menu["name"], menu["draft_rev"], items)
		version = api.save_version("Studio Menu", menu["name"])["revision"]
		saved = menus_api.save_menu(menu["name"], saved["draft_rev"], [])
		pages_api.delete_page(page["name"], page["draft_rev"])
		self.assertIn(("removed", "This item isn't in the menu any more"), rows(api.compare(version)))
		done = api.restore(version, saved["draft_rev"])
		self.assertEqual(len(done["left_out"]), 1)
		self.assertIn("Gone soon", done["left_out"][0])
		self.assertEqual([i.label for i in frappe.get_doc("Studio Menu", menu["name"]).items], ["Stays"])

	def test_restore_theme_and_business_details(self):
		theme = theme_api.get_theme()
		version = api.save_version("Studio Theme", theme["name"])["revision"]
		tokens = json.loads(json.dumps(theme["tokens"]))
		tokens["colors"]["brand"] = "#0f766e"
		saved = theme_api.save_theme(theme["draft_rev"], tokens)
		change = next(c for c in api.compare(version)["changes"])
		self.assertEqual((change["where"], change["what"], change["now"]), ("Colours", "Brand", "#0f766e"))
		api.restore(version, saved["draft_rev"])
		self.assertEqual(theme_api.get_theme()["tokens"], theme["tokens"])

		frappe.set_user(ADMIN)
		site = settings_api.get_settings()["website"]
		site = website_api.save_website(site["draft_rev"], {"tagline": "Old line", "social_links": [{"network": "GitHub", "url": "https://github.com/example"}]})
		version = api.save_version("Studio Website", site["name"])["revision"]
		site = website_api.save_website(site["draft_rev"], {"tagline": "New line", "social_links": [], "primary_domain": "shop.example.com"})
		self.assertTrue({("changed", "Tagline"), ("changed", "GitHub")} <= rows(api.compare(version)))
		api.restore(version, site["draft_rev"])
		site = settings_api.get_settings()["website"]
		self.assertEqual((site["tagline"], len(site["social_links"]), site["primary_domain"]), ("Old line", 1, "shop.example.com"))
		website_api.save_website(site["draft_rev"], {"primary_domain": ""})

	def test_editors_restore_records_but_not_design(self):
		frappe.set_user(EDITOR)
		rec = content_api.save_record("studio.service", {"title": "First name"})
		doctype = collections.get("studio.service")["doctype"]
		version = versions(doctype, rec["name"])[0]["name"]
		rec = content_api.save_record("studio.service", {"title": "Second name"}, rec["name"], rec["draft_rev"])
		self.assertTrue(api.list_versions(doctype, rec["name"])["can_restore"])
		api.restore(version, rec["draft_rev"])
		self.assertEqual(frappe.db.get_value(doctype, rec["name"], "title"), "First name")

		frappe.set_user(DESIGNER)
		page = self.page()
		version = pages_api.save_version(page["name"])["revision"]
		frappe.set_user(EDITOR)
		self.assertFalse(api.list_versions("Studio Page", page["name"])["can_restore"])
		with self.assertRaises(frappe.PermissionError):
			api.restore(version, page["draft_rev"])

	def test_only_studio_drafts_and_studio_people(self):
		with self.assertRaises(frappe.DoesNotExistError):
			api.list_versions("User", "Administrator")
		with self.assertRaises(frappe.DoesNotExistError):
			api.compare("nothing")
		for user in ("dm-publisher@example.com", "Guest"):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError):
				api.list_documents()

	def test_a_page_version_can_be_previewed_with_a_signed_link(self):
		page = pages_api.get_page(self.page("Previewed")["name"])
		sections = [*page["sections"], {"component": "form.enquiry", "props": {"heading": "Heading of the version"}}]
		saved = pages_api.save_page(page["name"], page["draft_rev"], {"sections": sections})
		version = pages_api.save_version(page["name"])["revision"]
		pages_api.save_page(page["name"], saved["draft_rev"], {"sections": page["sections"]})
		path = f"studio-preview/version/{version}"
		frappe.local.form_dict = frappe._dict(t=preview_tokens.make("version", version))
		res = StudioPreviewRenderer(path).render()
		self.assertEqual(res.status_code, 200)
		self.assertIn("Heading of the version", res.get_data(as_text=True))
		self.assertNotIn("Heading of the version", json.dumps(pages_api.get_page(page["name"])["sections"]))
		frappe.local.form_dict = frappe._dict(t=preview_tokens.make("draft", page["name"]))
		self.assertEqual(StudioPreviewRenderer(path).render().status_code, 404)
		menu = menus_api.list_menus()[0]["name"]
		with self.assertRaises(frappe.ValidationError):
			api.preview_link(api.save_version("Studio Menu", menu)["revision"])


class TestPublishedVersions(PublishingCase):
	def test_publishing_keeps_a_version_and_says_which_publication(self):
		home = frappe.db.get_value("Studio Website", self.website, "home_page")

		def published():
			return [v for v in versions("Studio Page", home) if v["reason"] == "Pre-publish"]

		first = publish_api.publish("first")
		self.assertEqual([v["published_in"] for v in published()], [first["seq"]])
		publish_api.publish("nothing changed")
		self.assertEqual(len(published()), 1)
		page = pages_api.get_page(home)
		pages_api.save_page(home, page["draft_rev"], {"seo_title": "Changed after publishing"})
		third = publish_api.publish("changed")
		self.assertEqual([v["published_in"] for v in published()], [third["seq"], first["seq"]])
		self.assertIn(("changed", "Search title"), rows(api.compare(published()[-1]["name"])))


class TestSettings(HistoryCase):
	def test_editors_see_business_details_and_administrators_the_limits(self):
		frappe.set_user(EDITOR)
		data = settings_api.get_settings()
		self.assertIsNone(data["system"])
		saved = website_api.save_website(data["website"]["draft_rev"], {"contact_phone": "+92 300 0000000"})
		self.assertEqual(saved["contact_phone"], "+92 300 0000000")
		with self.assertRaises(frappe.PermissionError):
			settings_api.save_system({"media_quota_mb": 1})
		frappe.set_user(ADMIN)
		self.assertIn("max_revisions_per_document", settings_api.get_settings()["system"]["limits"])

	def test_wrong_details_are_refused_in_plain_words(self):
		frappe.set_user(ADMIN)
		rev = settings_api.get_settings()["website"]["draft_rev"]
		for changes in (
			{"social_links": [{"network": "LinkedIn", "url": "javascript:alert(1)"}]},
			{"social_links": [{"network": "LinkedIn", "url": ""}]},
			{"social_links": [{"network": "X", "url": "https://x.com/a"}, {"network": "X", "url": "https://x.com/b"}]},
			{"primary_domain": "example.com/shop"},
			{"contact_email": "not an email"},
			{"robots_txt": "Disallow: /"},
		):
			with self.subTest(changes), self.assertRaises(frappe.ValidationError):
				website_api.save_website(rev, changes)
		saved = website_api.save_website(rev, {"primary_domain": "https://Example.com/"})
		self.assertEqual(saved["primary_domain"], "example.com")
		website_api.save_website(saved["draft_rev"], {"primary_domain": ""})

	def test_limits_stay_within_bounds(self):
		frappe.set_user(ADMIN)
		for changes in (
			{"max_revisions_per_document": 3},
			{"media_max_upload_mb": 500},
			{"preview_token_ttl_minutes": "soon"},
			{"server_addresses": "10.0.0.300"},
			{"allowed_embed_providers": "x"},
		):
			with self.subTest(changes), self.assertRaises(frappe.ValidationError):
				settings_api.save_system(changes)
		out = settings_api.save_system({"media_quota_mb": 0, "server_addresses": "203.0.113.7, 2001:db8::1"})
		self.assertEqual(out["values"]["media_quota_mb"], 0)
		self.assertEqual(out["values"]["server_addresses"], "203.0.113.7\n2001:db8::1")
		settings_api.save_system({"media_quota_mb": 2048, "server_addresses": ""})


class TestIntegrations(HistoryCase):
	def setUp(self):
		super().setUp()
		frappe.set_user(ADMIN)
		frappe.db.delete("Studio Enquiry")

	def tearDown(self):
		frappe.db.rollback()
		for field in ("enquiry_recipients", "enquiries_skip_crm"):  # sending an enquiry commits
			frappe.db.set_single_value("Studio Settings", field, None if field == "enquiry_recipients" else 0)
		frappe.db.delete("Studio Enquiry")
		frappe.db.commit()
		super().tearDown()

	def send(self, **kw):
		user = frappe.session.user
		frappe.set_user("Guest")
		request(ip=f"10.9.{frappe.utils.random_string(3)}")
		out = forms.submit_enquiry(full_name="Sara Khan", email="sara@example.com", message="Hello", page="/contact", **kw)
		frappe.set_user(user)
		self.assertTrue(out["ok"])
		return frappe.get_last_doc("Studio Enquiry")

	def test_only_administrators(self):
		frappe.set_user(DESIGNER)
		for fn in (integrations.get_integrations, integrations.send_test_email, integrations.add_waiting_to_crm):
			with self.assertRaises(frappe.PermissionError):
				fn()

	def test_states_come_from_the_site(self):
		state = integrations.get_integrations()
		self.assertEqual(state["enquiries"]["total"], 0)
		self.assertEqual(state["crm"]["available"], bool(frappe.db.exists("DocType", "Lead")))
		page = pages_api.get_page(self.page("Write to us")["name"])
		pages_api.save_page(
			page["name"],
			page["draft_rev"],
			{"status": "Included", "sections": [*page["sections"], {"component": "form.enquiry", "props": {}}]},
		)
		self.send()
		state = integrations.get_integrations()
		self.assertEqual((state["enquiries"]["total"], state["enquiries"]["recent"]), (1, 1))
		self.assertIn("Write to us", [p["title"] for p in state["enquiries"]["pages"]])

	def test_who_gets_enquiries(self):
		site = settings_api.get_settings()["website"]
		site = website_api.save_website(site["draft_rev"], {"contact_email": "office@example.com"})
		self.assertEqual(integrations.get_integrations()["email"]["recipients"], ["office@example.com"])
		with self.assertRaises(frappe.ValidationError):
			integrations.save_integrations({"recipients": "sales@example.com, nobody"})
		out = integrations.save_integrations({"recipients": "Sales@example.com; owner@example.com"})
		self.assertEqual(out["email"]["recipients"], ["sales@example.com", "owner@example.com"])
		with patch("frappe.sendmail") as sendmail:
			enquiry = self.send()
		self.assertEqual(sendmail.call_args.kwargs["recipients"], ["sales@example.com", "owner@example.com"])
		self.assertEqual(sendmail.call_args.kwargs["reference_name"], enquiry.name)
		integrations.save_integrations({"recipients": ""})

	def test_a_test_email_reports_the_real_problem(self):
		integrations.save_integrations({"recipients": "owner@example.com"})
		with patch.object(integrations, "_outgoing", return_value=False), self.assertRaisesRegex(frappe.ValidationError, "no email account"):
			integrations.send_test_email()
		with (
			patch.object(integrations, "_outgoing", return_value=True),
			patch("frappe.sendmail", side_effect=OSError("connection refused")),
			self.assertRaisesRegex(frappe.ValidationError, "connection refused"),
		):
			integrations.send_test_email()
		with patch.object(integrations, "_outgoing", return_value=True), patch("frappe.sendmail") as sendmail:
			self.assertEqual(integrations.send_test_email(), {"sent_to": ["owner@example.com"]})
		self.assertTrue(sendmail.call_args.kwargs["now"])
		integrations.save_integrations({"recipients": ""})

	def test_crm_can_be_switched_off_and_caught_up(self):
		with patch.object(enquiries, "crm_available", return_value=True), patch.object(enquiries, "to_lead", return_value="LEAD-1") as to_lead:
			self.assertEqual(self.send().lead, "LEAD-1")
			integrations.save_integrations({"crm": False})
			self.assertIsNone(self.send().lead)
			self.assertEqual(to_lead.call_count, 1)
			state = integrations.get_integrations()["crm"]
			self.assertEqual((state["enabled"], state["waiting"]), (False, 1))
			with self.assertRaises(frappe.ValidationError):
				integrations.add_waiting_to_crm()
			integrations.save_integrations({"crm": True})
			out = integrations.add_waiting_to_crm()
			self.assertEqual((out["added"], out["crm"]["waiting"]), (1, 0))

	def test_crm_needs_erpnext(self):
		with patch.object(enquiries, "crm_available", return_value=False):
			with self.assertRaises(frappe.ValidationError):
				integrations.save_integrations({"crm": True})
			self.assertIsNone(self.send().lead)
