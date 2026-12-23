"""Browser checks for products from ERPNext: settings, choosing items, publishing, a price change, an item that sells
out, and an enquiry that becomes a Lead.

Usage: python e2e/erp_products_check.py --base http://studio-erp.localhost:8000 --admin-password … [--out e2e/output]
Needs a test site with ERPNext, the users from e2e/seed_users.py (sana.admin with Sales User and Stock User), a website
from the Canvas template without products, and these items: OPH-MUG (stock, 25.00), OPH-BAG (no stock, 18.00),
OPH-DESIGN (service) and OPH-SHIRT (variants at 45.00 and 49.00) in the selling price list "Website Prices" (AED).
It changes the mug's price and stock, and publishes.
"""

import argparse
import asyncio
import json
import os
import re
import sys

from playwright.async_api import async_playwright
from settings_history_check import check, person, results

ADMIN = ("sana.admin@studio.test", "Studio#Dev2026")
AFTER = 62_000  # prices and stock are at most a minute old


async def main(base, password, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		_c, api, page, errors = await person(browser, base, ADMIN)
		office = await browser.new_context()  # someone working in ERPNext itself
		await office.request.post(f"{base}/api/method/login", form={"usr": "Administrator", "pwd": password})
		token = re.search(r'csrf_token\s*=\s*"([^"]+)"', await (await office.request.get(f"{base}/studio")).text())

		async def erp(method, path, **data):
			r = await office.request.fetch(f"{base}/api/resource/{path}", method=method, headers={"X-Frappe-CSRF-Token": token[1] if token else "", "Content-Type": "application/json"}, data=json.dumps(data) if data else None)
			assert r.ok, await r.text()
			return (await r.json())["data"]

		# settings
		await page.goto(f"{base}/studio/integrations")
		card = page.locator(".stu-card", has=page.get_by_role("heading", name="Products from ERPNext"))
		await card.get_by_role("button", name="Set up").click()
		dialog = page.get_by_role("dialog")
		await dialog.get_by_label("Price list").wait_for()
		check("it says what's still missing", await dialog.get_by_text("Choose a price list.", exact=True).is_visible() and await dialog.get_by_role("button", name="Save").is_disabled())
		await dialog.get_by_label("Price list").select_option(label="Website Prices (AED)")
		await page.screenshot(path=f"{out}/erp-settings.png")
		await dialog.get_by_role("button", name="Save").click()
		await card.get_by_text("Prices from Website Prices").wait_for()
		check("the settings are saved", True)

		# choosing items
		await card.get_by_role("link", name="Open Products").click()
		await page.get_by_role("button", name="Add from ERPNext").click()
		await dialog.get_by_label("Search items").fill("OPH-")
		await dialog.locator("tr", has_text="OPH-MUG").wait_for()
		await page.wait_for_timeout(700)
		rows = await dialog.locator("tbody tr").all_inner_texts()
		check("items for sale are listed, without variants", len(rows) == 4, rows)
		check("with price and stock, but no quantity", any(re.search(r"OPH-MUG.*25\.00.*In stock", r, re.S) for r in rows) and any(re.search(r"OPH-SHIRT.*From.*45\.00", r, re.S) for r in rows), rows)
		await dialog.get_by_label("Choose all shown").check()
		await page.screenshot(path=f"{out}/erp-choose.png")
		await dialog.get_by_text("Approve them right away").click()
		await dialog.get_by_role("button", name="Add 4 products").click()
		await dialog.get_by_text("4 products added.").wait_for(timeout=60000)
		check("four products are added", True)
		await dialog.locator("tbody").get_by_text("Added").nth(3).wait_for()
		check("they can't be added twice", await dialog.locator("tbody input:disabled").count() == 4)
		await dialog.get_by_role("button", name="Close").last.click()
		await page.get_by_role("button", name=re.compile("Classic T-shirt")).click()
		await dialog.get_by_text("Visitors see now").wait_for()
		check("the product shows its item and what visitors see", re.search(r"OPH-SHIRT.*From .*45\.00 · In stock", await dialog.inner_text(), re.S))
		await dialog.get_by_role("button", name="Update texts from ERPNext").click()
		await dialog.get_by_text("Nothing new in ERPNext.").wait_for()
		await page.screenshot(path=f"{out}/erp-product.png")
		await page.keyboard.press("Escape")

		# publishing
		made = await api.post("publish.publish", note="ERPNext products")
		check("the website is published", made["status"] == "Live", made)
		guest_ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		guest = await guest_ctx.new_page()
		problems = []
		guest.on("pageerror", lambda e: problems.append(str(e)))
		await guest.goto(f"{base}/products")
		text = await guest.locator("main").inner_text()
		check("visitors see prices and stock", all(re.search(x, text) for x in (r"25\.00", r"18\.00", r"From AED 45\.00", "In stock", "Out of stock")), text[:600])
		html = await guest.content()
		check("nothing internal is in the page", not re.search(r"OPH-|Website Prices|stu:price|Stores -|\b5\.0\b", html))
		await guest.screenshot(path=f"{out}/erp-website.png", full_page=True)
		phone = await (await browser.new_context(viewport={"width": 390, "height": 844})).new_page()
		await phone.goto(f"{base}/products/ceramic-mug")
		check("a product page fits on a phone", await phone.evaluate("document.documentElement.scrollWidth <= innerWidth") and await phone.get_by_text("In stock").first.is_visible())
		await phone.screenshot(path=f"{out}/erp-phone.png")

		# ERPNext changes: a new price, and the last mugs are sold
		name = (await erp("GET", 'Item Price?filters=[["item_code","=","OPH-MUG"],["price_list","=","Website Prices"]]'))[0]["name"]
		await erp("PUT", f"Item Price/{name}", price_list_rate=29)
		store = (await erp("GET", 'Bin?filters=[["item_code","=","OPH-MUG"]]&fields=["warehouse","actual_qty"]'))[0]
		issue = await erp("POST", "Stock Entry", stock_entry_type="Material Issue", items=[{"item_code": "OPH-MUG", "qty": store["actual_qty"], "s_warehouse": store["warehouse"]}])
		await erp("PUT", f"Stock Entry/{issue['name']}", docstatus=1)
		await guest.wait_for_timeout(AFTER)
		await guest.goto(f"{base}/products/ceramic-mug")
		text = await guest.locator("main article").inner_text()
		check("within a minute the new price and “Out of stock” are there, without publishing", "29.00" in text.split("Other products")[0] and "Out of stock" in text.split("Other products")[0], text[:400])
		check("the publication is still the same", (await api.get("publish.get_status"))["live"]["seq"] == made["seq"])

		# asking about a product
		await guest.locator("article a.stu-btn--primary").first.click()
		await guest.wait_for_url(re.compile("about="))
		await guest.get_by_label("Full name").fill("Hamad Test")
		email = f"hamad.{made['seq']}@example.com"
		await guest.locator("input[type=email]").fill(email)
		await guest.locator("textarea[name=message]").fill("Can you deliver to Sharjah?")
		await guest.locator("form[data-stu-form] button[type=submit]").click()
		await guest.get_by_text("Thank you").first.wait_for()
		lead = await erp("GET", f'Lead?filters=[["email_id","=","{email}"]]')
		notes = await erp("GET", f'Comment?filters=[["reference_name","=","{lead[0]["name"]}"]]&fields=["content"]')
		check("the Lead names the item, though the message doesn't", "Product: Ceramic mug (item OPH-MUG)" in notes[0]["content"], notes)
		await page.goto(f"{base}/studio/enquiries")
		await page.get_by_text("Hamad Test").first.click()
		await page.get_by_text("ERPNext item OPH-MUG").wait_for()
		check("Enquiries shows it too", True)
		check("no errors in the browser", not errors and not problems, [*errors, *problems][:3])
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio-erp.localhost:8000")
	ap.add_argument("--admin-password", default=os.environ.get("STUDIO_ADMIN_PASSWORD", "admin"))
	ap.add_argument("--chrome", default=None)
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	sys.exit(asyncio.run(main(a.base, a.admin_password, a.chrome, a.out)))
