"""Sign-up (R96): who can use it, what a request may contain, approval, taking a spare site and handing it over.

The sites are folders in a temporary place here; e2e/signup_check.py uses real ones."""

import json
import os
import re
import shutil
import tempfile
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime

from abenext_studio import signup as commands
from abenext_studio import signup_site
from abenext_studio.api import signup as api
from abenext_studio.engine import signup, start
from abenext_studio.licensing import licence
from abenext_studio.tests import licence_for_tests as fixture

CODE = "ABX-STUD-1234-5678-9ABC"


class SignupCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.clean()
		self.sites = tempfile.mkdtemp()
		self.mails = []
		self.handed = []
		self.answer = {"link": "http://new/update-password?key=x"}
		self.patches = [
			patch.dict(frappe.local.conf, {"studio_signup_desk": 1, "ssl_certificate": "/c.pem", "ssl_certificate_key": "/k.pem"}),
			patch.object(signup, "_sites", lambda: self.sites),
			patch.object(signup.mail, "can_send", lambda: True),
			patch.object(frappe, "sendmail", lambda **kw: self.mails.append(kw)),
			patch.object(signup, "_hand_over", self.hand_over),
		]
		for p in self.patches:
			p.start()
		self.rules(enabled=1, base_domain="sites.example.com", privacy_url="https://example.com/privacy", terms_url="", approve_first=1, require_code=1, daily_limit=10, per_person=1, notify="owner@example.com")

	def tearDown(self):
		for p in reversed(self.patches):
			p.stop()
		shutil.rmtree(self.sites)
		self.clean()

	def clean(self):
		frappe.db.delete(signup.DOCTYPE)
		frappe.db.delete("Singles", {"doctype": signup.SETTINGS})
		frappe.clear_document_cache(signup.SETTINGS, signup.SETTINGS)
		frappe.db.commit()

	def rules(self, **values):
		doc = frappe.get_doc(signup.SETTINGS)
		doc.update(values)
		doc.save()

	def hand_over(self, site, doc, code):
		self.handed.append((site, doc.name, code))
		return self.answer

	def spare(self, name="spare-0a", **config):
		os.makedirs(f"{self.sites}/{name}")
		with open(f"{self.sites}/{name}/site_config.json", "w") as f:
			json.dump({"db_name": "_x", "studio_spare": "ready", "pause_scheduler": 1, **config}, f)
		return name

	def ask(self, **kw):
		before = len(self.mails)
		signup.request(**{"business": "Bloom", "person": "Amira", "email": "amira@example.com", "address": "bloom", **kw})
		return self.token() if len(self.mails) > before else None

	def token(self):
		found = re.findall(r"/studio-signup/([\w-]+)", self.mails[-1]["message"])
		return found[0] if found else None

	def one(self, email="amira@example.com"):
		return frappe.get_last_doc(signup.DOCTYPE, {"email": email})

	def approved(self, **kw):
		signup.confirm(self.ask(**kw), kw.get("address", "bloom"))
		self.one(kw.get("email", "amira@example.com")).approve()
		return self.token()


class TestDesk(SignupCase):
	def test_only_the_servers_config_makes_a_site_a_desk(self):
		frappe.local.conf["studio_signup_desk"] = 0
		for call in (lambda: signup.request("a", "b", "c@example.com", "bloom"), lambda: signup.create("x"), lambda: signup.by_token("x")):
			self.assertRaises(frappe.DoesNotExistError, call)
		self.assertFalse(commands.prepare(1)["made"])

	def test_it_stays_closed_until_everything_is_set(self):
		self.assertEqual(signup.problems(), [])
		self.rules(privacy_url="")
		self.assertIn("privacy", signup.problems()[0])
		self.assertRaises(signup.SignupError, self.ask)
		self.rules(privacy_url="https://example.com/privacy", enabled=0)
		self.assertRaises(signup.SignupError, self.ask)
		self.assertRaises(frappe.ValidationError, self.rules, privacy_url="javascript:alert(1)")
		frappe.clear_messages()

	def test_guests_cant_read_requests_or_rules(self):
		self.ask()
		frappe.set_user("Guest")
		try:
			for doctype in (signup.DOCTYPE, signup.SETTINGS):
				self.assertFalse(frappe.has_permission(doctype, "read"))
		finally:
			frappe.set_user("Administrator")


class TestRequest(SignupCase):
	def test_addresses(self):
		for bad in ("ab", "-bloom", "bloom-", "xn--bloom", "bl oom", "../etc", "a" * 41, "www", "abenext", "بلوم", "a.b"):
			with self.assertRaises(signup.SignupError, msg=bad):
				signup.clean_address(bad)
		self.assertEqual(signup.clean_address(" Bloom-2 "), "bloom-2")
		self.assertTrue(signup.is_free("bloom"))
		os.makedirs(f"{self.sites}/bloom.sites.example.com")
		self.assertFalse(signup.is_free("bloom"))

	def test_the_link_is_only_kept_as_a_hash(self):
		token = self.ask()
		doc = self.one()
		self.assertEqual(doc.status, "Unconfirmed")
		self.assertNotIn(token, json.dumps(doc.as_dict(), default=str))
		self.assertEqual(signup.by_token(token).name, doc.name)
		for wrong in (None, "", "x", token[:-1], doc.token_hash):
			self.assertRaises(signup.SignupError, signup.by_token, wrong)

	def test_names_are_text_in_emails(self):
		self.ask(business="<img src=x onerror=alert(1)>", person="<b>A</b>")
		self.assertNotIn("<img", self.mails[-1]["message"])
		self.assertNotIn("<b>A", self.mails[-1]["message"])

	def test_wrong_details(self):
		for wrong in ({"business": ""}, {"business": "x" * 61}, {"person": " "}, {"email": "amira"}, {"email": "a@example.com, b@example.com"}):
			with self.assertRaises(signup.SignupError, msg=wrong):
				self.ask(**wrong)
		self.assertEqual(self.mails, [])
		self.ask(time_zone="Moon/Base")
		self.assertFalse(self.one().time_zone)

	def test_a_known_email_gets_the_same_answer_and_another_email(self):
		signup.confirm(self.ask(), "bloom")
		self.assertIsNone(self.ask(address="bloom-two"))
		self.assertIn("already", self.mails[-1]["subject"])
		self.assertEqual(frappe.db.count(signup.DOCTYPE), 1)

	def test_one_inbox_isnt_flooded(self):
		for i in range(6):
			self.ask(address=f"bloom-{i}")
		self.assertEqual(len(self.mails), signup.MAILS_PER_ADDRESS)

	def test_programs_and_people_who_dont_agree(self):
		self.assertEqual(api.request.__wrapped__.__wrapped__("Bloom", "A", "a@example.com", "bloom", agree=1, website="spam"), {"sent": True})
		self.assertEqual(self.mails, [])
		self.assertRaises(signup.SignupError, api.request.__wrapped__.__wrapped__, "Bloom", "A", "a@example.com", "bloom")

	def test_an_email_that_cant_be_sent_leaves_a_clear_answer(self):
		with patch.object(frappe, "sendmail", side_effect=OSError("no server")):
			self.assertRaisesRegex(signup.SignupError, "couldn't be sent", self.ask)


class TestApproval(SignupCase):
	def test_an_address_is_kept_from_the_moment_the_email_is_confirmed(self):
		first, second = self.ask(), self.ask(email="other@example.com")
		signup.confirm(first, "bloom")
		self.assertRaisesRegex(signup.SignupError, "taken", signup.confirm, second, "bloom")
		self.assertEqual(signup.confirm(second, "bloom-uk").address, "bloom-uk")
		self.assertEqual(signup.confirm(first, "something-else").address, "bloom")  # can't be changed afterwards

	def test_the_owner_decides(self):
		token = self.ask()
		signup.confirm(token, "bloom")
		self.assertEqual(self.mails[-1]["recipients"], ["owner@example.com"])
		self.assertRaises(signup.SignupError, signup.create, token, CODE)
		self.one().approve()
		self.assertRaises(signup.SignupError, signup.by_token, token)  # the approval brings a new link
		self.assertEqual(self.one().status, "Approved")
		self.assertRaises(frappe.ValidationError, self.one().decline)

	def test_declining_frees_the_address(self):
		token = self.ask()
		signup.confirm(token, "bloom")
		self.one().decline()
		self.assertTrue(signup.is_free("bloom"))
		self.assertRaises(signup.SignupError, signup.by_token, token)

	def test_only_the_owner_can_approve(self):
		signup.confirm(self.ask(), "bloom")
		doc = self.one()
		frappe.set_user("Guest")
		try:
			with patch.dict(frappe.local.flags, {"in_test": False}):  # Frappe skips this check while tests run
				self.assertRaises(frappe.PermissionError, doc.approve)
				self.assertRaises(frappe.PermissionError, doc.decline)
		finally:
			frappe.set_user("Administrator")

	def test_without_approval_it_goes_on_at_once(self):
		self.rules(approve_first=0)
		self.assertEqual(signup.confirm(self.ask(), "bloom").status, "Approved")


class TestCreate(SignupCase):
	def test_a_spare_site_moves_to_the_address(self):
		self.spare()
		token = self.approved()
		self.assertEqual(signup.create(token, CODE.lower()), {"link": self.answer["link"]})
		site = "bloom.sites.example.com"
		self.assertEqual(os.listdir(self.sites), [site])
		config = signup._config(site)
		self.assertEqual((config["studio_signup"], config["db_name"]), (self.one().name, "_x"))
		self.assertTrue(config["host_name"].split("://")[1].startswith(site))
		self.assertNotIn("studio_spare", config)
		self.assertNotIn("pause_scheduler", config)
		self.assertEqual((config["ssl_certificate"], config["ssl_certificate_key"]), ("/c.pem", "/k.pem"))
		self.assertEqual(self.handed, [(site, self.one().name, CODE)])
		self.assertEqual(self.one().status, "Ready")
		self.assertNotIn(CODE, json.dumps(self.one().as_dict(), default=str))
		signup.create(token)  # again: the same site
		self.assertEqual(os.listdir(self.sites), [site])

	def test_no_code_no_site(self):
		self.spare()
		token = self.approved()
		for wrong in (None, "hello"):
			self.assertRaises(signup.SignupError, signup.create, token, wrong)
		self.assertEqual(signup.spares(), ["spare-0a"])

	def test_a_refused_code_can_be_corrected(self):
		self.spare()
		token = self.approved()
		self.answer = {"message": "This code isn't valid.", "expected": True}
		self.assertRaisesRegex(signup.SignupError, "isn't valid", signup.create, token, CODE)
		self.assertEqual((self.one().status, self.one().last_error), ("Creating", "This code isn't valid."))
		self.answer = {"link": "http://x"}
		signup.create(token, CODE)
		self.assertEqual(self.one().status, "Ready")
		self.assertEqual(len(os.listdir(self.sites)), 1)

	def test_a_crash_isnt_shown_to_the_customer(self):
		self.spare()
		token = self.approved()
		self.answer = {"message": "Traceback: secret path"}
		with self.assertRaises(signup.SignupError) as e:
			signup.create(token, CODE)
		self.assertNotIn("secret", str(e.exception))
		self.assertIn("secret", self.one().last_error)

	def test_without_spare_sites_the_owner_is_told(self):
		token = self.approved()
		self.assertRaisesRegex(signup.SignupError, "wasn't used", signup.create, token, CODE)
		self.assertIn("No spare sites", self.mails[-1]["subject"])
		self.assertEqual(self.one().status, "Approved")
		self.spare()
		signup.create(token, CODE)

	def test_somebody_elses_site_is_never_touched(self):
		self.spare()
		token = self.approved()
		os.makedirs(f"{self.sites}/bloom.sites.example.com")
		self.assertRaises(signup.SignupError, signup.create, token, CODE)
		self.assertEqual(self.handed, [])
		self.assertEqual(signup.spares(), ["spare-0a"])

	def test_the_daily_limit(self):
		self.rules(daily_limit=1)
		self.spare("spare-1")
		self.spare("spare-2")
		signup.create(self.approved(), CODE)
		token = self.approved(email="b@example.com", address="second")
		self.assertRaisesRegex(signup.SignupError, "today", signup.create, token, CODE)

	def test_unfinished_sites_arent_spares(self):
		self.spare("spare-half", studio_spare="making")
		os.makedirs(f"{self.sites}/spare-empty")
		self.assertEqual(signup.spares(), [])

	def test_clean_up(self):
		self.ask()
		self.approved(email="b@example.com", address="second")
		frappe.db.sql("update `tabStudio Sign-up` set modified=%s", add_days(now_datetime(), -8))
		signup.purge()
		self.assertEqual([r.address for r in frappe.get_all(signup.DOCTYPE, fields=["address"])], ["second"])
		frappe.db.sql("update `tabStudio Sign-up` set modified=%s", add_days(now_datetime(), -31))
		signup.purge()
		self.assertEqual(frappe.db.count(signup.DOCTYPE), 0)


class TestHandOver(FrappeTestCase):
	"""The part that runs inside the new site."""

	EMAIL = "new.customer@example.com"

	def setUp(self):
		frappe.set_user("Administrator")
		self.forget()
		self.order = {"id": "abc", "business": "Bloom", "person": "Amira", "email": self.EMAIL, "time_zone": "Asia/Dubai", "code": "", "needs_code": True}
		self.zone = frappe.db.get_single_value("System Settings", "time_zone")

	def tearDown(self):
		frappe.set_user("Administrator")
		fixture.use_active_licence()
		self.forget()
		frappe.db.set_single_value("System Settings", {"time_zone": self.zone, "default_app": None})
		frappe.db.commit()

	def forget(self):
		start.start_over()
		if frappe.db.exists("User", self.EMAIL):
			frappe.delete_doc("User", self.EMAIL, force=True)
		frappe.db.commit()

	def test_it_refuses_every_site_that_doesnt_wait_for_this_order(self):
		self.assertIn("isn't waiting", signup_site.hand_over(self.order)["message"])
		with patch.dict(frappe.local.conf, {"studio_signup": "other"}):
			self.assertIn("isn't waiting", signup_site.hand_over(self.order)["message"])
		self.assertFalse(frappe.db.exists("User", self.EMAIL))

	def test_the_customer_becomes_studio_administrator_and_nothing_more(self):
		with patch.dict(frappe.local.conf, {"studio_signup": "abc"}):
			first = signup_site.hand_over(self.order)
			self.assertIn("/update-password?key=", first["link"])
			roles = set(frappe.get_roles(self.EMAIL))
			self.assertIn("Studio Administrator", roles)
			self.assertNotIn("System Manager", roles)
			self.assertTrue(frappe.is_setup_complete())
			self.assertIn("/update-password", signup_site.hand_over(self.order)["link"])  # the link got lost
			frappe.db.set_value("User", self.EMAIL, "last_password_reset_date", frappe.utils.today())
			self.assertIn("/login", signup_site.hand_over(self.order)["link"])  # never a new link for a used account

	def test_the_customers_address_opens_their_website(self):
		from abenext_studio.api.website import create_website
		from abenext_studio.tests.test_start import clear

		for conf, routing in (({"studio_signup": "abc"}, "Studio pages and home page"), ({}, "Studio pages")):
			clear()
			with patch.dict(frappe.local.conf, conf):
				create_website("Bloom", "signup-routing")
			self.assertEqual(frappe.db.get_value("Studio Website", {}, "public_routing"), routing)
		clear()

	def test_a_code_is_needed_even_after_a_wrong_one(self):
		licence._store({"entitlement": None})
		with patch.dict(frappe.local.conf, {"studio_signup": "abc"}):
			self.assertTrue(signup_site.hand_over(self.order)["expected"])
			with patch.object(licence, "activate", side_effect=licence.LicenceError("Not valid.")):
				self.assertEqual(signup_site.hand_over({**self.order, "code": CODE}), {"message": "Not valid.", "expected": True})
			self.assertFalse(frappe.db.exists("User", self.EMAIL))
			with patch.object(licence, "activate", side_effect=lambda code: fixture.use_active_licence()) as used:
				self.assertIn("link", signup_site.hand_over({**self.order, "code": CODE}))
			used.assert_called_once_with(CODE)
