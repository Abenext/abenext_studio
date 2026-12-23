"""Browser checks for client review links: the team in Studio and a client without a login.

Usage: python e2e/reviews_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py and a website with included pages. Leaves one turned-off link per run.
"""

import argparse
import asyncio
import os
import sys

from editor_check import CONTENT, DESIGNER
from playwright.async_api import async_playwright
from settings_history_check import check, person, results, wide


async def client(browser, width=1440):
	ctx = await browser.new_context(viewport={"width": width, "height": 900})
	page = await ctx.new_page()
	errors = []
	page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
	page.on("pageerror", lambda e: errors.append(str(e)))
	return page, errors


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		_ctx, api, team, errors = await person(browser, base, DESIGNER)
		await team.goto(f"{base}/studio/reviews")
		await team.get_by_role("button", name="New review link").click()
		await team.get_by_label("Who is it for?").fill("The bakery owner")
		await team.get_by_role("button", name="Create link").click()
		text = await team.get_by_label("Message with the link").input_value()
		link = next(line for line in text.split("\n") if line.startswith("http"))
		check("the team gets a message to send, with the link", "/studio-review/" in link and "draft" in text, text)
		await team.screenshot(path=f"{out}/reviews-link.png")
		await team.get_by_role("button", name="Close", exact=True).last.click()

		url = base + "/studio-review/" + link.split("/studio-review/")[1]
		page, seen = await client(browser)
		bad = []
		page.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
		await page.goto(url)
		site = page.frame_locator("#view")
		await site.locator("h1").first.wait_for()
		check("a client sees the draft without a login", await site.locator("[data-stu-section]").count() > 2)
		broken = "() => [...document.images].filter(i => i.loading !== 'lazy' && i.complete && !i.naturalWidth).length"
		frame = next(f for f in page.frames if "/page/" in f.url)
		check("its pictures load", await frame.evaluate(broken) == 0 and not bad, bad)
		options = page.locator("#page option")
		second = await options.nth(1).inner_text()
		await page.locator("#page").select_option(index=1)
		wanted = await page.locator("#page").input_value()
		for _ in range(50):
			if any(f.url.endswith("/page/" + wanted) for f in page.frames):
				break
			await page.wait_for_timeout(100)
		await site.locator("h1").first.wait_for()
		await page.get_by_role("button", name="Comments").click()
		check("comments name the page on screen", second in await page.locator("#about").inner_text())
		await page.get_by_label("Your name").first.fill("Bilal")
		await page.locator("#text").fill("Please use <our> new phone number & address")
		await page.get_by_role("button", name="Send comment").click()
		await page.locator("#list .msg").wait_for()
		check("a comment shows as it was typed", await page.locator("#list .msg").inner_text() == "Please use <our> new phone number & address")
		await page.screenshot(path=f"{out}/review-client.png")
		await page.locator("#close").click()
		await page.locator("#page").select_option(index=0)
		await site.locator("h1").first.wait_for()
		inside = site.locator("footer a[href*='/studio-review/']").first
		target = (await inside.get_attribute("href")).split("#")[0]
		await inside.click()
		await page.wait_for_timeout(900)
		check("links between pages stay in the review", any(target in f.url for f in page.frames), (target, [f.url for f in page.frames]))

		await team.reload()
		card = team.locator(".cr-card").first
		await card.get_by_text("new phone number").wait_for()
		check("the team sees the comment and the count", (await team.locator(".stu-nav__count").last.inner_text()).split()[0].isdigit() and "Bilal" in await card.inner_text())
		await card.get_by_role("button", name="Reply").click()
		await team.get_by_label("Reply to Bilal").fill("Done, please look again.")
		await team.get_by_role("button", name="Save reply").click()
		await card.locator(".cr-reply").wait_for()
		await team.screenshot(path=f"{out}/reviews.png", full_page=True)
		await card.get_by_role("button", name="Mark done").click()
		await card.get_by_text("Every comment is done.").wait_for()

		await page.reload()
		await page.get_by_role("button", name="Comments").click()
		panel = await page.locator("#list").inner_text()
		check("the client sees the answer", "Done, please look again." in panel and "Done" in panel, panel)
		await page.locator("#close").click()
		await page.locator("#approve").click()
		await page.screenshot(path=f"{out}/review-approve.png")
		await page.locator("#yes button.main").click()
		await page.locator("#note", has_text="Approved by Bilal").wait_for()
		check("the client approves", not await page.locator("#approve").is_visible())
		check("no unexpected console errors for the client", not seen, seen)
		await team.reload()
		await card.get_by_text("The drafts are exactly as approved.").wait_for()
		check("the team sees the approval", True)

		phone, _e = await client(browser, 390)
		await phone.goto(url)
		await phone.frame_locator("#view").locator("h1").first.wait_for()
		await phone.screenshot(path=f"{out}/review-phone.png")
		over = await wide(phone)
		await phone.get_by_role("button", name="Comments").click()
		await phone.screenshot(path=f"{out}/review-phone-comments.png")
		check("the review fits a phone", over <= 0 and await wide(phone) <= 0, over)

		await card.get_by_role("button", name="Turn off").click()
		await card.get_by_text("Nobody can open it").wait_for()
		r = await page.goto(url)
		check("a link that was turned off shows nothing", r.status == 410 and not await page.locator("iframe").count())
		check("no unexpected console errors in Studio", not errors, errors)

		_ctx, _api, editor, _e = await person(browser, base, CONTENT)
		await editor.goto(f"{base}/studio/reviews")
		await editor.locator(".cr-card").first.wait_for()
		check("editors read comments but can't share drafts", not await editor.get_by_role("button", name="New review link").count() and not await editor.get_by_role("button", name="Copy link").count())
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
