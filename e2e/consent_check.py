"""Browser checks for the cookie banner: nothing is asked of Google before a visitor accepts.

Usage: python e2e/consent_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py (sana.admin) and a website that can be published. Google is never contacted:
requests to it are answered by this script. It publishes with Google Analytics, then puts the website's earlier
publication and analytics settings back.
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright
from publish_check import api, csrf, login
from settings_history_check import check, results

ADMIN = ("sana.admin@studio.test", "Studio#Dev2026")
GA = "G-STUDIOTEST1"
FAKE = "document.cookie='_ga=GA1.1.1.1; path=/; max-age=9999';document.cookie='_ga_STUDIOTEST1=x; path=/; max-age=9999';"


async def visitor(browser, width=1440, js=True, gpc=False):
	ctx = await browser.new_context(viewport={"width": width, "height": 900}, java_script_enabled=js)
	google, errors = [], []

	async def answer(route):
		google.append(route.request.url)
		await route.fulfill(status=200, content_type="text/javascript", body=FAKE)

	await ctx.route("**/*google*/**", answer)
	if gpc:
		await ctx.add_init_script("Object.defineProperty(navigator, 'globalPrivacyControl', { value: true })")
	page = await ctx.new_page()
	page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
	page.on("pageerror", lambda e: errors.append(str(e)))
	return ctx, page, google, errors


async def cookies(ctx):
	return [c["name"] for c in await ctx.cookies() if c["name"].startswith("_ga")]


async def tracked(ctx):
	"""Wait for Google's (pretended) cookies. The page's policy blocks Playwright's own wait function."""
	for _ in range(50):
		if await cookies(ctx):
			return
		await asyncio.sleep(0.1)


async def visit(browser, base, home, other, out):
	ctx, page, google, errors = await visitor(browser)
	await page.goto(base + home)
	banner = page.get_by_role("region", name="Cookies")
	again = page.get_by_role("button", name="Cookie choices")
	await banner.wait_for()
	await page.wait_for_timeout(500)
	check("a new visitor is asked, and Google isn't contacted", not google and not await cookies(ctx), google)
	await page.screenshot(path=f"{out}/consent-desktop.png")
	yes, no = banner.get_by_role("button", name="Accept"), banner.get_by_role("button", name="Decline")
	style = "e => { const s = getComputedStyle(e); return [s.color, s.backgroundColor, s.borderColor, e.offsetWidth, e.offsetHeight].join() }"
	check("Accept and Decline look the same", await yes.evaluate(style) == await no.evaluate(style))
	await page.keyboard.press("Tab")
	await page.keyboard.press("Tab")
	check("keyboard users reach the banner right after the skip link", await banner.evaluate("e => e.contains(document.activeElement)"))
	await no.click()
	await page.goto(base + other)
	await page.wait_for_timeout(400)
	check("declining is remembered, and nothing loads", await banner.is_hidden() and not google and not await cookies(ctx))
	await again.click()
	check("Cookie choices opens the banner again, with focus in it", await banner.is_visible() and await banner.evaluate("e => e.contains(document.activeElement)"))
	await yes.click()
	await tracked(ctx)
	check("accepting loads Google Analytics", len(google) == 1 and GA in google[0], google)
	layer = await page.evaluate("dataLayer.map(a => Array.from(a)).filter(a => a[0] !== 'js')")
	check("only statistics are allowed, not advertising", layer[0][2]["analytics_storage"] == "granted" and layer[0][2]["ad_storage"] == "denied" and layer[1][:2] == ["config", GA], layer)
	await page.goto(base + home)
	await tracked(ctx)
	check("the next page loads it without asking", await banner.is_hidden() and len(google) == 2, google)
	await again.click()
	await no.click()
	check("changing to Decline removes Google's cookies and stops it", not await cookies(ctx) and await page.evaluate(f"window['ga-disable-{GA}']") is True, await cookies(ctx))
	await page.reload()
	await page.wait_for_timeout(400)
	check("and it stays off", len(google) == 2 and not await cookies(ctx), google)
	check("no errors in the browser", not errors, errors)
	await ctx.close()

	ctx, page, google, _e = await visitor(browser, 390)
	await page.goto(base + home)
	await page.get_by_role("region", name="Cookies").wait_for()
	await page.wait_for_timeout(300)
	await page.screenshot(path=f"{out}/consent-phone.png")
	check("the banner fits on a phone", await page.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('.stu-consent').getBoundingClientRect().left >= 0"))
	await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
	await page.wait_for_timeout(300)
	check("the end of the page can still be reached", await page.evaluate("(document.querySelector('footer')||document.querySelector('main')).getBoundingClientRect().bottom <= document.querySelector('.stu-consent').getBoundingClientRect().top + 1"))
	await ctx.close()

	ctx, page, google, _e = await visitor(browser, js=False)
	await page.goto(base + home)
	check("without JavaScript there's no banner and no tracking", await page.locator(".stu-consent").is_hidden() and not google)
	await ctx.close()

	ctx, page, google, _e = await visitor(browser, gpc=True)
	await page.goto(base + home)
	await page.wait_for_timeout(400)
	check("a browser that asks for privacy isn't asked or tracked", await page.locator(".stu-consent").is_hidden() and not google and await page.get_by_role("button", name="Cookie choices").is_visible())
	await ctx.close()


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		token = await csrf(page, base)
		web, pub = "abenext_studio.api.website.", "abenext_studio.api.publish."
		before = (await api(ctx, base, web + "get_analytics"))[1]["message"]
		status = (await api(ctx, base, pub + "get_status"))[1]["message"]
		live = status["live"]["name"] if status.get("live") else None
		try:
			await page.goto(f"{base}/studio/integrations")
			await page.get_by_role("heading", name="Website analytics").wait_for()
			card = page.locator("section, article, div").filter(has=page.get_by_role("heading", name="Website analytics")).last
			await card.get_by_role("button").first.click()
			dialog = page.get_by_role("dialog")
			await dialog.get_by_label("Provider").select_option("Google Analytics 4")
			await dialog.get_by_label("Measurement ID").fill(GA)
			included = [x for x in before["pages"] if x["status"] == "Included"]
			home = next(x for x in included if x["route"] == "/")["route"]
			other = next(x for x in included if x["route"] != "/")
			await dialog.get_by_label("Privacy page").select_option(other["name"])
			await page.screenshot(path=f"{out}/consent-settings.png")
			await dialog.get_by_role("button", name="Save").click()
			await page.get_by_text("Saved. Publish to apply it.").wait_for()
			code, body = await api(ctx, base, pub + "publish", "POST", token, note="Cookie banner check")
			check("an administrator chooses it and publishes", code == 200, body)
			for _ in range(240):
				now = (await api(ctx, base, pub + "get_status"))[1]["message"]
				if now.get("live") and now["live"]["name"] != live:
					break
				await asyncio.sleep(1)
			await asyncio.sleep(1)
			await visit(browser, base, other["route"] if not (await ctx.request.get(base + home)).headers.get("x-studio-publication") else home, other["route"], out)
		finally:
			now = (await api(ctx, base, web + "get_analytics"))[1]["message"]
			await api(ctx, base, web + "save_analytics", "POST", token, base_rev=now["draft_rev"], provider=before["provider"], domain=before["domain"], host=before["host"], measurement_id=before["id"], consent_text=before["consent_text"], consent_page=before["consent_page"])
			current = (await api(ctx, base, pub + "get_status"))[1]["message"]["live"]
			if live and current["name"] != live:
				code, body = await api(ctx, base, pub + "rollback", "POST", token, publication=live, base_live=current["name"])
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
