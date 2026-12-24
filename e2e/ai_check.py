"""Browser check: set up writing help, ask for texts in the editor, for search results and for a record.

Development only: a test site with a website, served by e2e/serve_fake_ai.py, and the users of e2e/seed_users.py.
    python e2e/ai_check.py --base http://studio-erp.localhost:8007
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright

PASSWORD = "Studio#Dev2026"  # local test users only
results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


async def login(browser, a, user, **kw):
	ctx = await browser.new_context(viewport={"width": 1440, "height": 950}, reduced_motion="reduce", **kw)
	r = await ctx.request.post(f"{a.base}/api/method/login", form={"usr": f"{user}@studio.test", "pwd": PASSWORD})
	assert r.ok, r.status
	page = await ctx.new_page()
	page.on("pageerror", lambda e: errors.append(str(e)))
	return page


errors = []


async def main(a):
	os.makedirs(a.out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {}))
		admin = await login(browser, a, "sana.admin")
		await admin.goto(f"{a.base}/studio/integrations")
		card = admin.locator(".stu-card, article, section, div").filter(has=admin.get_by_role("heading", name="Writing help from AI", exact=True)).last
		await card.wait_for()

		await admin.goto(f"{a.base}/studio/editor")
		await admin.wait_for_selector(".si")
		await admin.locator(".sp-row, .sp li button, [data-section]").first.wait_for()
		check("before it's set up, no button is shown", await admin.get_by_role("button", name="Write with AI").count() == 0)

		await admin.goto(f"{a.base}/studio/integrations")
		await card.get_by_role("button", name="Set up").click()
		dlg = admin.get_by_role("dialog")
		check("it can't be switched on without a key", await dlg.get_by_role("button", name="Save").is_disabled())
		await dlg.get_by_label("API key").fill("wrong")
		await dlg.get_by_label("About the business").fill("We print T-shirts for teams in Dubai.")
		await admin.screenshot(path=f"{a.out}/ai-settings.png")
		await dlg.get_by_role("button", name="Save").click()
		await card.get_by_role("button", name="Test", exact=True).click()
		await admin.get_by_text("Google Gemini doesn't accept the API key.").wait_for()
		check("a wrong key is explained", True)
		await card.get_by_role("button", name="Change").click()
		await dlg.get_by_label("AI service").select_option("Anthropic Claude")
		check("another service needs its own key", await dlg.get_by_role("button", name="Save").is_disabled())
		await dlg.get_by_label("API key").fill("good-key")
		await dlg.get_by_role("button", name="Save").click()
		await card.get_by_role("button", name="Test", exact=True).click()
		await admin.get_by_text("It works: claude-haiku-5-5 answered.").wait_for()
		check("a good key works", True)
		check("the key isn't in the page", "good-key" not in await admin.content())
		await card.scroll_into_view_if_needed()
		await admin.screenshot(path=f"{a.out}/ai-card.png")

		# ---- a content editor, in the visual editor
		page = await login(browser, a, "ayesha.content")
		await page.goto(f"{a.base}/studio/editor")
		await page.wait_for_selector(".ev-chip")
		names = page.locator("#ev-left").get_by_text(a.section, exact=False)
		await names.first.click()
		heading = page.locator('[data-ed-path="props.heading"] input, [data-ed-path="props.heading"] textarea').first
		await heading.wait_for()
		old = await heading.input_value()
		await page.get_by_role("button", name="Write with AI").click()
		dlg = page.get_by_role("dialog")
		await dlg.get_by_label("Your notes").fill("Pick up in Al Quoz")
		await dlg.get_by_role("button", name="Suggest texts").click()
		await dlg.get_by_text("Printed shirts, ready when you need them").first.wait_for()
		await page.screenshot(path=f"{a.out}/ai-suggest.png")
		check("a made-up number is pointed out", await dlg.get_by_text("check it: 5000").count() >= 1)
		doubted = dlg.locator("li", has_text="Trusted by 5000 teams").locator("input[type=checkbox]").first
		check("and isn't ticked", not await doubted.is_checked())
		check("what's missing is named", await dlg.get_by_text("How long delivery takes").count() == 1)
		check("nothing changed so far", await heading.input_value() == old)
		await dlg.get_by_role("button", name="Take over").click()
		check("the chosen text is in the section", await heading.input_value() == "Printed shirts, ready when you need them")
		await page.locator(".ev-chip", has_text="Saved").wait_for(timeout=20000)
		check("the draft is saved as usual", True)
		await page.get_by_role("button", name="Undo").click()
		check("one Undo brings the old text back", await heading.input_value() == old, await heading.input_value())
		await page.locator(".ev-chip", has_text="Saved").wait_for(timeout=20000)

		# ---- search results: too long is refused
		await page.goto(f"{a.base}/studio/pages")
		await page.locator(".pg-title__btn").first.click()
		drawer = page.get_by_role("dialog").first
		await drawer.get_by_role("button", name="Write with AI").click()
		dlg = page.get_by_role("dialog").last
		await dlg.get_by_label("Your notes").fill("Shirts")
		await dlg.get_by_role("button", name="Suggest texts").click()
		await dlg.get_by_text("Too long: 165 characters").wait_for()
		check("a text that's too long can't be chosen", await dlg.locator("input[type=checkbox]:disabled").count() == 1)
		await dlg.get_by_role("button", name="Take over 1 text").click()
		check("the search title is filled in, not saved", await drawer.get_by_label("SEO title").input_value() == "Printed shirts for teams")

		# ---- a record, with rich text
		await page.goto(f"{a.base}/studio/content?collection=studio.product")
		await page.get_by_role("button", name="New product").click()
		drawer = page.get_by_role("dialog").first
		await drawer.locator(".ct-form input").first.fill("Team shirt")
		await drawer.get_by_role("button", name="Write with AI").click()
		dlg = page.get_by_role("dialog").last
		await dlg.get_by_label("Your notes").fill("Cotton")
		await dlg.get_by_role("button", name="Suggest texts").click()
		await dlg.get_by_text("Shirts in your colours.").first.wait_for()
		await page.screenshot(path=f"{a.out}/ai-record.png")
		await dlg.get_by_role("button", name="Take over").click()
		values = await drawer.locator("textarea").evaluate_all("els => els.map(e => e.value)")
		check("a product's text is filled in, without scripts", any("Shirts in your colours" in v for v in values) and not any("script" in v for v in values), values)

		# ---- phone
		phone = await login(browser, a, "ayesha.content", device_scale_factor=2)
		await phone.set_viewport_size({"width": 390, "height": 844})
		await phone.goto(f"{a.base}/studio/content?collection=studio.product")
		await phone.get_by_role("button", name="New product").click()
		await phone.get_by_role("button", name="Write with AI").click()
		dlg = phone.get_by_role("dialog").last
		await dlg.get_by_label("Your notes").fill("Cotton")
		await dlg.get_by_role("button", name="Suggest texts").click()
		await dlg.get_by_text("Shirts in your colours.").first.wait_for()
		await phone.screenshot(path=f"{a.out}/ai-phone.png")
		check("it fits on a phone", not await phone.evaluate("document.documentElement.scrollWidth > innerWidth"))
		check("no errors in the browser", not errors, errors)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--section", default="Hero")
	ap.add_argument("--chrome")
	ap.add_argument("--out", default="e2e/output")
	sys.exit(asyncio.run(main(ap.parse_args())))
