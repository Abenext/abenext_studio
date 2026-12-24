"""Browser checks for Settings, Integrations and Revision history.

Usage: python e2e/settings_history_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py and a published website. Puts back what it changes in the drafts and settings.
"""

import argparse
import asyncio
import os
import sys

from editor_check import CONTENT, DESIGNER, Api
from playwright.async_api import async_playwright

ADMIN = ("sana.admin@studio.test", DESIGNER[1])
results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


async def person(browser, base, user, width=1440):
	ctx = await browser.new_context(viewport={"width": width, "height": 900})
	api = Api(ctx, base)
	await api.login(user)
	page = await ctx.new_page()
	errors = []
	page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
	page.on("pageerror", lambda e: errors.append(str(e)))
	return ctx, api, page, errors


async def wide(page):
	return await page.evaluate("document.documentElement.scrollWidth - innerWidth")


async def settings(page, api, base, out):
	start = (await api.get("settings.get_settings"))["website"]
	await page.goto(f"{base}/studio/settings")
	save = page.get_by_role("button", name="Save details")
	await page.get_by_label("Tagline").wait_for()
	check("settings: nothing to save at first", await save.is_disabled())
	await page.get_by_label("Tagline").fill("A line from the check")
	await page.get_by_role("button", name="Add a link").click()
	last = page.locator(".st-links li").last
	await last.locator("input").fill("not an address")
	await save.click()
	await page.locator(".sc-problem").wait_for()
	check("settings: a wrong social link is refused in plain words", "https://" in await page.locator(".sc-problem").inner_text())
	await page.screenshot(path=f"{out}/settings-error.png")
	await last.locator("input").fill("https://example.com/profile")
	await save.click()
	await page.get_by_text("Saved. Publish to change the live website.").wait_for()
	now = (await api.get("settings.get_settings"))["website"]
	check("settings: details are saved", now["tagline"] == "A line from the check" and now["social_links"][-1]["url"] == "https://example.com/profile", now)
	await page.screenshot(path=f"{out}/settings.png", full_page=True)
	limit = page.get_by_label("Versions kept for each item")
	was = await limit.input_value()
	await limit.fill("3")
	await page.get_by_role("button", name="Save limits").click()
	await page.locator(".st-wide .sc-problem").wait_for()
	check("settings: a limit outside its range is refused", "between 10 and 500" in await page.locator(".st-wide .sc-problem").inner_text())
	await page.get_by_role("link", name="Pages", exact=True).click()
	check("settings: leaving with unsaved changes asks first", await page.get_by_role("dialog", name="Leave without saving?").is_visible())
	await page.get_by_role("button", name="Stay here").click()
	await limit.fill(was)
	await page.goto(f"{base}/studio/")
	link = page.get_by_role("link", name="Add your business details")
	await link.wait_for()
	check("overview: the business details step opens Settings", (await link.get_attribute("href")) == "/studio/settings")
	return start


async def history(page, api, base, out, start):
	docs = await api.get("revisions.list_documents")
	site = next(d for d in docs if d["doctype"] == "Studio Website")
	await page.goto(f"{base}/studio/revisions")
	await page.locator(".rv-doc").first.wait_for()
	check("history: every kind of draft is listed", await page.locator(".rv-doc").count() == len(docs))
	await page.get_by_placeholder("Search pages").fill("business details")
	check("history: the search narrows the list", await page.locator(".rv-doc").count() == 1)
	await page.locator(".rv-doc").first.click()
	await page.locator(".rv-list > li").first.wait_for()
	versions = (await api.get("revisions.list_versions", doctype=site["doctype"], name=site["name"]))["versions"]
	target = None
	for n, v in enumerate(versions):
		diff = await api.get("revisions.compare", revision=v["name"])
		if any(c["what"] == "Tagline" and c["version"] == (start["tagline"] or "") for c in diff["changes"]):
			target = n
			break
	check("history: the state before the first change was kept", target is not None, versions)
	row = page.locator(".rv-list > li").nth(target)
	await row.get_by_role("button", name="Compare").click()
	await row.locator("table").wait_for()
	text = await row.locator("table").inner_text()
	check("history: compare shows both values", "Tagline" in text and "A line from the check" in text, text)
	await page.screenshot(path=f"{out}/history.png", full_page=True)
	await row.get_by_role("button", name="Restore").click()
	await page.get_by_role("dialog").get_by_role("button", name="Restore to draft").click()
	await page.locator(".sc-notice").wait_for()
	now = (await api.get("settings.get_settings"))["website"]
	check("history: restoring puts the old details back in the draft", (now["tagline"], now["social_links"]) == (start["tagline"], start["social_links"]), now)
	check("history: the replaced draft is kept", "Before a restore" in await page.locator(".rv-list").inner_text())
	home = next(d for d in docs if d["name"] == start["home_page"])
	await page.goto(f"{base}/studio/revisions?item={home['doctype']}:{home['name']}")
	await page.locator(".rv-list > li").first.wait_for()
	async with page.context.expect_page() as popup:
		await page.locator(".rv-list > li").first.get_by_role("button", name="Preview").click()
	shown = await popup.value
	await shown.locator("h1").first.wait_for()
	check("history: a page version opens as a real page", "/studio-preview/version/" in shown.url and await shown.locator("[data-stu-section]").count() > 2, shown.url)
	await shown.close()
	await page.get_by_role("button", name="Publications", exact=True).click()
	await page.locator(".pb-table tbody tr").first.wait_for()
	check("history: publications are listed with their actions", await page.locator(".pb-table").get_by_role("button", name="View").count() >= 1)
	await page.screenshot(path=f"{out}/history-publications.png")


async def integrations(page, api, base, out):
	await page.goto(f"{base}/studio/integrations")
	await page.get_by_role("heading", name="Email for each enquiry").wait_for()
	state = await api.get("integrations.get_integrations")
	await page.screenshot(path=f"{out}/integrations.png", full_page=True)
	field = page.get_by_label("Send to")
	was = await field.input_value()
	await field.fill("nobody")
	await page.get_by_role("button", name="Save", exact=True).click()
	await page.locator(".sc-problem").wait_for()
	check("integrations: a wrong address is refused", "isn't an email address" in await page.locator(".sc-problem").inner_text())
	await field.fill("owner@example.com, sales@example.com")
	await page.get_by_role("button", name="Save", exact=True).click()
	await page.get_by_text("Saved.", exact=True).wait_for()
	check("integrations: who gets enquiries is saved", (await api.get("integrations.get_integrations"))["email"]["recipients"] == ["owner@example.com", "sales@example.com"])
	test = page.get_by_role("button", name="Send a test")
	check("integrations: a test is offered only when the site can send", await test.is_enabled() == state["email"]["can_send"])
	await field.fill(was)
	await page.get_by_role("button", name="Save", exact=True).click()
	await page.wait_for_timeout(600)
	body = await page.locator("main").inner_text()
	check("integrations: ERPNext's card says what is true here", ("ERPNext isn't installed" in body) == (not state["crm"]["available"]))
	await page.locator(".stu-card", has=page.get_by_role("heading", name="Website analytics")).get_by_role("button", name="Set up" if state["analytics"]["provider"] == "None" else "Change", exact=True).click()
	provider = page.get_by_role("dialog", name="Website analytics").get_by_label("Provider")
	await provider.wait_for()
	check("integrations: analytics can be chosen here", await provider.locator("option").count() == 3)
	await page.keyboard.press("Escape")


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		_ctx, api, page, errors = await person(browser, base, ADMIN)
		start = await settings(page, api, base, out)
		await history(page, api, base, out, start)
		await integrations(page, api, base, out)
		check("no unexpected console errors", not [e for e in errors if "417" not in e], errors)

		_ctx, _api, page, _errors = await person(browser, base, CONTENT)
		await page.goto(f"{base}/studio/settings")
		await page.get_by_label("Tagline").wait_for()
		check("editors see business details, not the limits or the domain", await page.get_by_label("Website domain").is_disabled() and not await page.get_by_text("Limits and clean-up").count())
		await page.goto(f"{base}/studio/revisions")
		await page.locator(".rv-list > li").first.wait_for()
		check("editors can compare pages but not restore them", await page.get_by_role("button", name="Preview").count() > 0 and await page.get_by_role("button", name="Restore").count() == 0)

		_ctx, _api, page, _errors = await person(browser, base, ADMIN, width=390)
		for path, ready in (("settings", ".st-grid"), ("integrations", ".in-grid"), ("revisions", ".rv-doc"), ("revisions?tab=publications", ".pb-table")):
			await page.goto(f"{base}/studio/{path}")
			await page.locator(ready).first.wait_for()
			over = await wide(page)
			check(f"{path} fits a phone", over <= 0, over)
			await page.screenshot(path=f"{out}/phone-{path.split('?')[-1].replace('=', '-')}.png", full_page=True)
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
