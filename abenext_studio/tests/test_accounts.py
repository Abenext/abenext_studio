"""Accounts for several websites (R104): opening one, its licence, new websites from spare sites, opening and removing
them, the plan's limits, and signing in on a website from the console.

abenext.com is played by FakeServer below, which keeps the licensing server's rules (abenext_server
api_v2.site_code/release_site/websites, tested there). The sites are folders in a temporary place here."""

import base64
import hashlib
import hmac
import json
import os
import time
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.password import get_decrypted_password

from abenext_studio import signup_site
from abenext_studio.api import account_login
from abenext_studio.api import accounts as api
from abenext_studio.engine import accounts, media, signup
from abenext_studio.licensing import licence
from abenext_studio.licensing.abenext_licence_check import canonical
from abenext_studio.tests import licence_for_tests as fixture
from abenext_studio.tests.test_signup import SignupCase

CODE = "ABX-STUD-1234-5678-9ABC"


class FakeServer:
	"""abenext.com for one software house licence with a website limit."""

	def __init__(self, limit=2, storage=1024):
		self.limit, self.storage = limit, storage
		self.state = "active"
		self.secret = "account-secret"
		self.bound = None  # (site_domain, installation_id)
		self.places = {}  # website domain -> code
		self.calls = []

	def sign(self, payload):
		return {"alg": "Ed25519", "kid": fixture.KID, "payload": payload, "signature": base64.b64encode(fixture.KEY.sign(canonical(payload))).decode()}

	def entitlement(self):
		now = int(time.time())
		site, inst = self.bound
		return self.sign(
			{
				"type": "entitlement", "version": 2, "iss": "abenext.com", "aud": inst, "entitlement_id": "EN-1",
				"product": "abenext_studio", "licence_id": "ABX-LIC-0000000009", "customer_id": "", "installation_id": inst,
				"site_domain": site, "plan": "studio-5", "state": self.state,
				"read_only_reason": None if self.state != "read_only" else "expired",
				"paid_through": fixture.day(30), "grace_until": fixture.day(40), "issued_at": now, "refresh_after": now + 3600,
				"offline_valid_until": now + 7 * 86400, "revocation_epoch": 0, "features": [], "meters": {},
			}
		)  # fmt: skip

	def counts(self):
		return {"site_limit": self.limit or None, "sites_used": len(self.places), "storage_mb": self.storage or None}

	def __call__(self, endpoint, raw, headers):
		body = json.loads(raw)
		self.calls.append(endpoint)
		if endpoint == "activate":
			if body["activation_code"] != CODE or self.bound:
				return 404, {"ok": False, "error": {"code": "ACTIVATION_CODE_INVALID"}}
			self.bound = (body["site_domain"], body["installation_id"])
			return 200, {"ok": True, "licence_id": "ABX-LIC-0000000009", "signing_secret": self.secret, "entitlement": self.entitlement(), "keys": [{"kid": fixture.KID, "alg": "Ed25519", "public_key": fixture.PUBLIC}]}
		expected = hmac.new(self.secret.encode(), raw, hashlib.sha256).hexdigest()
		if headers.get("X-Abenext-Signature") != expected or (body["site_domain"], body["installation_id"]) != self.bound:
			return 401, {"ok": False, "error": {"code": "BAD_SIGNATURE"}}
		if endpoint == "entitlement":
			return 200, {"ok": True, "entitlement": self.entitlement()}
		if endpoint == "websites":
			return 200, {"ok": True, "websites": [{"website_domain": d} for d in self.places], **self.counts()}
		if endpoint == "site_code":
			if self.state == "read_only":
				return 402, {"ok": False, "error": {"code": "LICENCE_READ_ONLY"}}
			domain = body["website_domain"]
			if domain not in self.places and self.limit and len(self.places) >= self.limit:
				return 402, {"ok": False, "error": {"code": "SITE_LIMIT_REACHED"}}
			self.places[domain] = f"ABX-STUD-0000-0000-{len(self.places):04d}"
			return 200, {"ok": True, "activation_code": self.places[domain], "website_domain": domain, **self.counts()}
		if endpoint == "release_site":
			released = self.places.pop(body["website_domain"], None) is not None
			return 200, {"ok": True, "released": released, **self.counts()}
		raise AssertionError(endpoint)


class AccountCase(SignupCase):
	def setUp(self):
		super().setUp()
		frappe.db.delete(accounts.WEBSITE)
		frappe.db.delete(accounts.ACCOUNT)
		self.rules(accounts=1)
		self.server = FakeServer()
		self.processes = []
		self.site_answer = None
		licence._store({"trusted_keys": json.dumps({fixture.KID: fixture.PUBLIC})})
		for p in (patch.object(accounts, "_post", self.server), patch.object(accounts, "_site_process", self.site_process)):
			p.start()
			self.patches.append(p)

	def tearDown(self):
		super().tearDown()
		frappe.set_user("Administrator")
		frappe.db.delete(accounts.WEBSITE)
		frappe.db.delete(accounts.ACCOUNT)
		if frappe.db.exists("User", "amira@example.com"):
			frappe.delete_doc("User", "amira@example.com", force=True)
		fixture.use_active_licence()
		frappe.db.commit()

	def site_process(self, site, action, order):
		self.processes.append((site, action, order))
		if self.site_answer is not None:
			return self.site_answer
		return {"link": f"http://{site}/api/method/abenext_studio.api.account_login.enter?token=t"}

	def opened(self, code=CODE):
		signup.create(self.approved(), code)
		return frappe.get_last_doc(accounts.ACCOUNT)


class TestOpening(AccountCase):
	def test_a_sign_up_gives_an_account_and_a_console_login_not_a_website(self):
		token = self.approved()
		with self.assertRaisesRegex(signup.SignupError, "activation code"):
			signup.create(token)
		out = signup.create(token, CODE)
		self.assertIn("/update-password?key=", out["link"])
		account = frappe.get_last_doc(accounts.ACCOUNT)
		self.assertEqual((account.slug, account.user, account.licence_domain), ("bloom", "amira@example.com", "bloom.accounts.sites.example.com"))
		self.assertEqual(self.handed, [], "no website was made")
		self.assertEqual(os.listdir(self.sites), [])
		user = frappe.get_doc("User", "amira@example.com")
		self.assertEqual(user.user_type, "Website User")
		self.assertEqual({r.role for r in user.roles}, {accounts.ROLE})
		self.assertEqual(frappe.db.get_value("Role", accounts.ROLE, "home_page"), "studio-account", "a new password leads to the console")
		self.assertEqual(signup.describe(self.one()), {**signup.describe(self.one()), "status": "Ready", "accounts": True})
		self.assertIn("/studio-account", self.mails[-2]["message"], "the welcome email points to the console")
		again = signup.create(token, None)
		self.assertIn("link", again)
		self.assertEqual(frappe.db.count(accounts.ACCOUNT), 1)

	def test_the_licence_is_bound_to_the_account_and_its_secret_never_shown(self):
		account = self.opened()
		self.assertEqual(self.server.bound, ("bloom.accounts.sites.example.com", account.installation_id))
		self.assertEqual(get_decrypted_password(accounts.ACCOUNT, account.name, "signing_secret"), "account-secret")
		frappe.set_user("amira@example.com")
		shown = api.overview()
		self.assertEqual((shown["activated"], shown["state"], shown["site_limit"], shown["sites_used"], shown["storage_mb"]), (True, "active", 2, 0, 1024))
		self.assertNotIn("account-secret", json.dumps(shown))
		self.assertNotIn("entitlement", shown)

	def test_only_the_desk_and_only_the_owner(self):
		self.opened()
		with patch.dict(frappe.local.conf, {"studio_signup_desk": 0}), self.assertRaises(frappe.PermissionError):
			accounts.for_user("amira@example.com")
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			api.overview()
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			api.overview()  # a System Manager has no account; Desk is where they look

	def test_the_console_welcomes_visitors_without_showing_anything(self):
		from abenext_studio.www import studio_account

		self.opened()
		frappe.set_user("Guest")
		context = frappe._dict()
		with patch.object(accounts, "enabled", return_value=True):
			studio_account.get_context(context)
		self.assertTrue(context.guest)
		self.assertIsNone(context.state, "nothing about any account for visitors")
		html = frappe.render_template("abenext_studio/www/studio-account.html", context)
		self.assertIn('href="/studio-signup"', html)
		self.assertIn("/login?redirect-to=/studio-account", html)
		self.assertNotIn("Sign out", html)
		frappe.set_user("Administrator")


class TestWebsites(AccountCase):
	def setUp(self):
		super().setUp()
		self.account = self.opened()
		for name in ("spare-0a", "spare-0b", "spare-0c"):
			self.spare(name)

	def new(self, client="Crescent Textiles", address="crescent", domain=None):
		return accounts.new_website(frappe.get_doc(accounts.ACCOUNT, self.account.name), client, address, domain)

	def test_a_new_website_takes_a_spare_site_and_a_place_on_the_plan(self):
		out = self.new(domain="WWW.Crescent-Example.com")
		self.assertEqual(out["site"], "crescent.sites.example.com")
		config = signup._config("crescent.sites.example.com")
		row = frappe.get_last_doc(accounts.WEBSITE)
		self.assertEqual((config["studio_signup"], config["studio_storage_mb"], config["host_name"]), (row.name, 1024, signup.url("crescent.sites.example.com")))
		self.assertNotIn("studio_spare", config)
		self.assertEqual((row.status, row.client, row.domain), ("Ready", "Crescent Textiles", "www.crescent-example.com"))
		site, action, order = self.processes[-1]
		self.assertEqual((site, action, order["code"], order["email"], order["login"], order["domain"]), ("crescent.sites.example.com", "hand_over", "ABX-STUD-0000-0000-0000", "amira@example.com", True, "www.crescent-example.com"))
		self.assertEqual(frappe.db.get_value(accounts.ACCOUNT, self.account.name, "sites_used"), 1)
		self.assertIn("account_login.enter", out["link"])

	def test_the_plan_decides_how_many(self):
		self.new()
		self.new("Bloom Bakery", "bloom-bakery")
		with self.assertRaisesRegex(accounts.AccountError, "number of websites is reached"):
			self.new("Third", "third")
		self.assertEqual(len([n for n in os.listdir(self.sites) if n.startswith("spare-")]), 1, "the last spare site is still a spare")

	def test_taken_addresses_bad_names_and_no_spares(self):
		self.new()
		for address, text in (("crescent", "taken"), ("www", "can't be used"), ("a", "3 to 40")):
			with self.assertRaisesRegex(accounts.AccountError, text):
				self.new("Other", address)
		with self.assertRaisesRegex(accounts.AccountError, "client's name"):
			self.new("", "other")
		for name in os.listdir(self.sites):
			if name.startswith("spare-"):
				os.rename(f"{self.sites}/{name}", f"{self.sites}/used-{name}")
		used = len(self.server.places)
		with self.assertRaisesRegex(accounts.AccountError, "can't be created right now"):
			self.new("Late", "late")
		self.assertEqual(len(self.server.places), used, "no place of the plan was used")
		self.assertIn("No spare sites", self.mails[-1]["subject"])

	def test_the_address_chosen_at_sign_up_is_the_accounts_own(self):
		self.new("Bloom", "bloom")  # the account signed up as "bloom"
		self.assertEqual(frappe.db.get_value(accounts.WEBSITE, {"address": "bloom"}, "status"), "Ready")
		other = frappe.get_doc({**frappe.get_doc(signup.DOCTYPE, self.account.signup).as_dict(), "name": None, "address": "kept", "email": "x@example.com"})
		other.db_insert()
		with self.assertRaisesRegex(accounts.AccountError, "taken"):
			self.new("Other", "kept")  # another sign-up's address stays theirs

	def test_a_failed_hand_over_can_be_finished_without_a_second_place(self):
		self.site_answer = {"message": "boom"}
		with self.assertRaisesRegex(accounts.AccountError, "try again"):
			self.new()
		row = frappe.get_last_doc(accounts.WEBSITE)
		self.assertEqual((row.status, row.last_error), ("Creating", "boom"))
		self.site_answer = None
		out = accounts.finish(frappe.get_doc(accounts.ACCOUNT, self.account.name), row.name)
		self.assertIn("link", out)
		self.assertEqual(frappe.db.get_value(accounts.WEBSITE, row.name, "status"), "Ready")
		self.assertEqual(len(self.server.places), 1)

	def test_open_and_remove_only_own_websites(self):
		self.new()
		row = frappe.get_last_doc(accounts.WEBSITE)
		frappe.set_user("amira@example.com")
		self.assertIn("link", api.open_website(row.name))
		self.assertEqual(self.processes[-1][1:], ("login", {"id": row.name, "email": "amira@example.com"}))
		api.remove_website(row.name)
		self.assertEqual(frappe.db.get_value(accounts.WEBSITE, row.name, "status"), "Removed")
		self.assertEqual(self.server.places, {}, "the place is free again")
		self.assertTrue(os.path.isdir(f"{self.sites}/crescent.sites.example.com"), "the site itself is never deleted")
		with self.assertRaises(accounts.AccountError):
			api.open_website(row.name)
		frappe.set_user("Administrator")
		other = frappe.get_doc({"doctype": accounts.ACCOUNT, "account_name": "Other", "slug": "other", "status": "Active", "installation_id": "x", "licence_domain": "other.accounts.sites.example.com"}).insert()
		with self.assertRaises(frappe.PermissionError):
			accounts.open_website(other, row.name)

	def test_an_inactive_licence_or_a_suspended_account_adds_nothing(self):
		self.server.state = "read_only"
		accounts.sync(frappe.get_doc(accounts.ACCOUNT, self.account.name))
		with self.assertRaisesRegex(accounts.AccountError, "isn't active"):
			self.new()
		self.server.state = "active"
		accounts.sync(frappe.get_doc(accounts.ACCOUNT, self.account.name))
		frappe.db.set_value(accounts.ACCOUNT, self.account.name, "status", "Suspended")
		with self.assertRaisesRegex(accounts.AccountError, "suspended"):
			self.new()


class TestOnTheWebsite(FrappeTestCase):
	"""The parts that run inside the client's site."""

	EMAIL = "studio.person@example.com"

	def setUp(self):
		frappe.set_user("Administrator")
		if not frappe.db.exists("User", self.EMAIL):
			u = frappe.get_doc({"doctype": "User", "email": self.EMAIL, "first_name": "Studio", "send_welcome_email": 0})
			u.append("roles", {"role": "Studio Administrator"})
			u.insert(ignore_permissions=True)
		self.manager = getattr(frappe.local, "login_manager", None)
		frappe.local.login_manager = frappe._dict(login_as=lambda user: setattr(self, "logged_in", user), logout=lambda **kw: None)
		self.logged_in = None

	def tearDown(self):
		frappe.local.login_manager = self.manager
		frappe.set_user("Administrator")
		frappe.delete_doc("User", self.EMAIL, force=True)
		frappe.local.response = frappe._dict()
		frappe.db.commit()

	def token_of(self, link):
		return link.split("token=")[1]

	def test_a_login_link_works_once_for_a_studio_person(self):
		with patch.dict(frappe.local.conf, {"studio_signup": "row-1"}):
			self.assertIn("message", signup_site.login({"id": "other", "email": self.EMAIL}))
			link = signup_site.login({"id": "row-1", "email": self.EMAIL})["link"]
		account_login.enter(self.token_of(link))
		self.assertEqual((self.logged_in, frappe.local.response["location"]), (self.EMAIL, "/studio"))
		self.logged_in = None
		account_login.enter(self.token_of(link))
		self.assertIsNone(self.logged_in, "used once only")
		self.assertIn("/login", frappe.local.response["location"])

	def test_never_for_desk_people(self):
		frappe.get_doc("User", self.EMAIL).add_roles("System Manager")
		account_login.enter(self.token_of(signup_site.login_link(self.EMAIL)))
		self.assertIsNone(self.logged_in)
		account_login.enter("made-up")
		self.assertIsNone(self.logged_in)

	def test_the_plans_storage_caps_the_websites_own_setting(self):
		before = media.quota_bytes()
		with patch.dict(frappe.local.conf, {"studio_storage_mb": 100}):
			self.assertEqual(media.quota_bytes(), min(before, 100 * 1024 * 1024) or 100 * 1024 * 1024)
		self.assertEqual(media.quota_bytes(), before)

	def test_a_local_licensing_server_only_on_development_test_sites(self):
		local = "http://licence.localhost:8010/api/method/abenext_server.api_v2."
		with patch.dict(frappe.local.conf, {"studio_licence_server": local, "developer_mode": 1, "allow_tests": 1}):
			self.assertEqual(licence._server(), local)
		for flags in ({"developer_mode": 0, "allow_tests": 1}, {"developer_mode": 1, "allow_tests": 0}):
			with patch.dict(frappe.local.conf, {"studio_licence_server": local, **flags}):
				self.assertEqual(licence._server(), licence.SERVER)
