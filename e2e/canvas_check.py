"""Browser checks for the Canvas template, in its preview: categories, product pictures and asking for a quote.

Usage: python e2e/canvas_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py. Changes nothing on the site.
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright
from settings_history_check import check, person, results, wide

ADMIN = ("sana.admin@studio.test", "Studio#Dev2026")


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx, _api, page, errors = await person(browser, base, ADMIN)
		at = lambda key: f"{base}/studio-preview/template/canvas?page={key}"  # noqa: E731
		await page.goto(f"{base}/studio/templates")
		await page.locator(".tp-shot img").first.wait_for()
		shots = page.locator(".tp-shot img")
		for i in range(await shots.count()):  # they load when they come into view
			await shots.nth(i).scroll_into_view_if_needed()
		await page.wait_for_function("[...document.querySelectorAll('.tp-shot img')].every(i => i.complete)")
		check("the library shows pictures of the templates", await page.evaluate("[...document.querySelectorAll('.tp-shot img')].every(i => i.naturalWidth)"))
		await page.screenshot(path=f"{out}/canvas-library.png")

		await page.goto(at("products"))
		cards = page.locator(".stu-c-collection-products__card:visible")
		gifts = page.get_by_role("button", name="Gifts")
		await gifts.click()
		check("a category shows only its products", await cards.count() == 2 and await gifts.get_attribute("aria-pressed") == "true", await cards.count())
		check("the number is announced", await page.locator("[data-stu-count]").inner_text() == "2 products shown")
		await page.get_by_role("button", name="Everything").click()
		check("everything comes back", await cards.count() == 7)

		await page.get_by_role("link", name="Classic T-shirt").click()
		await page.get_by_role("heading", level=1, name="Classic T-shirt").wait_for()
		pictures = page.locator("[data-stu-pic]:visible")
		first = await pictures.locator("img").get_attribute("src")
		await page.get_by_role("button", name="Picture 2 of 3").click()
		check("a small picture changes the large one", await pictures.count() == 1 and await pictures.locator("img").get_attribute("src") != first)
		shown = await page.evaluate("[...document.querySelectorAll('[data-stu-thumbs] img')].every(i => i.complete && i.naturalWidth)")
		check("the small pictures are there", shown and await page.locator("[data-stu-thumbs] img").count() == 3)
		await page.screenshot(path=f"{out}/canvas-product.png")
		await page.get_by_role("link", name="Ask for a quote").click()
		message = page.get_by_label("How can we help?")
		await message.wait_for()
		check("the enquiry names the product", (await message.input_value()).startswith("I'm interested in: Classic T-shirt"), await message.input_value())

		await page.goto(at("home"))
		await page.locator(".stu-mq-live").wait_for()
		pause = page.get_by_role("button", name="Pause").first
		check("the moving words can be paused", await pause.count() == 1)
		still = await browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce", storage_state=await ctx.storage_state())
		calm = await still.new_page()
		await calm.goto(at("home"))
		await calm.wait_for_timeout(600)
		check("they stand still for people who prefer less motion", await calm.locator(".stu-mq-live").count() == 0)
		plain = await browser.new_context(java_script_enabled=False, storage_state=await ctx.storage_state())
		noscript = await plain.new_page()
		await noscript.goto(at("product-detail"))
		check("without JavaScript every picture shows", await noscript.locator("[data-stu-pic]:visible").count() == 3 and await noscript.locator("[data-stu-thumbs]").is_hidden())
		for width in (390, 768, 1024):
			await page.set_viewport_size({"width": width, "height": 900})
			over = []
			for key in ("home", "products", "product-detail", "how-it-works", "contact"):
				await page.goto(at(key))
				if await wide(page) > 0:
					over.append(key)
			check(f"every page fits at {width} pixels", not over, over)
		check("no errors in the browser", not errors, errors)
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
