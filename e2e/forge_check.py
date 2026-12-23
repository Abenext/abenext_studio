"""Browser checks for the Forge template, in its preview: capabilities table, close-up and every width.

Usage: python e2e/forge_check.py --base http://studio.localhost:8000 [--out e2e/output]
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
		_ctx, _api, page, errors = await person(browser, base, ADMIN)
		at = lambda key: f"{base}/studio-preview/template/forge?page={key}"  # noqa: E731
		await page.goto(at("home"))
		table = page.get_by_role("table", name="What our shop can do")
		check("assistive technology finds a table with its name", await table.get_by_role("row").count() == 5 and await table.get_by_role("rowheader").count() == 4)
		point = page.locator("[data-stu-point]").nth(1)
		await point.scroll_into_view_if_needed()
		await page.wait_for_timeout(900)
		await point.hover()
		marks = page.locator("[data-stu-mark]")
		on = await marks.evaluate_all("m => m.map(x => x.classList.contains('is-on'))")
		check("pointing at an explanation lights up its number", on == [False, True, False, False], on)
		box, picture = await marks.nth(0).bounding_box(), await page.locator(".stu-c-showcase-close-up__img").bounding_box()
		x = (box["x"] + box["width"] / 2 - picture["x"]) / picture["width"]
		check("numbers sit on the picture where they belong", abs(x - 0.5) < 0.01, x)
		await page.locator(".stu-c-showcase-close-up__grid").screenshot(path=f"{out}/forge-close-up.png")
		await page.get_by_role("link", name="Pipe flange").first.click()
		await page.get_by_role("link", name="Request a quote").last.click()
		message = page.get_by_label("How can we help?")
		await message.wait_for()
		check("a quote request names the part", "Pipe flange" in await message.input_value())
		await page.set_viewport_size({"width": 390, "height": 844})
		await page.goto(at("capabilities"))
		label = page.locator(".stu-c-content-capabilities__label").first
		check("on phones each row is a card with its labels", await label.is_visible() and await page.get_by_role("table").first.get_by_role("rowheader").count() == 4)
		for width in (320, 390, 768, 1024, 1920):
			await page.set_viewport_size({"width": width, "height": 900})
			over = []
			for key in ("home", "products", "product-detail", "capabilities", "contact"):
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
