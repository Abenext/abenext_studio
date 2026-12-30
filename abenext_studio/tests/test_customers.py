"""The list of all customer websites (R101): who sees it, what a site tells about itself, and what needs attention."""

import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import frappe
from frappe.utils import add_days, today

from abenext_studio import site_report
from abenext_studio.api import customers as api
from abenext_studio.api.shell import build_boot
from abenext_studio.engine import customers, signup
from abenext_studio.tests.test_signup import SignupCase


def ago(**kw):
	return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat(timespec="seconds")


def report(**kw):
	licence = {"state": "active", "activated": True, "message": None, "paid_through": add_days(today(), 200), "grace_until": add_days(today(), 214)}
	base = {"website": "Bloom", "address": "bloom.sites.example.com", "made": ago(days=100), "published": ago(days=5), "active": ago(days=1), "people": 1, "enquiries": 2, "domain": None, "needs_update": False, "bytes": 1000}
	return {**base, **kw, "licence": {**licence, **kw.get("licence", {})}}


def kinds(**kw):
	return [(n["kind"], n["tone"]) for n in customers.notes("bloom.sites.example.com", report(**kw))]


class TestCustomers(SignupCase):
	def setUp(self):
		super().setUp()
		self.path = os.path.join(self.sites, "found.json")
		more = [patch.object(customers, "_file", lambda: self.path), patch.object(customers, "is_job_enqueued", lambda job: False)]
		for p in more:
			p.start()
		self.patches += more

	def site(self, name):
		os.makedirs(f"{self.sites}/{name}")
		with open(f"{self.sites}/{name}/site_config.json", "w") as f:
			f.write("{}")
		return name

	def found(self, **sites):
		with open(self.path, "w") as f:
			json.dump({"at": ago(minutes=5), "sites": {k.replace("_", "."): {"site": k, **v} for k, v in sites.items()}}, f)

	def test_only_a_system_manager_on_the_desk_sees_it(self):
		self.assertTrue(build_boot()["customers"])
		calls = (api.get_customers, api.look_again, lambda: api.answer("x", True))
		editor = frappe.get_doc({"doctype": "User", "email": "customers-test@example.com", "first_name": "Ed", "send_welcome_email": 0, "roles": [{"role": "Studio Administrator"}]}).insert()
		try:
			frappe.set_user(editor.name)
			self.assertFalse(build_boot()["customers"])
			for call in calls:
				self.assertRaises(frappe.PermissionError, call)
		finally:
			frappe.set_user("Administrator")
			editor.delete()
		frappe.local.conf["studio_signup_desk"] = 0
		self.assertFalse(build_boot()["customers"])
		for call in calls:
			self.assertRaises(frappe.DoesNotExistError, call)

	def test_spares_and_the_desk_are_no_customers(self):
		self.spare()
		self.site("bloom.example.com")
		self.site(frappe.local.site)
		os.makedirs(f"{self.sites}/assets")
		self.assertEqual(customers.sites(), ["bloom.example.com"])

	def test_one_silent_or_slow_site_doesnt_hide_the_others(self):
		line = json.dumps({"site": "a", "report": None})
		done = subprocess.CompletedProcess([], 0, stdout=f"a warning\n[1]\n{line}\n{{broken", stderr="")
		with patch.object(customers.subprocess, "run", return_value=done):
			self.assertEqual(customers._look(["a", "b"]), {"a": {"site": "a", "report": None}, "b": {"site": "b", "error": "No answer"}})
		with patch.object(customers.subprocess, "run", side_effect=subprocess.TimeoutExpired("x", 1, output=line.encode())):
			self.assertIsNone(customers._look(["a", "b"])["a"]["report"])
			self.assertIn("error", customers._look(["a", "b"])["b"])

	def test_refresh_keeps_what_it_found_for_the_owner_only(self):
		self.site("bloom.example.com")
		self.spare()
		with patch.object(customers, "_look", lambda names: {n: {"site": n, "report": report()} for n in names}):
			customers.refresh()
		self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)
		self.assertEqual(list(customers._found()["sites"]), ["bloom.example.com", "spare-0a", frappe.local.site])
		self.assertEqual([w["site"] for w in customers.overview()["websites"]], ["bloom.example.com"])
		self.assertFalse(customers.overview()["stale"])

	def test_what_needs_attention(self):
		self.assertEqual(kinds(), [])
		self.assertEqual(kinds(licence={"paid_through": add_days(today(), 14)}), [("licence", "warning")])
		self.assertEqual(kinds(licence={"paid_through": add_days(today(), 15)}), [])
		with patch.object(customers, "getdate", wraps=customers.getdate) as day:
			kinds(licence={"paid_through": add_days(today(), 14)})
		self.assertIn((), [c.args for c in day.call_args_list], "today as the site counts it, not the server's clock")
		self.assertEqual(kinds(licence={"state": "grace"}), [("licence", "error")])
		self.assertEqual(kinds(licence={"state": "read_only", "message": "Paused."}), [("licence", "error")])
		self.assertEqual(kinds(licence={"state": "read_only", "activated": False}), [("licence", "warning")])
		self.assertEqual(kinds(active=ago(days=31)), [("idle", "warning")])
		self.assertEqual(kinds(active=None), [("idle", "warning")])
		self.assertEqual(kinds(active=None, made=ago(hours=2), published=None), [])
		self.assertEqual(kinds(published=None), [("unpublished", "info")])
		self.assertEqual(kinds(needs_update=True, licence={"state": "grace"}, domain={"domain": "bloom.com", "status": "Waiting for DNS"}), [("licence", "error"), ("domain", "info"), ("update", "info")])
		ready = customers.notes("bloom.x", report(domain={"domain": "bloom.com", "status": "Ready"}))[0]
		self.assertEqual(ready["command"], "bench --site bloom.x execute abenext_studio.domain.connect --kwargs \"{'domain': 'bloom.com'}\"")

	def test_overview_joins_sites_and_sign_ups(self):
		signup.create(self.approved_with_spare(), "ABX-STUD-1234-5678-9ABC")
		self.found(**{"bloom_sites_example_com": {"report": report()}, "erp_example_com": {"report": None}, "old_example_com": {"error": "No answer"}, "mine_example_com": {"report": report(website="Mine", active=ago(days=40))}})
		seen = api.get_customers()
		self.assertEqual([(w["site"], bool(w["customer"])) for w in seen["websites"]], [("mine.example.com", False), ("old.example.com", False), ("bloom.sites.example.com", True)])
		self.assertEqual(seen["websites"][2]["customer"]["email"], "amira@example.com")
		self.assertTrue(seen["few_spares"])
		self.found()
		self.assertEqual(api.get_customers()["websites"][0]["notes"][0]["kind"], "new")
		os.rename(f"{self.sites}/bloom.sites.example.com", f"{self.sites}/moved")
		self.assertEqual(api.get_customers()["websites"][0]["notes"][0]["kind"], "gone")

	def test_one_command_updates_every_site_that_is_behind(self):
		self.found()
		self.assertIsNone(api.get_customers()["update"])
		self.found(a_x={"report": report(needs_update=True)}, b_x={"report": report()}, c_x={"error": "No answer"})
		self.assertEqual(api.get_customers()["update"], {"count": 1, "command": "bench --site a.x execute abenext_studio.upgrade.run"})
		self.found(a_x={"report": report(needs_update=True)}, b_x={"report": report(needs_update=True)})
		self.assertEqual(api.get_customers()["update"], {"count": 2, "command": "for s in a.x b.x; do bench --site $s execute abenext_studio.upgrade.run; done"})

	def test_an_unfinished_website_stays_among_the_requests(self):
		self.answer = {"message": "Code used.", "expected": True}
		self.assertRaises(signup.SignupError, signup.create, self.approved_with_spare(), "ABX-STUD-1234-5678-9ABC")
		self.found(bloom_sites_example_com={"report": report()})
		seen = api.get_customers()
		self.assertEqual((len(seen["websites"]), seen["requests"][0]["last_error"]), (0, "Code used."))

	def approved_with_spare(self):
		self.spare()
		return self.approved()

	def test_requests_are_answered_here(self):
		signup.confirm(self.ask(), "bloom")
		request = api.get_customers()["requests"][0]
		self.assertEqual((request["status"], request["address"]), ("Waiting for approval", "bloom.sites.example.com"))
		self.assertNotIn("token", json.dumps(api.get_customers(), default=str))
		self.assertEqual(api.answer(request["name"], True)["requests"][0]["status"], "Approved")
		self.assertRaises(frappe.ValidationError, api.answer, request["name"], False)
		frappe.clear_messages()
		signup.confirm(self.ask(email="b@example.com", address="oak"), "oak")
		self.assertEqual(len(api.answer(self.one("b@example.com").name, False)["requests"]), 1)
		self.assertIn("create a website for you at the moment", self.mails[-1]["message"])

	def test_looking_again_is_a_background_job_once(self):
		with patch.object(frappe, "enqueue") as enqueue:
			api.look_again()
			customers.daily()
			frappe.local.conf["studio_signup_desk"] = 0
			customers.daily()
		self.assertEqual(enqueue.call_count, 2)
		self.assertTrue(enqueue.call_args.kwargs["deduplicate"])

	def test_a_site_tells_numbers_and_dates_only(self):
		r = site_report.report()
		self.assertEqual(set(r), {"website", "address", "made", "published", "active", "people", "enquiries", "licence", "domain", "needs_update", "bytes"})
		self.assertEqual(set(r["licence"]), {"state", "message", "activated", "paid_through", "grace_until", "plan", "licence_id"})
		self.assertGreater(r["bytes"], 0)
		self.assertIsInstance(r["people"], int)
		json.dumps(r)
		with patch.object(frappe, "get_installed_apps", return_value=["frappe"]):
			self.assertIsNone(site_report.report())

	def test_moments_are_utc(self):
		with patch.object(frappe.utils, "get_system_timezone", return_value="Asia/Karachi"):
			self.assertEqual(site_report._moment("2026-12-24 05:00:00"), "2026-12-24T00:00:00+00:00")
		self.assertIsNone(site_report._moment(None))
