"""The Enquiries inbox. Destructive like the other Studio suites: run on a test site."""

import csv
import io

import frappe

from abenext_studio.api import enquiries as api
from abenext_studio.api import shell
from abenext_studio.api import website as website_api
from abenext_studio.tests.test_data_model import StudioTestCase, _user, reset_website

ADMIN, EDITOR, DESIGNER = "dm-admin@example.com", "dm-content@example.com", "dm-designer@example.com"
VIEWER = "dm-viewer@example.com"


class TestEnquiries(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reset_website()
		_user(VIEWER, ["Analytics Viewer"])
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		frappe.db.delete("Studio Enquiry")
		frappe.set_user(EDITOR)

	def add(self, name="Sara Khan", status="New", **kw):
		return frappe.get_doc(
			{"doctype": "Studio Enquiry", "full_name": name, "email": "sara@example.com", "message": "Hello", "page_route": "/contact", **kw, "status": status}
		).insert(ignore_permissions=True).name

	def names(self, **kw):
		return [r["full_name"] for r in api.list_enquiries(**kw)["rows"]]

	def test_only_the_right_people_read_messages(self):
		name = self.add()
		for user in (DESIGNER, VIEWER, "dm-publisher@example.com", "Guest"):
			frappe.set_user(user)
			for call in (api.list_enquiries, lambda: api.get_enquiry(name), lambda: api.set_status(name, "Closed"), api.export_enquiries):
				with self.subTest(user), self.assertRaises(frappe.PermissionError):
					call()
			self.assertFalse(frappe.has_permission("Studio Enquiry", "read"), user)

	def test_viewers_see_numbers_without_details(self):
		self.add()
		self.add(status="Spam")
		frappe.set_user(VIEWER)
		self.assertEqual(website_api.get_overview()["enquiries"], {"new": 1, "recent": 1})
		self.assertEqual(shell.get_boot()["enquiries_new"], 0)
		frappe.set_user(DESIGNER)
		self.assertIsNone(website_api.get_overview()["enquiries"])
		frappe.set_user(EDITOR)
		self.assertEqual(shell.get_boot()["enquiries_new"], 1)

	def test_statuses_counts_and_spam(self):
		first, second = self.add("First"), self.add("Second")
		self.add("Junk", "Spam")
		self.assertEqual(set(self.names()), {"First", "Second"})
		out = api.set_status(first, "Contacted")
		self.assertEqual(out["counts"], {"New": 1, "Contacted": 1, "Closed": 0, "Spam": 1})
		self.assertEqual(self.names(status="Contacted"), ["First"])
		api.set_status(second, "Spam")
		self.assertEqual(self.names(), ["First"])
		for call in (lambda: api.set_status(first, "Deleted"), lambda: api.list_enquiries(status="x")):
			with self.assertRaises(frappe.ValidationError):
				call()

	def test_search_takes_signs_literally(self):
		self.add("Sara", company="Khan & Sons", message="50% off?")
		self.add("Ali", message="Opening hours")
		self.assertEqual(self.names(search="khan"), ["Sara"])
		self.assertEqual(self.names(search="50%"), ["Sara"])
		self.assertEqual(self.names(search="%"), ["Sara"])
		self.assertEqual(self.names(search="_"), [])
		self.assertEqual(self.names(search="hours", status="Closed"), [])

	def test_pages_of_results(self):
		for n in range(api.PAGE + 2):
			self.add(f"Person {n}")
		first = api.list_enquiries()
		rest = api.list_enquiries(start=api.PAGE)
		self.assertEqual((len(first["rows"]), first["more"], len(rest["rows"]), rest["more"]), (api.PAGE, True, 2, False))
		self.assertFalse({r["name"] for r in first["rows"]} & {r["name"] for r in rest["rows"]})

	def test_notes_arent_overwritten(self):
		name = self.add()
		api.save_notes(name, "Called, wants a quote", "")
		with self.assertRaises(frappe.ValidationError):
			api.save_notes(name, "Something else", "")
		self.assertEqual(api.save_notes(name, "Quote sent", "Called, wants a quote")["enquiry"]["notes"], "Quote sent")
		with self.assertRaises(frappe.ValidationError):
			api.save_notes(name, "x" * 2001, "Quote sent")

	def test_text_is_shown_as_it_was_typed(self):
		name = self.add(message="Sizes <10 & >20?")
		self.assertEqual(api.get_enquiry(name)["message"], "Sizes <10 & >20?")
		api.save_notes(name, "<b>call</b> <x>", "")
		api.save_notes(name, "Called", api.get_enquiry(name)["notes"])

	def test_what_the_visitor_wrote_cant_be_changed(self):
		name = self.add()
		doc = frappe.get_doc("Studio Enquiry", name)
		doc.message = "Something they never said"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_delete_is_for_administrators_and_leaves_no_copy(self):
		name = self.add()
		with self.assertRaises(frappe.PermissionError):
			api.delete_enquiry(name)
		frappe.set_user(ADMIN)
		self.assertEqual(api.delete_enquiry(name)["counts"]["New"], 0)
		self.assertFalse(frappe.db.exists("Studio Enquiry", name))
		self.assertFalse(frappe.db.exists("Deleted Document", {"deleted_name": name}))
		self.assertFalse(frappe.db.exists("Version", {"ref_doctype": "Studio Enquiry", "docname": name}))

	def test_export_is_safe_in_a_spreadsheet(self):
		self.add('=HYPERLINK("https://bad.example","x")', phone="+92 300 0000000", message="Line one\nLine two")
		self.add("Junk", "Spam")
		with self.assertRaises(frappe.PermissionError):
			api.export_enquiries()
		frappe.set_user(ADMIN)
		api.export_enquiries()
		rows = list(csv.reader(io.StringIO(frappe.response["filecontent"].lstrip("\ufeff"))))
		self.assertEqual(len(rows), 2)
		self.assertTrue(rows[1][1].startswith("'="))
		self.assertEqual((rows[1][4], rows[1][6]), ("+92 300 0000000", "Line one\nLine two"))
