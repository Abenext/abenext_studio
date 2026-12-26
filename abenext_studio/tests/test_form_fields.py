"""A form's own questions and files (R102), and the Stitch template that uses them.

Destructive like the other Studio suites: run on a test site.
"""

import io
import json
import re
from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime
from werkzeug.datastructures import FileStorage, MultiDict

from abenext_studio.api import enquiries as inbox
from abenext_studio.api import forms
from abenext_studio.engine import enquiries, form_fields, packages, template_preview
from abenext_studio.engine import publish as engine
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website
from abenext_studio.tests.test_enquiry_form import request
from abenext_studio.tests.test_templates import drop_website

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200
PROPS = {
	"questions": [
		{"label": "Product", "kind": "choice", "choices": "Patches, Caps", "required": True},
		{"label": " ", "kind": "text"},
		{"label": "Quantity", "kind": "number"},
		{"label": "Needed by", "kind": "date"},
		{"label": "Empty choice", "kind": "choice", "choices": " , "},
	],
	"ask_files": True,
}


class TestFormFields(StudioTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		frappe.db.delete("Studio Enquiry")
		self.form = {"questions": form_fields.questions(PROPS), "files": True}
		p = patch.object(form_fields, "of", lambda section: self.form)
		p.start()
		self.addCleanup(p.stop)
		self.old = frappe.form_dict
		self.addCleanup(lambda: setattr(frappe.local, "form_dict", self.old))
		self.ip = 0

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.request = None
		for f in frappe.get_all("File", filters={"attached_to_doctype": "Studio Enquiry"}, pluck="name"):
			frappe.delete_doc("File", f, force=True)
		super().tearDown()

	def send(self, files=(), message="Please quote.", **answers):
		self.ip += 1
		request(ip=f"10.2.0.{self.ip}")
		frappe.local.request.files = MultiDict([("files", FileStorage(io.BytesIO(data), filename=name)) for name, data in files])
		frappe.set_user("Guest")  # empties the form
		frappe.local.form_dict = frappe._dict({"q1": "Patches", **answers})
		try:
			return forms.submit_enquiry(full_name="Ayesha Khan", email="ayesha@example.com", message=message, page="/quote", form="s_form")
		finally:
			frappe.set_user("Administrator")

	def one(self):
		return inbox.list_enquiries()["rows"][0]

	def test_questions_are_numbered_as_the_page_shows_them(self):
		self.assertEqual([(q["label"], q["kind"]) for q in self.form["questions"]], [("Product", "choice"), ("Quantity", "number"), ("Needed by", "date"), ("Empty choice", "text")])

	def test_answers_are_kept_with_the_message(self):
		self.assertTrue(self.send(q2="250", q3="2027-02-01", q9="never asked")["ok"])
		self.assertEqual([(a["label"], a["value"]) for a in self.one()["answers"]], [("Product", "Patches"), ("Quantity", "250"), ("Needed by", "2027-02-01")])
		self.assertEqual(len(inbox.list_enquiries(search="250")["rows"]), 1)
		inbox.export_enquiries()
		self.assertIn("Quantity: 250", frappe.response["filecontent"])

	def test_wrong_answers_are_refused(self):
		for bad in ({"q1": ""}, {"q1": "Something else"}, {"q2": "-4"}, {"q2": "many"}, {"q3": "soon"}, {"q4": "x" * 1001}):
			out = self.send(**bad)
			self.assertFalse(out["ok"], bad)
			self.assertRegex(out["message"], "Product|Quantity|Needed by|Empty choice")
		self.assertFalse(frappe.db.count("Studio Enquiry"))

	def test_files_are_private_and_only_for_the_inbox(self):
		self.assertTrue(self.send([("../my logo.png", PNG), ("cap.dst", b"LA:cap" + b" " * 600)])["ok"])
		row = self.one()
		self.assertEqual(sorted(f["name"] for f in row["files"])[0], "cap.dst")
		for f in row["files"]:
			doc = frappe.get_doc("File", f["id"])
			self.assertTrue(doc.is_private and doc.file_url.startswith("/private/files/"))
			frappe.set_user("Guest")
			self.assertFalse(doc.has_permission("read"))
			self.assertRaises(frappe.PermissionError, inbox.download_file, row["name"], f["id"])
			frappe.set_user("dm-designer@example.com")
			self.assertRaises(frappe.PermissionError, inbox.download_file, row["name"], f["id"])
			frappe.set_user("dm-content@example.com")
			inbox.download_file(row["name"], f["id"])
			self.assertEqual((frappe.response["type"], frappe.response["filename"]), ("download", f["name"]))
			frappe.set_user("Administrator")
		other = frappe.get_doc({"doctype": "File", "file_name": "secret.txt", "is_private": 1, "content": "secret"}).insert()
		self.assertRaises(frappe.DoesNotExistError, inbox.download_file, row["name"], other.name)
		other.delete()
		inbox.delete_enquiry(row["name"])
		self.assertFalse(frappe.get_all("File", filters={"attached_to_doctype": "Studio Enquiry"}))

	def test_only_listed_kinds_with_matching_content(self):
		for name, data in (("page.html", b"<html>"), ("run.exe", b"MZ" + b"0" * 9), ("logo.png", b"<html>"), ("logo.svg", b"hello"), ("empty.png", b""), ("noending", PNG), ("a.pdf.exe", b"%PDF-1.4"), ("damaged.pdf", b"%PDF-1.7")):
			out = self.send([(name, data)])
			self.assertFalse(out["ok"], name)
			self.assertIn(name, out["message"])
		for name, data in (("a.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>"), ("a.webp", b"RIFF0000WEBP"), ("a.ai", b"%!PS-Adobe"), ("a.pes", b"#PES0001"), ("a.psd", b"8BPS")):
			self.assertTrue(self.send([(name, data)])["ok"], name)
		from PIL import Image
		from pypdf import PdfWriter

		photo = io.BytesIO()
		Image.new("RGB", (20, 20)).save(photo, "JPEG")
		self.assertTrue(self.send([("a.jpeg", photo.getvalue())])["ok"])

		w, out = PdfWriter(), io.BytesIO()
		w.add_blank_page(100, 100)
		w.write(out)
		self.assertTrue(self.send([("A.PDF", out.getvalue())])["ok"])
		self.assertFalse(frappe.db.exists("Studio Enquiry", {"name": ["not in", frappe.get_all("File", filters={"attached_to_doctype": "Studio Enquiry"}, pluck="attached_to_name")]}), "a refused file leaves nothing behind")

	def test_required_questions_make_the_message_optional(self):
		self.assertTrue(self.send(message="")["ok"])
		self.form["questions"][0]["required"] = False
		self.assertFalse(self.send(message="")["ok"])

	def test_number_size_and_total_are_limited(self):
		self.assertIn("at most 3", self.send([("a.png", PNG)] * 4)["message"])
		with patch.object(form_fields, "MAX_FILE_MB", 0):
			self.assertIn("larger", self.send([("a.png", PNG)])["message"])
		with patch.dict(frappe.local.conf, {"studio_enquiry_files_mb": 1}), patch.object(form_fields, "_used", lambda: 1024 * 1024):
			self.assertIn("without them", self.send([("a.png", PNG)])["message"])
			self.assertTrue(self.send()["ok"], "the message itself always gets through")

	def test_a_form_that_isnt_published_takes_no_files_or_answers(self):
		self.form = {"questions": [], "files": False}
		self.assertTrue(self.send([("a.png", PNG)], q1="Patches")["ok"])
		self.assertEqual((self.one()["answers"], self.one()["files"]), ([], []))

	def test_the_email_and_lead_name_answers_and_files(self):
		values = {"answers": [{"label": "Size <b>", "value": "80 & 60"}], "files": ["logo.png"], "full_name": "A", "email": "a@example.com", "message": "Hi"}
		with patch.object(frappe, "sendmail") as mail, patch.object(enquiries, "recipients", lambda w: ["x@example.com"]):
			enquiries.notify("x", None, values, "/quote")
		html = mail.call_args.kwargs["message"]
		self.assertIn("Size &lt;b&gt;: 80 &amp; 60", html)
		self.assertIn("logo.png", html)

	def test_files_of_old_spam_are_removed(self):
		self.send([("a.png", PNG)])
		name = self.one()["name"]
		form_fields.purge()
		self.assertTrue(self.one()["files"])
		frappe.db.set_value("Studio Enquiry", name, {"status": "Spam", "modified": add_days(now_datetime(), -31)}, update_modified=False)
		form_fields.purge()
		self.assertEqual(inbox.get_enquiry(name)["files"], [])


class TestStitch(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._dev = frappe.conf.developer_mode
		frappe.conf.developer_mode = 1

	@classmethod
	def tearDownClass(cls):
		frappe.conf.developer_mode = cls._dev
		drop_website()
		reset_website()
		frappe.db.commit()
		super().tearDownClass()

	def test_every_page_draws_without_problems(self):
		pkg = packages.load("stitch")
		for key in pkg["pages"]:
			page = template_preview.render(pkg, key)
			self.assertEqual(page.problems, [], key)
			self.assertEqual(len(re.findall(r"<h1[ >]", page.html)), 1, key)
			self.assertNotRegex(page.html, r"<[^>]+\sstyle=", key)
			ids = re.findall(r'\sid="([^"]+)"', page.html)
			self.assertEqual(len(ids), len(set(ids)), key)

	def test_the_quote_form_asks_its_questions(self):
		html = template_preview.render(packages.load("stitch"), "quote").html
		form = html[html.index("<form") : html.index("</form>")]
		self.assertIn('enctype="multipart/form-data"', form)
		self.assertEqual(re.findall(r'name="(q\d)"', form), ["q1", "q2", "q3", "q4", "q5"])
		self.assertRegex(form, r'name="q1" required')
		self.assertIn("<option>Hook-and-loop</option>", form)
		self.assertIn('type="file" multiple accept=".png,', form)

	def test_the_live_form_is_the_one_that_counts(self):
		drop_website()
		website = packages.create_website("stitch")["website"]
		frappe.db.set_value("Studio Website", website, "robots_txt", "")
		page = frappe.get_doc("Studio Page", {"website": website, "route": "/quote"})
		section = next(s for s in page.sections if s.component == "form.enquiry").section_id
		self.assertEqual(form_fields.of(section), {"questions": [], "files": False}, "not published yet")
		snap = engine.capture(website)
		with patch.object(form_fields.gzip, "open", lambda *a, **k: io.StringIO(json.dumps(snap, default=str))), patch.object(form_fields.frappe.db, "get_value", side_effect=[frappe._dict(name=website, live_publication="pub-test"), 1]):
			frappe.cache.delete_value("studio_forms:pub-test")
			form = form_fields.of(section)
		frappe.cache.delete_value("studio_forms:pub-test")
		self.assertTrue(form["files"])
		self.assertEqual([q["label"] for q in form["questions"]][:2], ["Product", "Quantity"])
