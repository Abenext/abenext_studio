"""One login from the customer's Abenext account into the Studio console (R109)."""

import time
from unittest.mock import patch

import frappe

from abenext_studio.engine import accounts, handoff
from abenext_studio.tests.test_accounts import CODE, AccountCase

SECRET = "s" * 40


class TestHandoff(AccountCase):
	def setUp(self):
		super().setUp()
		self.used = {}
		for p in (
			patch.dict(frappe.local.conf, {"studio_handoff_secret": SECRET}),
			patch.object(handoff, "_seen", lambda key: key in self.used),
			patch.object(handoff, "_remember", lambda key: self.used.__setitem__(key, 1)),
		):
			p.start()
			self.patches.append(p)

	def tearDown(self):
		super().tearDown()
		for email in ("owner@crescent.example.com", "other@crescent.example.com"):
			if frappe.db.exists("User", email):
				frappe.delete_doc("User", email, force=True)
		frappe.db.commit()

	def ticket(self, **over):
		payload = {
			"v": 1, "licence": "ABX-LIC-0000000009", "email": "Owner@Crescent.example.com", "name": "Sana Owner",
			"company": "Crescent Traders", "code": CODE, "exp": int(time.time()) + 120, "nonce": frappe.generate_hash(length=16),
		}  # fmt: skip
		payload.update(over)
		return handoff.sign({k: v for k, v in payload.items() if v is not None}, SECRET)

	def test_a_new_customer_gets_an_account_with_the_licence_and_no_password_or_form(self):
		user = handoff.enter(self.ticket())
		self.assertEqual(user, "owner@crescent.example.com")
		account = frappe.get_doc(accounts.ACCOUNT, {"user": user})
		self.assertEqual(
			(account.account_name, account.slug, account.licence_id),
			("Crescent Traders", "crescent-traders", "ABX-LIC-0000000009"),
		)
		self.assertEqual(self.server.bound[0], "crescent-traders.accounts.sites.example.com")
		self.assertEqual(frappe.db.get_value("User", user, "user_type"), "Website User")
		self.assertIn(accounts.ROLE, frappe.get_roles(user))

	def test_next_time_the_same_account_without_a_code(self):
		handoff.enter(self.ticket())
		self.assertEqual(handoff.enter(self.ticket(code=None)), "owner@crescent.example.com")
		self.assertEqual(frappe.db.count(accounts.ACCOUNT, {"user": "owner@crescent.example.com"}), 1)

	def test_tickets_that_are_forged_old_or_used_are_refused(self):
		t = self.ticket()
		with self.assertRaisesRegex(handoff.HandoffError, "isn't valid"):
			handoff.enter(t[:-2] + ("00" if not t.endswith("00") else "11"))
		with self.assertRaisesRegex(handoff.HandoffError, "isn't valid"):
			handoff.enter(
				handoff.sign(
					{"v": 1, "licence": "x", "email": "a@b.co", "exp": int(time.time()) + 60, "nonce": "n"},
					"w" * 40,
				)
			)
		with self.assertRaisesRegex(handoff.HandoffError, "expired"):
			handoff.enter(self.ticket(exp=int(time.time()) - 1))
		handoff.enter(t)
		with self.assertRaisesRegex(handoff.HandoffError, "used already"):
			handoff.enter(t)

	def test_never_a_staff_login_or_someone_elses_account(self):
		with self.assertRaisesRegex(handoff.HandoffError, "staff login"):
			handoff.enter(self._staff())
		frappe.delete_doc("User", "other@crescent.example.com", force=True)
		handoff.enter(self.ticket())
		with self.assertRaisesRegex(handoff.HandoffError, "belongs to another login"):
			handoff.enter(self.ticket(email="other@crescent.example.com", code=None))

	def _staff(self):
		if not frappe.db.exists("User", "other@crescent.example.com"):
			u = frappe.get_doc(
				{
					"doctype": "User",
					"email": "other@crescent.example.com",
					"first_name": "Staff",
					"user_type": "System User",
					"send_welcome_email": 0,
				}
			)
			u.append("roles", {"role": "System Manager"})
			u.insert(ignore_permissions=True)
		return self.ticket(email="other@crescent.example.com")

	def test_no_secret_no_entry_and_only_on_the_console_site(self):
		t = self.ticket()
		with (
			patch.dict(frappe.local.conf, {"studio_handoff_secret": "short"}),
			self.assertRaisesRegex(handoff.HandoffError, "isn't set up"),
		):
			handoff.enter(t)
		with (
			patch.dict(frappe.local.conf, {"studio_signup_desk": 0}),
			self.assertRaises(handoff.HandoffError),
		):
			handoff.enter(self.ticket())

	def test_a_taken_company_name_gets_the_next_free_address(self):
		self.opened()  # the sign-up account "bloom", which holds the fake server's only licence
		with self.assertRaises(handoff.HandoffError):  # the second activation is refused by the fake server
			handoff.enter(self.ticket(company="Bloom", licence="ABX-LIC-0000000010"))
		self.assertEqual(
			frappe.db.get_value(accounts.ACCOUNT, {"user": "owner@crescent.example.com"}, "slug"), "bloom-2"
		)
