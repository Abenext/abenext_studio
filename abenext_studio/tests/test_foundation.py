"""Milestone 1.1: installation, roles, capabilities, shell access and workspace."""

import frappe
from frappe.tests.utils import FrappeTestCase

from abenext_studio import permissions
from abenext_studio.api import shell
from abenext_studio.install import ensure_roles
from abenext_studio.www import studio as studio_page

TEST_USERS = {
	"stu-test-content@example.com": ["Content Editor"],
	"stu-test-designer@example.com": ["Website Designer"],
	"stu-test-publisher@example.com": ["Website Publisher"],
	"stu-test-media@example.com": ["Media Manager"],
	"stu-test-analytics@example.com": ["Analytics Viewer"],
	"stu-test-admin@example.com": ["Studio Administrator"],
	"stu-test-none@example.com": [],
	"stu-test-sysmgr@example.com": ["System Manager"],
}


def _make_user(email, roles):
	if frappe.db.exists("User", email):
		user = frappe.get_doc("User", email)
		user.set("roles", [])
	else:
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}
		)
	for r in roles:
		user.append("roles", {"role": r})
	user.flags.ignore_permissions = True
	user.save() if user.name and not user.is_new() else user.insert()
	return email


class TestStudioFoundation(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		for email, roles in TEST_USERS.items():
			_make_user(email, roles)

	def tearDown(self):
		frappe.set_user("Administrator")

	# Installation ---------------------------------------------------------------------------------

	def test_all_studio_roles_exist(self):
		for role in permissions.STUDIO_ROLES:
			self.assertTrue(frappe.db.exists("Role", role), role)
			self.assertEqual(frappe.db.get_value("Role", role, "desk_access"), 1)

	def test_ensure_roles_is_idempotent(self):
		self.assertEqual(ensure_roles(), [])
		self.assertEqual(ensure_roles(), [])

	def test_administrator_gets_studio_administrator(self):
		self.assertIn(permissions.STUDIO_ADMINISTRATOR, frappe.get_roles("Administrator"))

	def test_workspace_installed_and_restricted(self):
		self.assertTrue(frappe.db.exists("Workspace", "Abenext Studio"))
		ws = frappe.get_doc("Workspace", "Abenext Studio")
		self.assertEqual(ws.module, "Studio Core")
		roles = {r.role for r in ws.roles}
		self.assertTrue(set(permissions.STUDIO_ROLES).issubset(roles))
		self.assertIn("/studio", [s.url for s in ws.shortcuts if s.type == "URL"])

	def test_route_rule_covers_studio_subroutes(self):
		rules = frappe.get_hooks("website_route_rules", app_name="abenext_studio")
		self.assertIn({"from_route": "/studio/<path:app_path>", "to_route": "studio"}, rules)

	def test_app_does_not_require_erpnext(self):
		self.assertEqual(frappe.get_hooks("required_apps", app_name="abenext_studio"), ["frappe"])

	# Capabilities ---------------------------------------------------------------------------------

	def caps(self, email):
		return permissions.get_capabilities(email)

	def test_guest_has_no_capabilities(self):
		self.assertFalse(any(permissions.get_capabilities("Guest").values()))
		self.assertEqual(permissions.get_studio_roles("Guest"), [])

	def test_user_without_studio_role_has_no_capabilities(self):
		self.assertFalse(any(self.caps("stu-test-none@example.com").values()))

	def test_system_manager_alone_does_not_open_studio(self):
		# Decision R2 (docs/development/decisions.md): Studio access needs a Studio role, explicitly assigned.
		self.assertFalse(self.caps("stu-test-sysmgr@example.com")["open_studio"])

	def test_studio_administrator_has_everything(self):
		self.assertTrue(all(self.caps("stu-test-admin@example.com").values()))

	def test_content_editor_cannot_design_or_publish(self):
		c = self.caps("stu-test-content@example.com")
		self.assertTrue(c["open_studio"] and c["edit_content"] and c["manage_media"])
		self.assertFalse(
			c["design"]
			or c["publish"]
			or c["administer"]
			or c["manage_integrations"]
			or c["manage_templates"]
		)

	def test_designer_can_design_but_not_publish(self):
		c = self.caps("stu-test-designer@example.com")
		self.assertTrue(c["design"] and c["edit_content"] and c["manage_templates"])
		self.assertFalse(c["publish"] or c["administer"])

	def test_publisher_can_publish_but_not_edit(self):
		c = self.caps("stu-test-publisher@example.com")
		self.assertTrue(c["publish"] and c["view_analytics"])
		self.assertFalse(c["edit_content"] or c["design"])

	def test_media_manager_and_analytics_viewer(self):
		m = self.caps("stu-test-media@example.com")
		self.assertTrue(m["manage_media"])
		self.assertFalse(m["edit_content"] or m["design"] or m["publish"])
		a = self.caps("stu-test-analytics@example.com")
		self.assertTrue(a["open_studio"] and a["view_analytics"])
		self.assertEqual(sum(a.values()), 2)

	def test_unknown_capability_is_an_error(self):
		with self.assertRaises(ValueError):
			permissions.has_capability("make_coffee", "Administrator")

	# Shell API ------------------------------------------------------------------------------------

	def test_boot_refuses_guest(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			shell.get_boot()

	def test_boot_refuses_user_without_role(self):
		frappe.set_user("stu-test-none@example.com")
		with self.assertRaises(frappe.PermissionError):
			shell.get_boot()

	def test_boot_reports_real_state(self):
		frappe.set_user("stu-test-content@example.com")
		boot = shell.get_boot()
		self.assertEqual(boot["user"]["name"], "stu-test-content@example.com")
		self.assertEqual(boot["roles"], ["Content Editor"])
		self.assertTrue(boot["capabilities"]["edit_content"])
		self.assertFalse(boot["capabilities"]["design"])
		self.assertEqual(boot["environment"]["erpnext_installed"], "erpnext" in frappe.get_installed_apps())
		self.assertTrue(boot["website"]["data_model_available"])
		self.assertEqual(boot["website"]["exists"], bool(frappe.db.exists("Studio Website", {})))

	def test_boot_is_get_only(self):
		from frappe import allowed_http_methods_for_whitelisted_func

		self.assertEqual(allowed_http_methods_for_whitelisted_func[shell.get_boot], ["GET"])

	def test_initials(self):
		self.assertEqual(shell._initials("Ayesha Khan"), "AK")
		self.assertEqual(shell._initials("Administrator"), "AD")
		self.assertEqual(shell._initials(""), "?")

	def test_apps_screen_permission(self):
		frappe.set_user("Guest")
		self.assertFalse(shell.has_app_permission())
		frappe.set_user("stu-test-none@example.com")
		self.assertFalse(shell.has_app_permission())
		frappe.set_user("stu-test-designer@example.com")
		self.assertTrue(shell.has_app_permission())

	# /studio entry page ---------------------------------------------------------------------------

	def test_studio_page_redirects_guest_to_login(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.Redirect):
			studio_page.get_context(frappe._dict())
		self.assertTrue(frappe.local.flags.redirect_location.startswith("/login?redirect-to="))

	def test_studio_page_refuses_user_without_role(self):
		frappe.set_user("stu-test-none@example.com")
		with self.assertRaises(frappe.PermissionError):
			studio_page.get_context(frappe._dict())

	def test_studio_page_context_for_studio_user(self):
		frappe.set_user("stu-test-designer@example.com")
		ctx = studio_page.get_context(frappe._dict())
		self.assertEqual(ctx.boot["roles"], ["Website Designer"])
		self.assertTrue(ctx.csrf_token)
		self.assertEqual(ctx.no_cache, 1)
		self.assertIn("js", ctx.assets)

	def test_boot_html_embedding_is_escaped(self):
		# A display name containing a closing script tag must not break out of the inline <script>.
		from jinja2 import Environment

		env = Environment(autoescape=False)
		out = env.from_string("<script>window.b = {{ boot | tojson }};</script>").render(
			boot={"user": {"full_name": "</script><img src=x onerror=alert(1)>"}}
		)
		self.assertNotIn("</script><img", out)
