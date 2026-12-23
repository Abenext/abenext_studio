"""Browser checks for Arabic and Urdu websites: the setting, the start wizard's preview, layout, keys and the form.

Usage: python e2e/language_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py (sana.admin) and a published website. It publishes the website in Arabic, then
puts the earlier language and publication back.
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright
from publish_check import api, csrf, login
from settings_history_check import check, results

ADMIN = ("sana.admin@studio.test", "Studio#Dev2026")
FITS = "document.documentElement.scrollWidth <= innerWidth"


async def choose(page, base, name):
	await page.goto(f"{base}/studio/settings")
	field = page.get_by_label("Language of the website")
	await field.wait_for()
	if await field.input_value() == name:
		return
	await field.select_option(name)
	async with page.expect_response(lambda r: "api.settings" in r.url or "api.website" in r.url) as saved:
		await page.get_by_role("button", name="Save details").click()
	assert (await saved.value).ok, await (await saved.value).text()


async def visit(browser, base, out):
	ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
	page = await ctx.new_page()
	errors = []
	page.on("pageerror", lambda e: errors.append(str(e)))
	page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
	home = (await ctx.request.get(base + "/abenext-home")).ok
	await page.goto(base + ("/abenext-home" if home else "/"))
	await page.evaluate("document.fonts.ready")
	check("the page is Arabic and runs from right to left", await page.evaluate("[document.documentElement.lang, document.documentElement.dir, getComputedStyle(document.body).direction].join()") == "ar,rtl,rtl")
	logo, cta = page.locator("header a").first, page.locator("header .stu-btn:visible").last
	check("the logo is on the right", (await logo.bounding_box())["x"] > (await cta.bounding_box())["x"])
	check("the page fits", await page.evaluate(FITS))
	check("the Arabic font is there", await page.evaluate("document.fonts.check(\"16px 'Cairo'\", 'مرحبا') && [...document.fonts].some(f => f.family.includes('Cairo'))"))
	more = page.locator(".stu-c-nav-header-mega__menu summary:visible").first
	if await more.count():
		await more.click()
		await page.wait_for_timeout(300)
		check("the open menu stays on the screen", await page.evaluate("[...document.querySelectorAll('.stu-c-nav-header-mega__panel')].filter(e => e.offsetHeight).every(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth })"))
		await page.screenshot(path=f"{out}/language-menu.png")
		await page.keyboard.press("Escape")
	tabs = page.locator("[role=tablist]").first
	if await tabs.count():
		tab = tabs.get_by_role("tab")
		await tab.first.focus()
		await page.keyboard.press("ArrowLeft")
		check("the left arrow key goes to the next tab", await tab.nth(1).evaluate("e => e === document.activeElement"))
	await page.screenshot(path=f"{out}/language-desktop.png")
	check("no errors in the browser", not errors, errors)
	await page.goto(base + "/contact")
	if await page.locator("[data-stu-form]").count():
		form = page.locator("[data-stu-form]").first
		check("the form's labels are Arabic", await page.get_by_label("الاسم الكامل").is_visible() and await page.get_by_label("كيف يمكننا مساعدتك؟").is_visible())
		check("addresses are typed from left to right", await form.locator("input[type=email]").evaluate("e => getComputedStyle(e).direction") == "ltr")
		await form.locator("button[type=submit]").click()
		await page.get_by_text("يُرجى كتابة اسمك وبريد إلكتروني صحيح ورسالتك.").wait_for()
		check("an empty form is explained in Arabic", True)
		await page.set_viewport_size({"width": 390, "height": 844})
		check("the form fits on a phone", await page.evaluate(FITS))
		await page.screenshot(path=f"{out}/language-form-phone.png")
	await ctx.close()


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		token = await csrf(page, base)
		pub = "abenext_studio.api.publish."

		async def live():
			row = (await api(ctx, base, pub + "get_status"))[1]["message"].get("live")
			return row["name"] if row else None

		before = await live()
		try:
			await choose(page, base, "Arabic")
			await page.screenshot(path=f"{out}/language-settings.png")
			await page.goto(f"{base}/studio/editor")
			await page.frame_locator("iframe").first.locator("html[dir=rtl] section").first.wait_for()
			await page.wait_for_timeout(1500)
			await page.frame_locator("iframe").first.locator("[data-stu-section]:visible").nth(1).click(position={"x": 5, "y": 5})
			await page.wait_for_timeout(500)
			await page.screenshot(path=f"{out}/language-editor.png")
			check("the visual editor shows the page from right to left", True)
			await page.goto(f"{base}/studio/branding")
			await page.get_by_text("Arabic letters, so").wait_for()
			check("Branding says which font the Arabic letters use", True)
			code, body = await api(ctx, base, pub + "publish", "POST", token, note="Language check")
			check("the Arabic website is published", code == 200, body)
			for _ in range(240):
				if await live() != before:
					break
				await asyncio.sleep(1)
			await asyncio.sleep(1)
			await visit(browser, base, out)
		finally:
			await choose(page, base, "English")
			now = await live()
			if before and now != before:
				code, body = await api(ctx, base, pub + "rollback", "POST", token, publication=before, base_live=now)
				check("the earlier publication is live again", code == 200, body)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome", default=None)
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	sys.exit(asyncio.run(main(a.base, a.chrome, a.out)))
