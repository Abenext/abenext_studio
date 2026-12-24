"""People in Studio (R98): who may give what to whom, and that nobody gets more rights or another person's account."""

import json
import re
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime

from abenext_studio.api import people as api
from abenext_studio.engine import mail, people
from abenext_studio.permissions import STUDIO_ROLES, has_capability

BOSS, STAFF, NEW, MANAGER = "pp-boss@example.com", "pp-staff@example.com", "pp-new@example.com", "pp-manager@example.com"


class PeopleCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.clean()
		self.mails, self.can_mail, self.shared = [], True, False
		self.patches = [
			patch.object(mail, "can_send", lambda: self.can_mail),
			patch.object(frappe, "sendmail", lambda **kw: self.mails.append(kw)),
			patch.object(people, "has_other_apps", lambda: self.shared),
		]
		self.login(BOSS, "Studio Administrator")
		self.login(STAFF, "Newsletter Manager")
		self.login(MANAGER, "System Manager", "Content Editor")
		for p in self.patches:
			p.start()
		frappe.set_user(BOSS)

	def tearDown(self):
		for p in reversed(self.patches):
			p.stop()
		frappe.set_user("Administrator")
		self.clean()

	def clean(self):
		for user in (BOSS, STAFF, NEW, MANAGER):
			frappe.db.delete(people.PERSON, {"user": user})
			if frappe.db.exists("User", user):
				frappe.delete_doc("User", user, force=True)
		frappe.db.commit()

	def login(self, email, *roles, **kw):
		doc = frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0, "last_login": now_datetime(), **kw})
		for r in roles:
			doc.append("roles", {"role": r})
		return doc.insert(ignore_permissions=True)

	def roles(self, user):
		return {r.role for r in frappe.get_doc("User", user).roles}

	def token(self):
		return re.findall(r"/studio-invite/([\w-]+)", self.mails[-1]["message"])[0]

	def invite(self, email=NEW, name="Nadia", roles=("Content Editor",)):
		return api.invite(email, name, json.dumps(list(roles)))

	def refused(self, reason, fn, *args):
		self.assertRaisesRegex(people.PeopleError, reason, fn, *args)
		frappe.clear_messages()


class TestInvite(PeopleCase):
	def test_a_new_person(self):
		state = self.invite()
		self.assertEqual(state["result"], {"added": "Nadia", "told": True})
		self.assertEqual(self.roles(NEW), {"Content Editor"})
		me = next(p for p in state["people"] if p["user"] == NEW)
		self.assertTrue(me["waiting"])
		token = self.token()
		self.assertNotIn(token, json.dumps([state, frappe.get_doc(people.PERSON, {"user": NEW}).as_dict()], default=str))
		frappe.set_user("Guest")
		self.assertRegex(people.accept(token), r"^/update-password\?key=\w+$")
		frappe.db.set_value("User", NEW, "last_password_reset_date", frappe.utils.today())
		self.refused("already used", people.accept, token)

	def test_without_email_the_link_is_shown_for_a_new_login_only(self):
		self.can_mail = False
		self.assertIn("/studio-invite/", self.invite()["result"]["link"])
		self.assertIn("/studio-invite/", api.resend(NEW)["result"]["link"])
		with patch.object(frappe, "sendmail", side_effect=OSError):
			result = self.invite(STAFF, "")["result"]
		self.assertEqual(result, {"added": "pp-staff", "told": False})

	def test_someone_with_a_login_keeps_it(self):
		self.invite(STAFF, "")
		self.assertEqual(self.roles(STAFF), {"Newsletter Manager", "Content Editor"})
		self.assertNotIn("studio-invite", self.mails[-1]["message"])
		self.assertFalse(frappe.db.get_value("User", STAFF, "reset_password_key"))
		self.refused("already has a login", api.resend, STAFF)
		self.refused("already has access", self.invite, STAFF)
		api.remove(STAFF)
		self.assertEqual(self.roles(STAFF), {"Newsletter Manager"})
		self.assertTrue(frappe.db.get_value("User", STAFF, "enabled"))

	def test_links_end(self):
		self.invite()
		old = self.token()
		api.resend(NEW)
		self.refused("expired", people.by_token, old)
		new = self.token()
		frappe.db.set_value(people.PERSON, {"user": NEW}, "invited_on", add_days(now_datetime(), -8))
		self.refused("expired", people.by_token, new)
		api.resend(NEW)
		latest = self.token()
		frappe.set_user("Administrator")
		frappe.get_doc("User", NEW).add_roles("Newsletter Manager")  # the login became more than Studio's
		frappe.set_user(BOSS)
		self.refused("expired", people.by_token, latest)
		self.refused("doesn't need", api.resend, NEW)
		for wrong in (None, "", "x"):
			self.refused("expired", people.by_token, wrong)

	def test_names_are_text(self):
		self.invite(name="<img src=x>")
		self.assertNotIn("<img", self.mails[-1]["message"])

	def test_wrong_details(self):
		for email in ("", "x", "a@example.com,b@example.com"):
			self.refused("valid email", self.invite, email)
		self.refused("name", self.invite, NEW, " ")
		for roles in ([], ["System Manager"], ["Content Editor", "Accounts Manager"], "Content Editor"):
			self.refused("at least one role", people.invite, NEW, "N", roles)
		self.assertFalse(frappe.db.exists("User", NEW))


class TestRights(PeopleCase):
	def test_only_administrators(self):
		self.invite(STAFF, "", [r for r in STUDIO_ROLES if r != "Studio Administrator"])
		for user in (STAFF, "Guest"):
			frappe.set_user(user)
			for call in (api.get_people, lambda: api.set_roles(BOSS, "[]"), lambda: api.remove(BOSS), self.invite, lambda: api.resend(NEW)):
				self.assertRaises(frappe.PermissionError, call)

	def test_nobody_changes_themselves_or_a_system_manager(self):
		self.refused("your own access", api.set_roles, BOSS, '["Content Editor"]')
		self.refused("your own access", api.remove, BOSS)
		self.refused("System Manager", api.set_roles, MANAGER, '["Media Manager"]')
		self.refused("System Manager", api.remove, MANAGER)
		for user in ("Administrator", "Guest", "nobody@example.com", STAFF):
			self.refused("doesn't have access", api.remove, user)
		frappe.set_user(MANAGER)
		self.assertRaises(frappe.PermissionError, api.get_people)  # being System Manager alone isn't a Studio role

	def test_a_site_with_other_apps(self):
		self.patches[-1].stop()
		self.assertEqual(people.has_other_apps(), "erpnext" in frappe.get_installed_apps())
		self.patches[-1].start()
		self.shared = True
		self.assertFalse(api.get_people()["can_create"])
		self.refused("System Manager must create", self.invite)
		self.assertFalse(frappe.db.exists("User", NEW))
		frappe.set_user("Administrator")
		self.login(NEW)  # a customer's login, without Desk
		self.assertEqual(frappe.db.get_value("User", NEW, "user_type"), "Website User")
		frappe.set_user(BOSS)
		self.refused("customer's login", self.invite)
		self.invite(STAFF, "")  # staff may be added
		self.assertIn("Content Editor", self.roles(STAFF))

	def test_logins_made_elsewhere_are_never_switched_on_or_off(self):
		frappe.db.set_value("User", STAFF, "enabled", 0)
		self.refused("switched off", self.invite, STAFF)
		self.assertFalse(frappe.db.get_value("User", STAFF, "enabled"))

	def test_removing_and_coming_back(self):
		self.invite()
		token = self.token()
		api.remove(NEW)
		self.assertFalse(frappe.db.get_value("User", NEW, "enabled"))
		self.refused("expired", people.by_token, token)
		self.assertFalse([p for p in api.get_people()["people"] if p["user"] == NEW])
		self.invite(roles=["Media Manager"])
		self.assertTrue(frappe.db.get_value("User", NEW, "enabled"))
		self.assertEqual(self.roles(NEW), {"Media Manager"})
		people.by_token(self.token())
		frappe.db.set_value("User", NEW, "last_login", now_datetime())
		api.remove(NEW)
		self.assertEqual(self.invite()["result"], {"added": "Nadia", "told": True})
		self.assertNotIn("studio-invite", self.mails[-1]["message"])  # they know their password

	def test_new_roles_work_at_once(self):
		self.invite(STAFF, "")
		self.assertFalse(has_capability("design", STAFF))
		api.set_roles(STAFF, '["Website Designer"]')
		self.assertTrue(has_capability("design", STAFF))
		self.assertEqual(self.roles(STAFF), {"Newsletter Manager", "Website Designer"})

	def test_role_profiles_are_left_to_desk(self):
		frappe.set_user("Administrator")
		self.invite(STAFF, "")
		frappe.db.set_value("User", STAFF, "role_profile_name", "Sales")
		self.refused("role profile", api.remove, STAFF)
