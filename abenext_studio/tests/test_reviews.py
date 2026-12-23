"""Client review links: who sees what, comments and approval. Destructive like the other Studio suites: run on a
test site."""

import json
import re
from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime

from abenext_studio.api import content as content_api
from abenext_studio.api import pages as pages_api
from abenext_studio.api import publish as publish_api
from abenext_studio.api import reviews as api
from abenext_studio.api import shell
from abenext_studio.engine import content as collections
from abenext_studio.engine import review
from abenext_studio.engine.public_runtime import StudioPublicRenderer
from abenext_studio.tests.test_content_media import image_bytes
from abenext_studio.tests.test_enquiry_form import request
from abenext_studio.tests.test_publishing import PublishingCase

DESIGNER, EDITOR, PUBLISHER = "dm-designer@example.com", "dm-content@example.com", "dm-publisher@example.com"


class TestReviews(PublishingCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		collections.install_standard()
		publish_api.publish("live")

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		for d in ("Studio Review Comment", "Studio Review Link"):
			frappe.db.delete(d)
		frappe.set_user(DESIGNER)
		self.home = frappe.db.get_value("Studio Website", self.website, "home_page")

	def link(self, label="The owner"):
		return api.create_link(label)["links"][0]["name"]

	def visit(self, path, **params):
		"""What a visitor without a login gets."""
		frappe.set_user("Guest")
		frappe.local.form_dict = frappe._dict(params)
		renderer = review.StudioReviewRenderer(path)
		self.assertTrue(renderer.can_render())
		res = renderer.render()
		frappe.set_user(DESIGNER)
		return res

	def data(self, link):
		html = self.visit(review.path_for(link)).get_data(as_text=True)
		return json.loads(re.search(r"var REVIEW=(.*?);</script>", html)[1])

	def guest(self, fn, *args, **kwargs):
		frappe.set_user("Guest")
		request(ip=f"10.8.{frappe.utils.random_string(4)}")
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user(DESIGNER)

	def test_a_client_sees_the_draft_without_a_login(self):
		link = self.link()
		screen = self.visit(review.path_for(link))
		self.assertEqual(screen.status_code, 200)
		self.assertIn("no-store", screen.headers["Cache-Control"])
		self.assertIn("noindex", screen.headers["X-Robots-Tag"])
		self.assertIn("frame-ancestors 'none'", screen.headers["Content-Security-Policy"])
		page = pages_api.get_page(self.home)
		pages_api.save_page(self.home, page["draft_rev"], {"seo_title": "Only in the draft"})
		res = self.visit(f"{review.path_for(link)}/page/{self.home}")
		html = res.get_data(as_text=True)
		self.assertIn("<title>Only in the draft</title>", html)
		self.assertNotIn("/studio-preview/", html)
		self.assertIn(f"{review.path_for(link)}/page/", html)
		self.assertIn("form-action 'none'", res.headers["Content-Security-Policy"])

	def test_only_the_right_token_opens_it(self):
		link, other = self.link(), self.link("Someone else")
		good = review.token_for(link)
		for token in ("", link, f"{link}-", good[:-1], good + "0", good.replace(link, other), "nothing-" + good.split("-")[1], "é-é"):
			with self.subTest(token):
				self.assertEqual(self.visit(f"studio-review/{token}").status_code, 404)
		for path in ("studio-review", f"studio-review/{good}/page", f"studio-review/{good}/api/x", f"studio-review/{good}/page/x/y"):
			self.assertEqual(self.visit(path).status_code, 404)

	def test_pages_that_arent_included_stay_private(self):
		link = self.link()
		secret = pages_api.create_page("Secret plans")
		base = review.path_for(link)
		self.assertEqual(self.visit(f"{base}/page/{secret['name']}").status_code, 404)
		self.assertNotIn("Secret plans", json.dumps(self.data(link)))
		page = pages_api.get_page(self.home)
		body = {"component": "content.rich-text", "props": {"heading": "x"}}
		cta = {"component": "cta.band", "props": {"heading": "Go", "primary_cta": {"label": "See", "target": {"type": "page", "page": secret["name"]}}}}
		pages_api.save_page(self.home, page["draft_rev"], {"sections": [*page["sections"], body, cta]})
		self.assertNotIn(secret["name"], self.visit(f"{base}/page/{self.home}").get_data(as_text=True))

	def test_draft_records_stay_private(self):
		link = self.link()
		for title, status in (("Approved cakes", "Approved"), ("Unfinished cakes", "Draft")):
			content_api.save_record("studio.service", {"title": title, "studio_status": status})
		page = pages_api.get_page(self.home)
		cards = {"component": "collection.cards", "props": {"collection": "studio.service", "heading": "All"}}
		pages_api.save_page(self.home, page["draft_rev"], {"sections": [*page["sections"], cards]})
		html = self.visit(f"{review.path_for(link)}/page/{self.home}").get_data(as_text=True)
		self.assertIn("Approved cakes", html)
		self.assertNotIn("Unfinished cakes", html)

	def test_pictures_need_a_signature_of_their_own(self):
		from abenext_studio.engine import media

		frappe.set_user("Administrator")
		shown = media.create_asset(image_bytes(), "shown.png", alt="Shown", website=self.website)
		link, other = self.link(), self.link("Someone else")
		path = f"{review.path_for(link)}/media/{shown.name}"
		self.assertEqual(self.visit(path, w="480").status_code, 404)
		self.assertEqual(self.visit(path, w="480", s=review._sign(other, shown.name)).status_code, 404)
		res = self.visit(path, w="480", s=review._sign(link, shown.name))
		self.assertEqual((res.status_code, res.mimetype), (200, "image/webp"))

	def test_ended_links_show_nothing_and_accept_nothing(self):
		link = self.link()
		token, path = review.token_for(link), review.path_for(link)
		api.turn_off_link(link)
		self.assertEqual(self.visit(path).status_code, 410)
		self.assertEqual(self.visit(f"{path}/page/{self.home}").status_code, 410)
		for call in (lambda: api.add_comment(token, "Ali", "Hello"), lambda: api.approve(token, "Ali", "x")):
			with self.assertRaises(frappe.PermissionError):
				self.guest(call)
		api.extend_link(link, 7)
		self.assertEqual(self.visit(path).status_code, 200)
		frappe.db.set_value("Studio Review Link", link, "expires_at", add_days(now_datetime(), -1))
		self.assertEqual(self.visit(path).status_code, 410)

	def test_comments_go_to_the_team_and_answers_back(self):
		link = self.link()
		token = review.token_for(link)
		text = "</script><script>alert(1)</script> {{js}}"
		with patch("frappe.sendmail") as sendmail:
			self.guest(api.add_comment, token, "Ali", text, self.home)
		self.assertEqual(sendmail.call_args.kwargs["recipients"], [DESIGNER])
		self.assertEqual(shell.get_boot()["reviews_open"], 1)
		html = self.visit(review.path_for(link)).get_data(as_text=True)
		self.assertNotIn("<script>alert(1)", html)
		self.assertEqual(self.data(link)["comments"][0]["message"], text)
		comment = api.list_reviews()["links"][0]["comments"][0]
		frappe.set_user(EDITOR)
		api.answer_comment(comment["name"], status="Done", reply="Fixed")
		self.assertEqual(shell.get_boot()["reviews_open"], 0)
		seen = self.data(link)["comments"][0]
		self.assertEqual((seen["status"], seen["reply"]), ("Done", "Fixed"))
		other = self.link("Someone else")
		self.assertEqual(self.data(other)["comments"], [])

	def test_comments_have_limits(self):
		token = review.token_for(self.link())
		for args in (("", "Hello"), ("Ali", "  "), ("Ali", "x" * 2001), ("x" * 81, "Hello")):
			with self.subTest(args[0][:5]), self.assertRaises(frappe.ValidationError):
				self.guest(api.add_comment, token, *args)
		with patch.object(api, "MAX_COMMENTS", 1):
			self.guest(api.add_comment, token, "Ali", "One")
			with self.assertRaises(frappe.ValidationError):
				self.guest(api.add_comment, token, "Ali", "Two")
		doc = frappe.get_last_doc("Studio Review Comment")
		doc.message = "Something else"
		with self.assertRaises(frappe.ValidationError):
			doc.save(ignore_permissions=True)

	def test_approval_is_for_exactly_what_was_seen(self):
		link = self.link()
		token, seen = review.token_for(link), self.data(link)["digest"]
		page = pages_api.get_page(self.home)
		page = pages_api.save_page(self.home, page["draft_rev"], {"seo_title": "Changed meanwhile"})
		with self.assertRaises(frappe.ValidationError):
			self.guest(api.approve, token, "Ali", seen)
		self.guest(api.approve, token, "Ali", self.data(link)["digest"])
		row = api.list_reviews()["links"][0]
		self.assertEqual((row["approved_by_name"], row["changes_since"]), ("Ali", 0))
		pages_api.save_page(self.home, page["draft_rev"], {"seo_title": "Changed afterwards"})
		self.assertEqual(api.list_reviews()["links"][0]["changes_since"], 1)
		self.assertFalse(self.data(link)["approved"]["same"])

	def test_roles(self):
		link = self.link()
		frappe.set_user(EDITOR)
		row = api.list_reviews()
		self.assertEqual((row["can_share"], row["links"][0]["url"]), (False, None))
		for call in (lambda: api.create_link("x"), lambda: api.extend_link(link), lambda: api.turn_off_link(link)):
			with self.assertRaises(frappe.PermissionError):
				call()
		for user in ("Guest",):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError):
				api.list_reviews()
		frappe.set_user(PUBLISHER)
		self.assertTrue(api.list_reviews()["links"][0]["url"].endswith(review.path_for(link)))
		for label, days in (("", 14), ("x" * 81, 14), ("Ali", 365)):
			with self.assertRaises(frappe.ValidationError):
				api.create_link(label, days)

	def test_opening_is_counted_for_clients_only(self):
		link = self.link()
		review.StudioReviewRenderer(review.path_for(link)).render()
		self.visit(review.path_for(link))
		self.assertEqual(api.list_reviews()["links"][0]["opened_count"], 1)

	def test_the_published_website_never_answers_there(self):
		self.assertFalse(StudioPublicRenderer("studio-review/x").can_render())
		with self.assertRaises(frappe.ValidationError):
			pages_api.create_page("Taken", "/studio-review/x")
