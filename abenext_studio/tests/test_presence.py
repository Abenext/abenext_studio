"""2.13: who else is editing (R91). Seen by the team, forgotten quickly, and never in the way of saving."""

import json
import time

import frappe

from abenext_studio.api import pages as pages_api
from abenext_studio.api import presence as api
from abenext_studio.engine import presence
from abenext_studio.licensing import licence
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase

DESIGNER, EDITOR, PUBLISHER = "dm-designer@example.com", "dm-content@example.com", "dm-publisher@example.com"


class TestPresence(PublishingCase):
	def setUp(self):
		super().setUp()
		frappe.cache.execute_command("DEL", presence._key())
		self.home = frappe.db.get_value("Studio Website", self.website, "home_page")
		self.place = f"page:{self.home}"

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def beat(self, user, tab="a", place=None, **kw):
		frappe.set_user(user)
		return api.beat(place or self.place, tab * 10, **kw)

	def test_two_people_see_each_other(self):
		self.assertEqual(self.beat(DESIGNER, spot="s_hero")["people"], [])
		seen = self.beat(EDITOR)["people"]
		self.assertEqual([(p["me"], p["here"], p["spot"]) for p in seen], [(False, True, "s_hero")])
		self.assertEqual(seen[0]["name"], frappe.utils.get_fullname(DESIGNER))
		self.assertNotIn("user", seen[0], "names, not login addresses")
		self.assertEqual(len(self.beat(DESIGNER)["people"]), 1)
		frappe.set_user(EDITOR)
		api.leave("a" * 10)
		self.assertEqual(self.beat(DESIGNER)["people"], [])

	def test_a_second_tab_is_me(self):
		self.beat(DESIGNER)
		self.assertTrue(self.beat(DESIGNER, tab="b")["people"][0]["me"])

	def test_someone_who_went_away_is_forgotten(self):
		self.beat(DESIGNER)
		field = f"{DESIGNER}|{'a' * 10}"
		entry = json.loads(frappe.cache.execute_command("HGET", presence._key(), field))
		entry["at"] = time.time() - presence.TTL - 1
		frappe.cache.execute_command("HSET", presence._key(), field, json.dumps(entry))
		self.assertEqual(self.beat(EDITOR)["people"], [])
		self.assertIsNone(frappe.cache.execute_command("HGET", presence._key(), field))

	def test_other_places_stay_apart_except_for_shared_parts(self):
		menu = frappe.get_all("Studio Menu", pluck="name")[0]
		self.beat(DESIGNER, place=f"menu:{menu}")
		self.assertEqual(self.beat(EDITOR)["people"], [])
		other = next(p for p in frappe.get_all("Studio Page", pluck="name") if p != self.home)
		self.beat(DESIGNER, place=f"page:{other}", spot="s_x", block="BLOCK1")
		seen = self.beat(EDITOR)["people"][0]
		self.assertEqual((seen["here"], seen["block"], seen["spot"]), (False, "BLOCK1", None))

	def test_a_newer_version_is_announced(self):
		before = self.beat(EDITOR)["rev"]
		frappe.set_user(DESIGNER)
		page = pages_api.get_page(self.home)
		pages_api.save_page(self.home, page["draft_rev"], {"title": "Welcome"})
		self.assertTrue(self.beat(DESIGNER)["by_me"])
		after = self.beat(EDITOR)
		self.assertGreater(after["rev"], before)
		self.assertEqual((after["by"], after["by_me"]), (frappe.utils.get_fullname(DESIGNER), False))

	def test_branding_counts_the_website_and_its_theme(self):
		place = f"branding:{self.website}"
		before = self.beat(DESIGNER, place=place)["rev"]
		theme = frappe.get_doc("Studio Theme", frappe.db.get_value("Studio Website", self.website, "theme"))
		theme.save()
		self.assertEqual(self.beat(DESIGNER, place=place)["rev"], before + 1)

	def test_people_who_only_look_are_not_shown(self):
		self.beat(PUBLISHER)
		self.assertEqual(self.beat(DESIGNER)["people"], [])
		self.assertEqual(len(self.beat(PUBLISHER)["people"]), 1, "they do see who is editing")
		frappe.cache.execute_command("DEL", presence._key())
		original = licence.is_read_only
		licence.is_read_only = lambda *a, **k: True
		try:
			self.beat(DESIGNER)
		finally:
			licence.is_read_only = original
		self.assertEqual(self.beat(EDITOR)["people"], [])

	def test_the_page_list_names_the_others(self):
		self.beat(DESIGNER)
		self.beat(DESIGNER, tab="b")
		self.assertEqual(api.pages(), {}, "not oneself")
		frappe.set_user(EDITOR)
		self.assertEqual(api.pages(), {self.home: [frappe.utils.get_fullname(DESIGNER)]})

	def test_strangers_and_odd_input(self):
		for user in ("Guest", "dm-outsider@example.com"):
			if not frappe.db.exists("User", user):
				continue
			frappe.set_user(user)
			for call in (lambda: api.beat(self.place, "a" * 10), lambda: api.leave("a" * 10), api.pages):
				with attempt(self, frappe.PermissionError):
					call()
		frappe.set_user(DESIGNER)
		for place in ("", "page:", "page:none", "user:Administrator", "record:studio.service", "record:x:y"):
			with attempt(self, frappe.DoesNotExistError):
				api.beat(place, "a" * 10)
		api.beat(self.place, "<script>")
		self.assertEqual(presence._entries(), {})
		api.beat(self.place, "a" * 10, spot="<b>" * 50)
		self.assertIsNone(next(iter(presence._entries().values()))["spot"])

	def test_too_many_entries_change_nothing(self):
		limit, presence.MAX_ENTRIES = presence.MAX_ENTRIES, 1
		try:
			self.beat(DESIGNER)
			self.beat(EDITOR)
			self.beat(DESIGNER, spot="s_new")
		finally:
			presence.MAX_ENTRIES = limit
		self.assertEqual([e["spot"] for e in presence._entries().values()], ["s_new"])
