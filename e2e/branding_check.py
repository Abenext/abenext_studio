"""Browser checks for the Branding screen and for fonts reaching visitors.

Usage: python e2e/branding_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py and a published website. Saves a changed theme and puts the old one back.
"""

import argparse
import asyncio
import os
import sys

from editor_check import CONTENT, DESIGNER, Api
from playwright.async_api import async_playwright

results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


LOADED = "async () => { await document.fonts.ready; return [...new Set([...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/['\"]/g, '')))]; }"


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1500, "height": 940})
		api = Api(ctx, base)
		await api.login(DESIGNER)
		start = await api.get("branding.get_branding")
		page = await ctx.new_page()
		errors = []
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		page.on("pageerror", lambda e: errors.append(str(e)))
		try:
			await run(page, api, browser, start, base, out)
		finally:
			now = await api.get("branding.get_branding")
			await api.post("branding.save_branding", website_rev=now["website_rev"], identity=start["identity"], theme_rev=now["theme"]["draft_rev"], tokens=start["theme"]["tokens"])
		check("no unexpected console errors", not [e for e in errors if "409" not in e], errors)
		await browser.close()


async def run(page, api, browser, start, base, out):
	guest = await (await browser.new_context()).new_page()
	fonts = []
	guest.on("response", lambda r: fonts.append((r.status, r.url)) if ".woff2" in r.url else None)
	await guest.goto(base + "/")
	loaded = await guest.evaluate(LOADED)
	check("a visitor gets the website's fonts from the website", {"Manrope", "Inter"} <= set(loaded) and fonts and all(s == 200 and "/files/studio/a/" in u for s, u in fonts), (loaded, fonts))

	await page.goto(f"{base}/studio/branding")
	frame = page.frame_locator(".bp iframe")
	await frame.locator("h1").first.wait_for()
	save = page.get_by_role("button", name="Save branding")
	check("nothing to save at first", await save.is_disabled())
	color = page.get_by_role("textbox", name="Main colour", exact=True).first
	await color.fill("#fde047")
	await color.press("Enter")
	await page.locator("text=hard to read as text").wait_for()
	check("a colour that is hard to read gets a darker shade, and says so", await page.locator(".br-check.is-ok").count() == 1)
	await color.fill("#0f766e")
	await color.press("Enter")
	button = frame.locator(".stu-btn--primary").first
	for _ in range(40):
		seen = await button.evaluate("e => getComputedStyle(e).backgroundColor")
		if seen == "rgb(15, 118, 110)":
			break
		await page.wait_for_timeout(100)
	check("the preview shows an unsaved colour", seen == "rgb(15, 118, 110)", seen)
	await page.get_by_label("Headings").select_option(label="Lora (serif)")
	for _ in range(40):
		now = await frame.locator("body").evaluate(LOADED)
		if "Lora" in now:
			break
		await page.wait_for_timeout(100)
	check("and an unsaved font", "Lora" in now, now)
	await page.get_by_role("button", name="Square").click()
	await page.screenshot(path=f"{out}/branding.png")

	await page.click("summary:has-text('All colours')")
	caption = page.get_by_role("textbox", name="Captions", exact=True)
	await caption.fill("#cccccc")
	await caption.press("Enter")
	await page.locator(".br-check.is-bad").wait_for()
	check("hard to read text is named", "Captions on page" in await page.locator(".br-check").inner_text(), await page.locator(".br-check").inner_text())
	await page.click("text=with the nearest shades")
	await page.locator(".br-check.is-ok").wait_for()
	check("one click fixes it", await caption.input_value() != "#cccccc")

	await save.click()
	await page.locator("text=The live website shows it after you publish").wait_for()
	saved = await api.get("branding.get_branding")
	check("saved as a draft", saved["theme"]["tokens"]["colors"]["brand"] == "#0f766e" and "Lora" in saved["theme"]["tokens"]["type"]["families"]["heading"])
	await guest.reload()
	check("the live website hasn't changed", "Lora" not in await guest.evaluate(LOADED))

	# someone else saves first
	other = saved
	await api.post("branding.save_branding", theme_rev=other["theme"]["draft_rev"], tokens={**other["theme"]["tokens"], "details": {"eyebrow": "plain"}})
	await page.get_by_role("button", name="Round", exact=True).click()
	await save.click()
	await page.locator("text=Open the newer version").wait_for()
	check("a newer version isn't overwritten", (await api.get("branding.get_branding"))["theme"]["tokens"]["details"]["eyebrow"] == "plain")
	await page.click("text=Open the newer version")
	await page.locator("text=Open the newer version").wait_for(state="detached")

	await page.get_by_label("Tagline").fill("Something else")
	await page.click("a:has-text('Pages') >> nth=0")
	await page.locator(".stu-dlg", has_text="Save your branding").wait_for()
	await page.click(".stu-dlg__foot >> text=Don't save")
	await page.wait_for_url("**/studio/pages")
	check("leaving asks about unsaved changes", True)

	c2 = await browser.new_context()
	api2 = Api(c2, base)
	await api2.login(CONTENT)
	p2 = await c2.new_page()
	await p2.goto(f"{base}/studio/branding")
	await p2.get_by_label("Tagline").wait_for()
	disabled = [await p2.get_by_label("Headings").is_disabled(), await p2.get_by_role("textbox", name="Main colour", exact=True).first.is_disabled(), await p2.get_by_role("button", name="Square").is_disabled()]
	check("a content editor can edit words but not colours, fonts or shape", all(disabled) and await p2.get_by_label("Tagline").is_enabled(), disabled)
	now = await api2.get("branding.get_branding")
	refused = False
	try:
		await api2.post("branding.save_branding", theme_rev=now["theme"]["draft_rev"], tokens=now["theme"]["tokens"])
	except AssertionError:
		refused = True
	check("and the server refuses it too", refused)


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome", default=os.environ.get("STUDIO_CHROME", "/usr/bin/google-chrome"))
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	asyncio.run(main(a.base.rstrip("/"), a.chrome if os.path.exists(a.chrome) else None, a.out))
	print(f"{sum(results)}/{len(results)} passed")
	sys.exit(0 if all(results) else 1)
