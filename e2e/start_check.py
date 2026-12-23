"""Browser checks for the start wizard: from an empty site to a draft website.

Usage: python e2e/start_check.py --base http://studio-fresh.localhost:8004 [--out e2e/output]
DELETES the site's Studio website first (bench command below), so run it on a test site only:
    bench --site <test site> execute abenext_studio.tests.test_start.clear
Needs the users from e2e/seed_users.py and developer mode (Elevate is a concept).
"""

import argparse
import asyncio
import io
import os
import sys

from playwright.async_api import async_playwright
from settings_history_check import check, person, results, wide

ADMIN = ("sana.admin@studio.test", "Studio#Dev2026")
DESIGNER = ("omar.designer@studio.test", "Studio#Dev2026")


def logo():
	from PIL import Image, ImageDraw

	out = io.BytesIO()
	im = Image.new("RGBA", (420, 120), (0, 0, 0, 0))
	d = ImageDraw.Draw(im)
	d.ellipse((6, 16, 94, 104), fill=(15, 118, 110))
	d.rounded_rectangle((116, 44, 400, 76), 12, fill=(15, 23, 42))
	im.save(out, "PNG")
	return out.getvalue()


async def quiet(page):
	"""Wait until the answers are saved and the preview shows them."""
	await page.wait_for_timeout(700)
	await page.wait_for_function("!document.querySelector('.sp-head small') && document.querySelector('.sp-stage').getAttribute('aria-busy') === 'false'", timeout=20000)


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		_c, _api, other, _e = await person(browser, base, DESIGNER)
		await other.goto(f"{base}/studio/start")
		check("only an administrator can start", await other.get_by_text("A Studio Administrator creates the website").is_visible() or await other.get_by_text("A Studio Administrator creates the website").wait_for() is None)

		_ctx, _api, page, errors = await person(browser, base, ADMIN)
		await page.goto(f"{base}/studio/")
		await page.get_by_role("link", name="Create my website").click()
		await page.get_by_role("heading", name="Choose a template").wait_for()
		await page.get_by_role("button", name="Continue").click()
		await page.get_by_text("Choose a template.").wait_for()
		check("a template has to be chosen first", await page.get_by_role("radio").count() == 2)
		await page.get_by_role("radio", name="Elevate").check()
		await quiet(page)
		check("choosing one shows it in the preview", "Brightline" in await page.frame_locator(".sp-stage iframe").locator("header").first.inner_text())
		await page.screenshot(path=f"{out}/start-template.png")
		await page.get_by_role("button", name="Continue").click()
		await page.get_by_role("heading", name="Tell us about the business").wait_for()
		go = page.get_by_role("button", name="Continue")
		await go.click()
		await page.get_by_text("Enter the name of the business.").wait_for()
		check("Continue says what is missing, at the field", await page.evaluate("document.activeElement.closest('.stu-field').textContent.includes('Business name')"))
		await page.get_by_label("Business name").fill("Maple & Rye")
		await page.get_by_label("What does it do?").fill("We bake sourdough bread and pastries every morning.")
		await page.get_by_label("Email for visitors").fill("not-an-address")
		await go.click()
		await page.get_by_text("isn't an email address").wait_for()
		check("a wrong address is refused", await page.get_by_role("heading", name="Tell us about the business").is_visible())
		await page.get_by_label("Email for visitors").fill("hello@maple.example.com")
		await page.get_by_role("textbox", name="Phone", exact=True).fill("+92 21 5550190")
		await quiet(page)
		site = page.frame_locator(".sp-stage iframe")
		check("the preview has the business's name", "Maple & Rye" in await site.locator("header").first.inner_text() and await page.get_by_text("isn't an email address").count() == 0)
		await page.screenshot(path=f"{out}/start-business.png")
		await go.click()
		await page.get_by_role("heading", name="Make it yours").wait_for()
		await page.get_by_role("button", name="Choose: Logo", exact=True).click()
		await page.locator("input[type=file]").set_input_files({"name": "maple.png", "mimeType": "image/png", "buffer": logo()})
		await page.get_by_role("dialog").wait_for(state="hidden")
		await page.get_by_role("button", name="Use the colour #0f766e").click()
		await quiet(page)
		button = site.locator(".stu-btn--primary").first
		color = await button.evaluate("e => getComputedStyle(e).backgroundColor")
		loaded = await site.locator("header img").first.evaluate("i => i.complete && i.naturalWidth > 0")
		check("logo and colour show in the preview", color == "rgb(15, 118, 110)" and loaded, color)
		await page.screenshot(path=f"{out}/start-look.png")

		await page.reload()
		await page.get_by_role("heading", name="Make it yours").wait_for()
		check("closing and coming back continues at the same step", await page.get_by_text("Your earlier answers are still here.").is_visible() and await page.get_by_role("button", name="Replace: Logo", exact=True).is_visible())
		await quiet(page)
		await go.click()
		await page.get_by_role("heading", name="What should the website have?").wait_for()
		await page.get_by_role("checkbox", name="Projects").uncheck()
		await page.get_by_role("checkbox", name="Product demos").uncheck()
		await quiet(page)
		check("a part that is turned off leaves the menu too", await site.locator("header a", has_text="Projects").count() == 0 and await site.locator("header a", has_text="Contact").count() > 0)
		await site.locator("header a", has_text="Contact").first.click()
		await site.locator("form[data-stu-form]").wait_for()
		check("links work in the preview, and the contact page has a form", True)
		await page.screenshot(path=f"{out}/start-parts.png")
		await go.click()
		await page.get_by_role("heading", name="Ready to create").wait_for()
		await page.screenshot(path=f"{out}/start-review.png")

		phone_ctx, _a, phone, _e2 = await person(browser, base, ADMIN)
		await phone.set_viewport_size({"width": 390, "height": 844})
		await phone.goto(f"{base}/studio/start")
		await phone.get_by_role("heading", name="Ready to create").wait_for()
		check("it fits on a phone", await wide(phone) <= 0, await wide(phone))
		await phone.screenshot(path=f"{out}/start-phone.png")

		await page.get_by_role("button", name="Create draft website").dblclick()
		await page.get_by_role("heading", name="Maple & Rye has a draft website.").wait_for(timeout=60000)
		check("one press makes the draft website", True)
		await page.screenshot(path=f"{out}/start-done.png")
		await page.get_by_role("link", name="Edit the home page").click()
		canvas = page.frame_locator("iframe").first
		await canvas.locator("h1").first.wait_for(timeout=30000)
		check("the editor opens the new home page", "Maple & Rye" in await canvas.locator("body").inner_text())
		await page.goto(f"{base}/studio/start")
		await page.get_by_text("This site already has a website").wait_for()
		check("afterwards the wizard leads to the editor", await page.get_by_role("link", name="Edit website").count() > 0)
		visitor = await (await browser.new_context()).request.get(f"{base}/contact")
		check("nothing is public", "Maple" not in await visitor.text())
		errors = [e for e in errors if "417" not in e]  # the refused email address
		check("no other errors in the browser", not errors, errors)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--chrome", default=None)
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	sys.exit(asyncio.run(main(a.base, a.chrome, a.out)))
