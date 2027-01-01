"""An account that stops paying (R107): grace, paused, deleted; Hold; removed websites; the paused page."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.utils import add_days, add_to_date, getdate, now_datetime, today

from abenext_studio.api import customers as customers_api
from abenext_studio.engine import accounts, helper, lapse, signup
from abenext_studio.engine.public_runtime import PAUSED, StudioPausedRenderer
from abenext_studio.tests.test_accounts import AccountCase


class LapseCase(AccountCase):
	def setUp(self):
		super().setUp()
		self.account = self.opened()
		for name in ("spare-0a", "spare-0b"):
			self.spare(name)
		accounts.new_website(frappe.get_doc(accounts.ACCOUNT, self.account.name), "Crescent Textiles", "crescent", None)
		self.site = "crescent.sites.example.com"

	def state(self, state, reason=None, synced=None, **more):
		frappe.db.set_value(
			accounts.ACCOUNT,
			self.account.name,
			{"licence_state": state, "lapse_reason": reason, "last_synced": synced or now_datetime(), "last_error": None, "grace_until": add_days(today(), 5), **more},
		)
		return frappe.get_doc(accounts.ACCOUNT, self.account.name)

	def run_step(self, state, reason=None, **more):
		lapse.step(self.state(state, reason, **more))
		return frappe.get_doc(accounts.ACCOUNT, self.account.name)

	def paused(self):
		return signup._config(self.site).get("studio_paused")

	def subjects(self):
		return [m["subject"] for m in self.mails]


class TestClock(LapseCase):
	def test_grace_warns_once_and_changes_nothing(self):
		self.run_step("grace")
		self.run_step("grace")
		self.assertEqual(sum("payment is due" in s for s in self.subjects()), 1)
		self.assertIsNone(self.paused())
		self.run_step("grace", grace_until=add_days(today(), 3))
		self.assertTrue(any("pause in 7 days" in s for s in self.subjects()))

	def test_an_expired_licence_pauses_then_deletes_after_the_kept_days(self):
		account = self.run_step("read_only", "expired")
		self.assertEqual(self.paused(), str(getdate(today())))
		self.assertEqual((account.paused_on, account.delete_on), (getdate(today()), getdate(add_days(today(), 30))))
		self.assertTrue(any("are paused" in s for s in self.subjects()))
		self.assertEqual(lapse.due(), [], "nothing is deleted before the date")
		frappe.db.set_value(accounts.ACCOUNT, self.account.name, "delete_on", today())
		self.assertEqual(lapse.due(), [{"site": self.site}])

	def test_only_expiry_starts_the_clock_never_a_suspension_or_a_stale_answer(self):
		for reason in ("suspended", "paused", "revoked"):
			self.assertFalse(self.run_step("read_only", reason).paused_on, reason)
		stale = add_to_date(now_datetime(), days=-3)
		self.assertFalse(self.run_step("read_only", "expired", synced=stale).paused_on)
		frappe.db.set_value(accounts.ACCOUNT, self.account.name, "last_error", "abenext.com didn't answer")
		lapse.step(frappe.get_doc(accounts.ACCOUNT, self.account.name))
		self.assertIsNone(self.paused())

	def test_paying_brings_everything_back(self):
		self.run_step("read_only", "expired")
		account = self.run_step("active")
		self.assertIsNone(self.paused())
		self.assertEqual((account.paused_on, account.delete_on, account.lapse_sent), (None, None, None), "the next lapse warns again")
		self.assertTrue(any("back online" in s for s in self.subjects()))

	def test_hold_stops_pausing_and_deleting(self):
		self.run_step("read_only", "expired")
		frappe.db.set_value(accounts.ACCOUNT, self.account.name, {"hold": 1, "delete_on": today()})
		self.assertEqual(lapse.due(), [])
		account = self.run_step("read_only", "expired", hold=1)
		self.assertIsNone(account.delete_on)
		lapse.hold(self.account.name, False)
		self.assertEqual(frappe.db.get_value(accounts.ACCOUNT, self.account.name, "delete_on"), getdate(add_days(today(), 30)), "the clock starts again")

	def test_switched_off_in_settings(self):
		self.rules(delete_unpaid=0)
		self.state("read_only", "expired", paused_on=today(), delete_on=today())
		self.assertEqual(lapse.due(), [])


class TestDeletion(LapseCase):
	def due_now(self):
		self.run_step("read_only", "expired")
		frappe.db.set_value(accounts.ACCOUNT, self.account.name, "delete_on", today())

	def test_drop_removes_the_database_and_folder_and_closes_the_account(self):
		self.due_now()
		config = signup._config(self.site)
		config.update({"db_name": "_abc123", "domains": [{"domain": "www.crescent.com", "ssl_certificate": "/etc/letsencrypt/live/www.crescent.com/fullchain.pem"}]})
		signup._write_config(self.site, config)
		ran = []

		class Cursor:
			def __enter__(self):
				return self

			def __exit__(self, *a):
				pass

			def execute(self, sql, args=None):
				ran.append((sql, args))

		class Conn:
			def cursor(self):
				return Cursor()

			commit = close = lambda self: None

		with patch("pymysql.connect", return_value=Conn()) as connect, patch("sys.stdin") as stdin:
			stdin.readline.return_value = "secret\n"
			out = lapse.drop(self.site)
		self.assertEqual(out, {"ok": True, "certs": ["www.crescent.com"]})
		self.assertEqual(connect.call_args.kwargs["password"], "secret")
		self.assertIn(("DROP DATABASE IF EXISTS `_abc123`", None), ran)
		self.assertFalse(os.path.exists(os.path.join(self.sites, self.site)))
		row = frappe.get_last_doc(accounts.WEBSITE, {"site": self.site})
		self.assertEqual(row.status, "Deleted")
		account = frappe.get_doc(accounts.ACCOUNT, self.account.name)
		self.assertEqual(account.status, "Closed")
		self.assertFalse(frappe.db.get_value("User", account.user, "enabled"))
		self.assertTrue(any("were deleted" in s for s in self.subjects()))
		self.assertNotIn("secret", json.dumps(out))

	def test_drop_refuses_what_isnt_due(self):
		self.run_step("read_only", "expired")
		self.assertFalse(lapse.drop(self.site)["ok"])
		self.assertTrue(os.path.isdir(os.path.join(self.sites, self.site)))
		self.assertFalse(lapse.drop("spare-0b")["ok"])

	def test_a_bad_database_name_stops_the_drop(self):
		self.due_now()
		config = signup._config(self.site)
		config["db_name"] = "x`; DROP DATABASE mysql; --"
		signup._write_config(self.site, config)
		self.assertFalse(lapse.drop(self.site)["ok"])
		self.assertTrue(os.path.isdir(os.path.join(self.sites, self.site)))

	def test_a_removed_website_is_deleted_after_its_kept_days_and_its_address_stays_taken_until_then(self):
		account = frappe.get_doc(accounts.ACCOUNT, self.account.name)
		name = frappe.get_last_doc(accounts.WEBSITE).name
		accounts.remove_website(account, name)
		row = frappe.get_doc(accounts.WEBSITE, name)
		self.assertEqual(getdate(row.delete_on), getdate(add_days(today(), 30)))
		self.assertEqual(lapse.due(), [])
		row.db_set("delete_on", today())
		self.assertEqual(lapse.due(), [{"site": self.site}])

	def test_the_helper_is_told_what_to_delete(self):
		self.due_now()
		with patch("abenext_studio.domain.requests", return_value=[]):
			self.assertEqual(helper.plan()["delete"], [{"site": self.site}])


class TestPausedPage(LapseCase):
	def renders(self, path):
		with patch.dict(frappe.local.conf, {"studio_paused": "2027-01-01"}), patch("abenext_studio.engine.public_runtime._request_route", return_value=path):
			return StudioPausedRenderer(path).can_render()

	def test_public_pages_are_paused_but_sign_in_and_studio_are_not(self):
		self.assertTrue(self.renders("/"))
		self.assertTrue(self.renders("/about"))
		for path in ("/login", "/studio", "/app/home", "/api/method/x", "/assets/a.css"):
			self.assertFalse(self.renders(path), path)
		response = StudioPausedRenderer("/").render()
		self.assertEqual(response.status_code, 503)
		self.assertIn("paused", response.get_data(as_text=True))
		self.assertEqual(response.get_data(as_text=True), PAUSED)

	def test_not_paused_renders_nothing(self):
		with patch("abenext_studio.engine.public_runtime._request_route", return_value="/"):
			self.assertFalse(StudioPausedRenderer("/").can_render())


class TestCustomersScreen(LapseCase):
	def test_lapsed_accounts_are_listed_with_hold(self):
		self.run_step("read_only", "expired")
		with patch.object(accounts, "enabled", return_value=True):
			out = customers_api.hold(self.account.name, 1)
		row = next(r for r in out["unpaid"] if r["name"] == self.account.name)
		self.assertEqual((row["hold"], row["websites"]), (1, 1))
		self.assertEqual(out["keep_days"], 30)


class TestOwnerDeletes(LapseCase):
	def row(self):
		return frappe.get_last_doc(accounts.WEBSITE, {"site": self.site})

	def test_the_owner_deletes_a_test_website_at_once_even_with_the_rule_off(self):
		self.rules(delete_unpaid=0)
		lapse.delete_website_now(self.row().name)
		self.assertEqual((self.row().status, getdate(self.row().delete_on)), ("Removed", getdate(today())))
		self.assertEqual(lapse.due(), [{"site": self.site}])
		self.assertIn("release_site", self.server.calls, "its place on the plan goes back to abenext.com")

	def test_deleting_an_account_closes_it_when_its_websites_are_gone_without_a_payment_email(self):
		out = lapse.delete_account_now(self.account.name)
		self.assertEqual(out["sites"], [self.site])
		self.assertEqual(frappe.db.get_value(accounts.ACCOUNT, self.account.name, "status"), "Suspended")
		before = len(self.mails)
		config = signup._config(self.site)
		config["db_name"] = "_abc123"
		signup._write_config(self.site, config)

		class Conn:
			def cursor(self):
				return self

			def __enter__(self):
				return self

			def __exit__(self, *a):
				pass

			def execute(self, *a):
				pass

			commit = close = lambda self: None

		with patch("pymysql.connect", return_value=Conn()), patch("sys.stdin") as stdin:
			stdin.readline.return_value = "pw\n"
			self.assertTrue(lapse.drop(self.site)["ok"])
		account = frappe.get_doc(accounts.ACCOUNT, self.account.name)
		self.assertEqual(account.status, "Closed")
		self.assertFalse(frappe.db.get_value("User", account.user, "enabled"))
		self.assertFalse(any("were deleted" in m["subject"] for m in self.mails[before:]))

	def test_an_account_without_websites_closes_at_once(self):
		row = self.row()
		row.db_set({"status": "Deleted"})
		lapse.delete_account_now(self.account.name)
		self.assertEqual(frappe.db.get_value(accounts.ACCOUNT, self.account.name, "status"), "Closed")

	def test_the_customers_screen_shows_the_buttons_data(self):
		with patch.object(accounts, "enabled", return_value=True), patch("abenext_studio.engine.customers._found", return_value={"sites": {self.site: {"report": None, "error": "x"}}, "at": None}):
			out = customers_api.delete_website(self.row().name)
		entry = next(w for w in out["websites"] if w["site"] == self.site)
		self.assertTrue(entry["deletion"]["removed"])
		self.assertEqual(entry["deletion"]["account"], self.account.name)
