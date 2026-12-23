"""3.1: products from ERPNext (R94). The first class runs everywhere with ERPNext's answers simulated; the second
uses real items, price lists, variants and stock, and needs ERPNext on the test site.

Destructive like the other Studio suites: run on a test site.
"""

import gzip
import inspect
import os
import re
import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate
from werkzeug.test import EnvironBuilder

from abenext_studio.api import content as content_api
from abenext_studio.api import erp_products as api
from abenext_studio.api import forms, pages
from abenext_studio.api import publish as publish_api
from abenext_studio.engine import content, enquiries
from abenext_studio.engine import erp_products as erp
from abenext_studio.engine import publish as engine
from abenext_studio.engine.language import ENGLISH, LANGUAGES
from abenext_studio.engine.render import render_page
from abenext_studio.tests.test_content_media import image_bytes
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase, html_of, serve

MUG = "<div><p>A mug from clay. It holds 300 ml and is made by hand, one by one, in our workshop near the river, so every mug is a little different.</p><ul><li>Dishwasher safe</li></ul></div>"
EDITOR = "dm-content@example.com"
HAS_ERPNEXT = "erpnext" in frappe.get_installed_apps() if getattr(frappe.local, "site", None) else False


def price(rate, **kw):
	return {"rate": rate, "currency": "USD", "uom": "Nos", "other_uom": False, "from": False, **kw}


class ProductsCase(PublishingCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		content.install_standard()
		cls.detail = content_api.create_detail_page("studio.product", "/shop/{slug}")
		home = pages.get_page(frappe.db.get_value("Studio Website", cls.website, "home_page"))
		listing = {"component": "collection.products", "props": {"heading": "Shop", "collection": "studio.product"}}
		pages.save_page(home["name"], home["draft_rev"], {"sections": [*home["sections"], listing]})
		name = frappe.db.get_value("Studio Page", {"route": "/shop/{slug}"}, "name")
		page = pages.get_page(name)
		pages.save_page(name, page["draft_rev"], {"status": "Included"})
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.cache.delete_keys("studio:erp-live")
		frappe.db.delete(content.get(erp.KEY)["doctype"])  # publishing commits, so earlier tests leave theirs
		erp.forget()

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def product(self, title, **values):
		return content_api.save_record("studio.product", {"title": title, "studio_status": "Approved", **values})

	def go_live(self):
		report = engine.validate_snapshot(engine.capture(self.website))
		self.assertEqual(report["errors"], [])
		name = self.publish()
		frappe.cache.delete_keys("studio:erp-live")
		return name


class TestFilledIn(ProductsCase):
	def simulate(self, products, now, **settings):
		"""ERPNext as if it were here: which items, and what they cost today."""
		s = {"enabled": True, "company": "Oasis", "price_list": "Retail", "warehouse": "", "show_price": True, "show_unit": False, "show_stock": True, **settings}
		for target, value in (("available", lambda: True), ("settings", lambda: dict(s)), ("links", lambda: dict(products)), ("current", lambda d: now() if d else {})):
			p = patch.object(erp, target, value)
			p.start()
			self.addCleanup(p.stop)

	def test_visitors_see_todays_price_and_stock(self):
		mug = self.product("Mug")
		today = {"value": {mug["name"]: {"price": price(5), "stock": "in"}}}
		self.simulate({mug["name"]: "ITEM-1"}, lambda: today["value"])
		publication = self.go_live()
		for route in ("/", "/shop/mug"):
			res = serve(route)
			html = html_of(res).decode()
			self.assertIn('<bdi class="stu-price">$ 5.00</bdi>', html, route)
			self.assertIn('<span class="stu-stock is-in">In stock</span>', html, route)
			for hidden in ("<!--stu:", "ITEM-1", "Retail", mug["name"]):
				self.assertNotIn(hidden, html, route)
		tag = res.headers["ETag"]
		today["value"] = {mug["name"]: {"price": price(7.5), "stock": "out"}}
		d = engine.read_manifest(frappe.get_doc("Studio Publication", publication))["erp"]
		first = erp.fresh(publication, d)
		today["value"] = {}
		self.assertEqual(erp.fresh(publication, d), first, "asked at most once a minute")
		today["value"] = {mug["name"]: {"price": price(7.5), "stock": "out"}}
		frappe.cache.delete_keys("studio:erp-live")
		res = serve("/shop/mug")
		self.assertIn("$ 7.50", html_of(res).decode())
		self.assertIn("Out of stock", html_of(res).decode())
		self.assertNotEqual(res.headers["ETag"], tag)
		self.assertEqual(self.live(), publication, "without publishing again")
		self.assertEqual(engine.verify_integrity(frappe.get_doc("Studio Publication", publication)), [])

	def test_when_erpnext_cant_answer_the_published_values_stay(self):
		mug = self.product("Mug")
		state = {"broken": False}

		def now():
			if state["broken"]:
				raise frappe.ValidationError("ERPNext is being updated")
			return {mug["name"]: {"price": price(5), "stock": "in"}}

		self.simulate({mug["name"]: "ITEM-1"}, now)
		self.go_live()
		state["broken"] = True
		html = html_of(serve("/shop/mug")).decode()
		self.assertIn("$ 5.00", html)
		self.assertNotIn("<!--stu:", html)

	def test_an_item_without_a_price_leaves_nothing_behind(self):
		mug = self.product("Mug")
		self.simulate({mug["name"]: "ITEM-1"}, lambda: {mug["name"]: {"price": None, "stock": None}})
		self.go_live()
		html = html_of(serve("/shop/mug")).decode()
		self.assertNotIn("stu-price", html)
		self.assertNotIn("stu-stock", html)
		self.assertIn("<bdi></bdi>", html, "hidden by the section's style")

	def test_a_written_price_wins(self):
		mug = self.product("Mug", price_text="Ask us")
		self.simulate({mug["name"]: "ITEM-1"}, lambda: {mug["name"]: {"price": price(5), "stock": "in"}})
		self.go_live()
		html = html_of(serve("/shop/mug")).decode()
		self.assertIn("Ask us", html)
		self.assertNotIn("$ 5.00", html)
		self.assertIn("In stock", html)

	def test_switched_off_parts_arent_in_the_page_at_all(self):
		mug = self.product("Mug")
		self.simulate({mug["name"]: "ITEM-1"}, lambda: {mug["name"]: {"price": price(5), "stock": "in"}}, show_price=False)
		publication = self.go_live()
		self.assertNotIn("stu-price", html_of(serve("/shop/mug")).decode())
		pub = frappe.get_doc("Studio Publication", publication)
		entry = engine.read_manifest(pub)["routes"]["/shop/mug"]
		with gzip.open(os.path.join(engine.publication_dir(self.website, pub.seq), entry["file"]), "rt", encoding="utf-8") as f:
			self.assertNotIn("stu:price", f.read())

	def test_products_of_the_website_only_and_drafts_show_them_too(self):
		mug, cap = self.product("Mug"), self.product("Cap")
		draft = self.product("Secret", studio_status="Draft")
		now = {p["name"]: {"price": price(5), "stock": "in"} for p in (mug, draft)}
		self.simulate({mug["name"]: "ITEM-1", draft["name"]: "ITEM-2"}, lambda: now)
		pub = frappe.get_doc("Studio Publication", self.go_live())
		self.assertEqual(engine.read_manifest(pub)["erp"]["items"], {mug["name"]: "ITEM-1"})
		self.assertNotIn("$ 5.00", re.search(r"<h1.*?</article>", html_of(serve("/shop/cap")).decode(), re.S)[0].split("others")[0])
		html = render_page(frappe.get_doc("Studio Page", frappe.db.get_value("Studio Website", self.website, "home_page"))).html
		self.assertIn("$ 5.00", html)
		self.assertNotIn("<!--stu:", html)
		self.assertTrue(cap)

	def test_websites_without_erpnext_are_as_before(self):
		self.product("Mug", price_text="From 5")
		pub = frappe.get_doc("Studio Publication", self.go_live())
		manifest = engine.read_manifest(pub)
		self.assertIsNone(manifest["erp"])
		self.assertFalse(any(r.get("live") for r in manifest["routes"].values()))
		self.assertIn("<bdi>From 5</bdi>", html_of(serve("/shop/mug")).decode())

	def test_changed_settings_wait_for_publishing(self):
		mug = self.product("Mug")
		self.simulate({mug["name"]: "ITEM-1"}, lambda: {})
		self.go_live()
		labels = lambda: [c["label"] for c in publish_api.get_status()["pending"]]
		self.assertNotIn("Prices and stock from ERPNext", labels())
		with patch.object(erp, "links", lambda: {}):
			self.assertIn("Prices and stock from ERPNext", labels())

	def test_words_follow_the_website(self):
		d = {"show_price": True, "show_stock": True, "show_unit": True}
		values = {"p1": {"price": price(5, **{"from": True}), "stock": "in"}}
		arabic = LANGUAGES["Arabic"]
		self.assertIn("ابتداءً من", erp.spot("price", "p1", d, values, arabic, False))
		self.assertIn("متوفر", erp.spot("stock", "p1", d, values, arabic, False))
		self.assertEqual(erp.price_text(values["p1"]["price"], True, ENGLISH), "From $ 5.00 / Nos")

	def test_currency_signs_fit_the_language(self):
		if not frappe.db.exists("Currency", "AED"):
			frappe.get_doc({"doctype": "Currency", "currency_name": "AED"}).insert()
		frappe.db.set_value("Currency", "AED", "symbol", "د.إ")
		frappe.clear_document_cache("Currency", "AED")
		aed = price(45, currency="AED")
		self.assertEqual(erp.price_text(aed, False, ENGLISH), "AED 45.00")
		self.assertIn("د.إ", erp.price_text(aed, False, LANGUAGES["Arabic"]))

	def test_nobody_can_smuggle_a_spot_in(self):
		page = "<p>&lt;!--stu:price:p1--&gt;</p><!--stu:price:p1-->old<!--/stu-->"
		out = erp.fill(page, {"items": {}}, {"p1": {"price": price(5, uom="<b>"), "stock": None}}, ENGLISH)
		self.assertIn("&lt;!--stu:price:p1--&gt;", out)
		self.assertIn("$ 5.00", out)
		self.assertEqual(erp.fill(page, {"items": {}}, {}, ENGLISH).count("old"), 1, "an unknown product keeps what was published")

	def test_an_enquiry_names_the_product(self):
		mug = self.product("Mug")
		self.product("Hidden", studio_status="Draft")
		self.simulate({mug["name"]: "ITEM-1"}, lambda: {})
		seen = {}
		request = EnvironBuilder(path="/contact", method="POST", headers={"Accept": "application/json"}).get_request()
		with patch.object(frappe.local, "request", request, create=True), patch.object(enquiries, "crm_enabled", lambda: True), patch.object(enquiries, "to_lead", lambda values, page: seen.update(values)):
			for about, expected in (("Mug", ("Mug", "ITEM-1")), ("Hidden", ("", "")), ("<script>", ("", "")), (None, ("", ""))):
				inspect.unwrap(forms.submit_enquiry)("Ali", "ali@example.com", "Hello", page="/contact", about=about)
				self.assertEqual((seen["product"], seen["item_code"]), expected, about)
		frappe.db.delete("Studio Enquiry", {"email": "ali@example.com"})
		frappe.db.commit()

	def test_only_the_right_people(self):
		if erp.available():
			self.skipTest("only without ERPNext")
		frappe.set_user(EDITOR)
		self.assertFalse(api.get_state()["can_choose"])
		with attempt(self, erp.ErpError):
			api.search_items()
		for call in (api.get_choices, lambda: api.save_settings({"enabled": 1})):
			with attempt(self, frappe.PermissionError):
				call()


@unittest.skipUnless(HAS_ERPNEXT, "ERPNext isn't on this site")
class TestWithErpnext(ProductsCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company = frappe.get_all("Company", pluck="name")[0]
		abbr = frappe.db.get_value("Company", cls.company, "abbr")
		cls.store, cls.all_stores = f"Stores - {abbr}", f"All Warehouses - {abbr}"
		for code, group, extra in (
			("STU-MUG", "Products", {"item_name": "Clay mug", "description": MUG}),
			("STU-WORK", "Services", {"item_name": "Printing", "is_stock_item": 0}),
			("STU-OLD", "Products", {"item_name": "Old mug", "disabled": 1}),
			("STU-RAW", "Raw Material", {"item_name": "Clay", "is_sales_item": 0}),
		):
			cls.item(code, group, **extra)
		if not frappe.db.exists("Item", "STU-SHIRT"):
			for attribute, values in (("Colour", ("White", "Black")), ("Size", ())):
				if values and not frappe.db.exists("Item Attribute", attribute):
					frappe.get_doc({"doctype": "Item Attribute", "attribute_name": attribute, "item_attribute_values": [{"attribute_value": v, "abbr": v[:3].upper()} for v in values]}).insert()
			cls.item("STU-SHIRT", "Products", item_name="T-shirt", has_variants=1, attributes=[{"attribute": "Colour"}])
			from erpnext.controllers.item_variant import create_variant

			for colour in ("White", "Black"):
				v = create_variant("STU-SHIRT", {"Colour": colour})
				v.item_code = v.item_name = f"STU-SHIRT-{colour}"
				v.insert()
		for name, currency in (("Studio Retail", "USD"), ("Studio Secret", "USD")):
			if not frappe.db.exists("Price List", name):
				frappe.get_doc({"doctype": "Price List", "price_list_name": name, "currency": currency, "selling": 1, "enabled": 1}).insert()
		if not frappe.db.exists("Customer", "Studio Customer"):
			frappe.get_doc({"doctype": "Customer", "customer_name": "Studio Customer", "customer_group": "Individual"}).insert()
		frappe.db.commit()

	@classmethod
	def item(cls, code, group, **extra):
		if not frappe.db.exists("Item", code):
			frappe.get_doc({"doctype": "Item", "item_code": code, "item_group": group, "stock_uom": "Nos", "is_stock_item": 1, **extra}).insert()

	def setUp(self):
		super().setUp()
		frappe.db.delete("Item Price", {"price_list": ["like", "Studio %"]})
		frappe.db.delete("Bin", {"item_code": ["like", "STU-%"]})
		frappe.db.set_value("Price List", "Studio Retail", "enabled", 1)
		frappe.db.set_value("Item", "STU-MUG", {"item_name": "Clay mug", "description": MUG})
		frappe.db.set_value("Item", "STU-WORK", "image", None)
		api.save_settings({"enabled": 1, "company": self.company, "price_list": "Studio Retail", "warehouse": "", "show_price": 1, "show_stock": 1, "show_unit": 0})

	def price(self, code, rate, price_list="Studio Retail", **kw):
		frappe.get_doc({"doctype": "Item Price", "item_code": code, "price_list": price_list, "price_list_rate": rate, "uom": "Nos", **kw}).insert()

	def stock(self, code, qty, warehouse=None, reserved=0):
		b = frappe.get_doc({"doctype": "Bin", "item_code": code, "warehouse": warehouse or self.store})
		b.insert(ignore_permissions=True)
		frappe.db.set_value("Bin", b.name, {"actual_qty": qty, "reserved_qty": reserved})

	def now(self, code):
		return erp._lookup(erp.settings(), {"p": code})["p"]

	def text(self, code):
		return erp.price_text(self.now(code)["price"], False, ENGLISH)

	def test_the_right_price(self):
		self.assertIsNone(self.now("STU-MUG")["price"])
		self.price("STU-MUG", 5, valid_from=add_days(nowdate(), -3))
		self.price("STU-MUG", 1, price_list="Studio Secret")
		self.price("STU-MUG", 2, customer="Studio Customer")
		self.price("STU-MUG", 9, valid_from=add_days(nowdate(), 5))
		self.price("STU-MUG", 3, valid_from=add_days(nowdate(), -20), valid_upto=add_days(nowdate(), -10))
		self.assertEqual(self.text("STU-MUG"), "$ 5.00")
		self.price("STU-MUG", 6, valid_from=add_days(nowdate(), -1))
		self.assertEqual(self.text("STU-MUG"), "$ 6.00", "the newest one that's valid")
		frappe.db.set_value("Price List", "Studio Retail", "enabled", 0)
		self.assertEqual(self.text("STU-MUG"), "")

	def test_stock_is_only_in_or_out(self):
		self.assertEqual(self.now("STU-MUG")["stock"], "out")
		self.stock("STU-MUG", 3, reserved=3)
		self.assertEqual(self.now("STU-MUG")["stock"], "out", "all reserved")
		frappe.db.set_value("Bin", {"item_code": "STU-MUG"}, "reserved_qty", 1)
		self.assertEqual(self.now("STU-MUG")["stock"], "in")
		self.assertIsNone(self.now("STU-WORK")["stock"], "services have no stock")
		abbr = self.store.rsplit(" - ", 1)[1]
		api.save_settings({"warehouse": f"Finished Goods - {abbr}"})
		self.assertEqual(self.now("STU-MUG")["stock"], "out", "another warehouse")
		api.save_settings({"warehouse": self.all_stores})
		self.assertEqual(self.now("STU-MUG")["stock"], "in", "a group counts everything inside")

	def test_variants(self):
		self.price("STU-SHIRT-White", 12)
		self.assertEqual(self.text("STU-SHIRT"), "$ 12.00")
		self.price("STU-SHIRT-Black", 15)
		self.assertEqual(self.text("STU-SHIRT"), "From $ 12.00")
		self.assertEqual(self.now("STU-SHIRT")["stock"], "out")
		self.stock("STU-SHIRT-Black", 1)
		self.assertEqual(self.now("STU-SHIRT")["stock"], "in")
		self.assertEqual(erp.texts(frappe.get_doc("Item", "STU-SHIRT"))["options"], [{"label": "Colour", "value": "Black, White"}], "in ERPNext's order")

	def test_disabled_and_deleted_items(self):
		self.price("STU-OLD", 4)
		self.stock("STU-OLD", 4)
		self.assertEqual(self.now("STU-OLD"), {"price": None, "stock": "out"})
		self.assertEqual(self.now("no such item"), {"price": None, "stock": "out"})

	def test_choosing_items(self):
		self.price("STU-MUG", 5)
		codes = {i["code"]: i for i in api.search_items("stu-")["items"]}
		self.assertEqual(set(codes), {"STU-MUG", "STU-SHIRT", "STU-WORK"}, "no variants, disabled items or materials")
		self.assertEqual((codes["STU-MUG"]["price"], codes["STU-MUG"]["stock"], codes["STU-MUG"]["added"]), ("$ 5.00", "out", False))
		self.assertEqual([i["code"] for i in api.search_items("stu-", group="Services")["items"]], ["STU-WORK"])
		self.assertEqual(api.search_items("Clay mug")["items"][0]["code"], "STU-MUG")

	def test_adding_and_publishing(self):
		self.price("STU-MUG", 5)
		self.stock("STU-MUG", 2)
		out = api.add_items(["STU-MUG", "STU-OLD", "STU-NONE"], approve=1)
		self.assertEqual((out["added"], len(out["failed"])), (1, 2))
		self.assertEqual(api.add_items(["STU-MUG"])["added"], 0, "never twice")
		ct = content.get(erp.KEY)
		doc = frappe.get_doc(ct["doctype"], {"title": "Clay mug"})
		self.assertEqual((doc.category, doc.studio_status, doc.price_text), ("Products", "Approved", None))
		self.assertTrue(doc.summary.startswith("A mug from clay."))
		self.assertIn("<li>Dishwasher safe</li>", doc.body)
		self.go_live()
		html = html_of(serve("/shop/clay-mug")).decode()
		self.assertIn("$ 5.00", html)
		self.assertIn("In stock", html)
		self.assertNotIn("STU-MUG", html)
		frappe.db.set_value("Item Price", {"item_code": "STU-MUG"}, "price_list_rate", 8)
		frappe.cache.delete_keys("studio:erp-live")
		self.assertIn("$ 8.00", html_of(serve("/shop/clay-mug")).decode())

	def test_pictures(self):
		file = frappe.get_doc({"doctype": "File", "file_name": "mug.png", "content": image_bytes(400, 300), "is_private": 1}).insert()
		item = frappe.get_doc("Item", "STU-WORK")
		item.db_set("image", file.file_url)
		product = erp.add("STU-WORK")["product"]
		ct = content.get(erp.KEY)
		asset = frappe.db.get_value(ct["doctype"], product, "image")
		self.assertEqual(frappe.db.get_value("Studio Asset", asset, "alt"), "Printing")
		frappe.db.delete(erp.LINK)
		self.assertEqual(frappe.db.get_value(ct["doctype"], erp.add("STU-WORK")["product"], "image"), asset, "the same file is added once")
		frappe.db.delete(erp.LINK)
		item.db_set("image", "https://example.com/mug.png")
		self.assertIn("another website", erp.add("STU-WORK")["note"])

	def test_updating_keeps_what_people_wrote(self):
		product = erp.add("STU-MUG")["product"]
		ct = content.get(erp.KEY)
		self.assertEqual(erp.refresh(product), [])
		doc = frappe.get_doc(ct["doctype"], product)
		doc.summary = "Our own words."
		doc.save()
		item = frappe.get_doc("Item", "STU-MUG")
		item.update({"item_name": "Clay mug, large", "description": "Now it holds half a litre."})
		item.save()
		self.assertEqual(erp.refresh(product), ["Title", "Description"])
		doc.reload()
		self.assertEqual((doc.title, doc.summary, doc.body), ("Clay mug, large", "Our own words.", None))
		self.assertEqual(erp.refresh(product), [])

	def test_items_that_share_a_name(self):
		doctype = content.get(erp.KEY)["doctype"]
		self.product("Clay mug")
		self.assertEqual(frappe.db.get_value(doctype, erp.add("STU-MUG")["product"], "slug"), "clay-mug-2")

	def test_a_renamed_item_stays_connected(self):
		old, new = (f"{frappe.generate_hash(length=8)}-{n}" for n in "ab")
		self.item(old, "Services", is_stock_item=0)
		product = erp.add(old)["product"]
		d = erp.definition()
		frappe.rename_doc("Item", old, new, force=True)
		self.price(new, 30)
		self.assertEqual(erp.links()[product], new)
		self.assertEqual(erp.current(d)[product]["price"]["rate"], 30, "also for the publication that knew the old code")

	def test_deleting_and_disconnecting(self):
		one, two = erp.add("STU-MUG")["product"], erp.add("STU-WORK")["product"]
		content_api.delete_record("studio.product", one)
		self.assertEqual(set(erp.links()), {two})
		api.disconnect(two)
		self.assertEqual(erp.links(), {})
		self.assertTrue(frappe.db.exists(content.get(erp.KEY)["doctype"], two))

	def test_settings_are_checked(self):
		for bad in ({"price_list": "No such list"}, {"price_list": "Standard Buying"}, {"company": "Nobody"}, {"warehouse": "Nowhere"}, {"api_key": 1}):
			with attempt(self, frappe.ValidationError):
				api.save_settings(bad)

	def test_it_needs_erpnext_permissions_too(self):
		frappe.set_user(EDITOR)
		self.assertFalse(api.get_state()["can_choose"])
		for call in (lambda: api.search_items("stu"), lambda: api.add_items(["STU-MUG"])):
			with attempt(self, frappe.PermissionError):
				call()

	def test_the_lead_names_the_item(self):
		erp.add("STU-MUG", approve=True)
		values = {"full_name": "Sara Khan", "email": "sara.lead@example.com", "message": "How many can you make?", **erp.named_in("Clay mug")}
		lead = enquiries.to_lead(values, "/contact")
		note = frappe.get_all("Comment", filters={"reference_doctype": "Lead", "reference_name": lead}, pluck="content")[0]
		self.assertIn("Product: Clay mug (item STU-MUG)", note)
