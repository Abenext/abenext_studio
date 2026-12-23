"""Browser checks for the Enquiries inbox.

Usage: python e2e/enquiries_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py. Sends three enquiries as a visitor (at most 10 an hour are accepted) and
deletes them again.
"""

import argparse
import asyncio
import os
import sys

from editor_check import CONTENT, DESIGNER, Api
from playwright.async_api import async_playwright
from settings_history_check import ADMIN, check, person, results, wide

MARK = "inbox-check"
PEOPLE = (
	("Hina Aslam", "I'd like a quote for a new website.\nCould you call me this week?", "+92 300 0000000", "Test Bakery"),
	("Bilal Raza", "Do you also build online shops? " * 12, "", ""),
	("Cheap SEO", "Buy 1000 links today", "", ""),
)


async def clean(api):
	for status in ("", "Spam"):
		for r in (await api.get("enquiries.list_enquiries", status=status, search=MARK))["rows"]:
			await api.post("enquiries.delete_enquiry", name=r["name"])


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		_ctx, admin, page, errors = await person(browser, base, ADMIN)
		await clean(admin)
		visitor = await browser.new_context()
		for n, (name, message, phone, company) in enumerate(PEOPLE):
			r = await visitor.request.post(
				f"{base}/api/method/abenext_studio.api.forms.submit_enquiry",
				headers={"Accept": "application/json"},
				form={"full_name": name, "email": f"{MARK}-{n}@example.com", "message": message, "phone": phone, "company": company, "page": "/contact"},
			)
			assert r.ok, await r.text()

		before = (await admin.get("enquiries.list_enquiries"))["counts"]["New"]
		await page.goto(f"{base}/studio/")
		count = page.locator("a[href='/studio/enquiries'] .stu-nav__count")
		await count.wait_for()
		check("the menu shows how many are new", (await count.inner_text()).split()[0] == str(before), await count.inner_text())
		await page.get_by_role("link", name="Open enquiries").click()
		await page.get_by_placeholder("Search name").fill(MARK)
		await page.wait_for_function("document.querySelectorAll('.en-row').length === 3")
		check("the search finds the visitors' messages", True)
		await page.locator(".en-row", has_text="Hina Aslam").click()
		article = page.get_by_role("article")
		await article.get_by_text("Could you call me this week?").wait_for()
		check("the message opens with its details", "Test Bakery" in await article.inner_text())
		reply = await article.get_by_role("link", name="Reply by email").get_attribute("href")
		check("reply opens an email to the visitor", reply.startswith("mailto:inbox-check-0%40example.com?subject="), reply)
		await article.get_by_role("button", name="Contacted").click()
		await page.wait_for_function(f"(document.querySelector('a[href=\"/studio/enquiries\"] .stu-nav__count')?.innerText || '0').split(/\\s/)[0] === '{before - 1}'")
		check("a new status updates the count in the menu", True)
		await article.get_by_label("Your team's notes").fill("Called on Wednesday")
		await page.locator(".en-row", has_text="Bilal Raza").click()
		check("unsaved notes aren't lost by accident", await page.get_by_role("dialog", name="Leave these notes?").is_visible())
		await page.get_by_role("button", name="Stay here").click()
		await page.get_by_role("link", name="Pages", exact=True).click()
		check("nor by leaving the screen", await page.get_by_role("dialog", name="Leave these notes?").is_visible() and "/enquiries" in page.url)
		await page.get_by_role("button", name="Stay here").click()
		await article.get_by_role("button", name="Save notes").click()
		await page.wait_for_function("[...document.querySelectorAll('.en-foot button')][0].disabled")
		await page.screenshot(path=f"{out}/enquiries.png")
		await page.reload()
		await article.wait_for()
		check("a link to one enquiry opens it with its notes", await article.get_by_label("Your team's notes").input_value() == "Called on Wednesday")
		await page.get_by_placeholder("Search name").fill(MARK)
		await page.locator(".en-tabs").get_by_role("button", name="All").click()
		await page.locator(".en-row", has_text="Cheap SEO").click()
		await article.get_by_text("Buy 1000 links").wait_for()
		await article.get_by_role("button", name="Spam").click()
		await page.wait_for_timeout(400)
		await page.locator(".en-tabs").get_by_role("button", name="All").click()
		await page.wait_for_function("document.querySelectorAll('.en-row').length === 2")
		check("spam leaves the list", True)
		async with page.expect_download() as d:
			await page.get_by_role("link", name="Export CSV").click()
		path = await (await d.value).path()
		with open(path, encoding="utf-8-sig") as f:
			text = f.read()
		check("the export holds what the list shows", "Hina Aslam" in text and "Cheap SEO" not in text, text)
		await article.get_by_role("button", name="Delete").click()
		await page.get_by_role("dialog").get_by_role("button", name="Delete").click()
		await page.get_by_text("The enquiry was deleted.").wait_for()
		check("deleting goes back to the list", await page.get_by_role("article").count() == 0)
		check("no unexpected console errors", not errors, errors)

		_ctx, _api, page, _errors = await person(browser, base, CONTENT)
		await page.goto(f"{base}/studio/enquiries")
		await page.locator(".en-tools").wait_for()
		await page.locator(".en-tabs").get_by_role("button", name="All").click()
		await page.locator(".en-row").first.click()
		await page.get_by_role("article").wait_for()
		check("editors answer enquiries but can't delete or export", not await page.get_by_role("button", name="Delete").count() and not await page.get_by_role("link", name="Export CSV").count())
		_ctx, _api, page, _errors = await person(browser, base, DESIGNER)
		await page.goto(f"{base}/studio/enquiries")
		await page.locator(".sc-problem").wait_for()
		check("other roles are refused", not await page.locator(".en-row").count())

		_ctx, _api, page, _errors = await person(browser, base, ADMIN, width=390)
		await page.goto(f"{base}/studio/enquiries")
		await page.locator(".en-tools").wait_for()
		await page.locator(".en-tabs").get_by_role("button", name="All").click()
		await page.locator(".en-row").first.wait_for()
		over = await wide(page)
		await page.screenshot(path=f"{out}/enquiries-phone-list.png")
		await page.locator(".en-row").first.click()
		await page.get_by_role("article").wait_for()
		await page.screenshot(path=f"{out}/enquiries-phone.png")
		check("list and message fit a phone, one at a time", over <= 0 and await wide(page) <= 0 and not await page.locator(".en-tools").is_visible())
		await page.get_by_role("button", name="Back to the list").click()
		await page.locator(".en-tools").wait_for()
		await clean(admin)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome")
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	sys.exit(asyncio.run(main(a.base, a.chrome, a.out)))
