"""Milestone 1.6c: the enquiry form (form.enquiry), the engine's form helper and the public endpoint.

Destructive like the other Studio suites: run on a test site.
"""

import re

import frappe
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from abenext_studio.api import forms
from abenext_studio.api import pages as pages_api
from abenext_studio.engine.registry import build, get_registry
from abenext_studio.engine.render import render_page
from abenext_studio.tests.test_data_model import StudioTestCase, reset_website


def request(accept="application/json", referer=None, ip="10.1.2.3"):
	headers = {"Accept": accept}
	if referer:
		headers["Referer"] = referer
	frappe.local.request = Request(EnvironBuilder(method="POST", headers=headers).get_environ())
	frappe.local.request_ip = ip
	frappe.local.response = frappe._dict()


def body(html):
	return html[html.index("<main") : html.index("</main>")]


class TestEnquiryComponent(StudioTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		reset_website()
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("dm-designer@example.com")
		self.page = pages_api.create_page("Contact " + frappe.generate_hash(length=6).lower())

	def render(self, sections):
		saved = pages_api.save_page(self.page["name"], self.page["draft_rev"], {"sections": sections})
		self.assertEqual(saved.get("errors") or [], [], saved.get("errors"))
		frappe.set_user("Administrator")
		return render_page(frappe.get_doc("Studio Page", self.page["name"]))

	def test_component_is_valid_and_its_script_makes_no_requests(self):
		reg = build()
		self.assertEqual(reg.problems, [])
		comp = get_registry().latest("form.enquiry")
		self.assertEqual(comp.capabilities, ("forms",))
		self.assertNotRegex(comp.js, r"fetch\s*\(|XMLHttpRequest|sendBeacon")

	def test_form_renders_safely_with_the_engine_helper(self):
		props = {"interests": [{"label": "ERPNext implementation"}, {"label": "Support"}]}
		page = self.render([{"component": "form.enquiry", "props": props}])
		self.assertEqual(page.problems, [])
		html = page.html
		main = body(html)
		self.assertIn('action="/api/method/abenext_studio.api.forms.submit_enquiry"', main)
		self.assertIn("data-stu-form", main)
		self.assertIn('name="url"', main, "honeypot field")
		self.assertIn("<option>Support</option>", main)
		self.assertRegex(main, r'id="[^"]+-sent"')
		self.assertNotRegex(html, r"\sstyle=\"", "no inline style attributes (CSP)")
		self.assertIn("stu:form-check", html, "engine form helper included")
		ids = re.findall(r'\sid="([^"]+)"', html)
		self.assertEqual(len(ids), len(set(ids)))

	def test_pages_without_a_form_get_no_form_helper(self):
		page = self.render([{"component": "cta.band"}])
		self.assertNotIn("stu:form-check", page.html)

	def test_unknown_capability_is_refused(self):
		from abenext_studio.engine import registry

		comp = get_registry().latest("form.enquiry")
		manifest = dict(comp.manifest, capabilities=["network"])
		import json
		import os
		import shutil
		import tempfile

		tmp = tempfile.mkdtemp()
		try:
			dest = os.path.join(tmp, "form.enquiry")
			shutil.copytree(comp.path, dest)
			with open(os.path.join(dest, "component.json"), "w") as f:
				json.dump(manifest, f)
			_c, errors = registry.load_component("test_pack", dest, get_registry().presets)
			self.assertTrue(any("capabilities" in e for e in errors), errors)
		finally:
			shutil.rmtree(tmp)


class TestEnquiryEndpoint(StudioTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Guest")
		self.email = f"visitor-{frappe.generate_hash(length=8)}@example.com"

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.request = None
		super().tearDown()

	def send(self, **kw):
		args = {"full_name": "Ayesha Khan", "email": self.email, "message": "We need ERPNext for 3 branches.", "page": "/contact-us", "form": "sec-abc123"}
		args.update(kw)
		return forms.submit_enquiry(**args)

	def test_enquiry_saved_and_lead_created_then_reused(self):
		if frappe.db.exists("DocType", "Lead Source") and not frappe.db.exists("Lead Source", "Website"):
			frappe.get_doc({"doctype": "Lead Source", "source_name": "Website"}).insert(ignore_permissions=True)
		request()
		out = self.send(company="Example Traders", interest="Support", phone="+92 300 0000000")
		self.assertEqual(out["ok"], True)
		enq = frappe.get_all("Studio Enquiry", filters={"email": self.email}, fields=["name", "lead", "page_route", "status", "interest"])
		self.assertEqual(len(enq), 1)
		self.assertEqual((enq[0].page_route, enq[0].status, enq[0].interest), ("/contact-us", "New", "Support"))
		if frappe.db.exists("DocType", "Lead"):
			self.assertTrue(enq[0].lead)
			lead = frappe.db.get_value("Lead", enq[0].lead, ["company_name", "mobile_no", "source"], as_dict=True)
			self.assertEqual((lead.company_name, lead.mobile_no), ("Example Traders", "+92 300 0000000"))
			self.assertEqual(lead.source, "Website", "as the abenext.com website records its enquiries")
			request(ip="10.1.2.4")
			self.send(message="A second question.")
			leads = frappe.get_all("Lead", filters={"email_id": self.email}, pluck="name")
			self.assertEqual(len(leads), 1, "same email, same Lead")
			comments = frappe.get_all("Comment", filters={"reference_doctype": "Lead", "reference_name": leads[0], "comment_type": "Comment"})
			self.assertEqual(len(comments), 2)
			first = frappe.db.get_value("Comment", comments[-1].name, "content")
			self.assertIn("Company: Example Traders", first)

	def test_honeypot_pretends_success_and_saves_nothing(self):
		request(ip="10.1.2.5")
		self.assertEqual(self.send(url="http://spam.example")["ok"], True)
		self.assertFalse(frappe.db.exists("Studio Enquiry", {"email": self.email}))

	def test_invalid_input_is_refused(self):
		request(ip="10.1.2.6")
		self.assertEqual(self.send(email="not-an-email")["ok"], False)
		self.assertEqual(frappe.local.response.http_status_code, 417)
		request(ip="10.1.2.6")
		self.assertEqual(self.send(message="  ")["ok"], False)
		self.assertFalse(frappe.db.exists("Studio Enquiry", {"email": self.email}))

	def test_without_javascript_the_visitor_is_sent_back_to_the_page(self):
		request(accept="text/html", ip="10.1.2.7")
		self.assertIsNone(self.send())
		self.assertEqual(frappe.local.response.type, "redirect")
		self.assertEqual(frappe.local.response.location, "/contact-us#sec-abc123-sent")
		request(accept="text/html", ip="10.1.2.7")
		self.send(email="bad")
		self.assertEqual(frappe.local.response.location, "/contact-us#sec-abc123-error")

	def test_redirect_never_leaves_the_site(self):
		for bad in ("https://evil.example/x", "//evil.example", "/\\evil"):
			request(accept="text/html", ip="10.1.2.8")
			self.send(page=bad, form="sec-x")
			self.assertEqual(frappe.local.response.location, "/#sec-x-sent", bad)
