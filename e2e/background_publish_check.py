"""Browser checks for publishing a large website in the background.

Usage: python e2e/background_publish_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py, a running `bench worker`, and a website large enough to go to the background:
more than 60 pages, or fewer with `studio_background_pages` in the site's config. It publishes the website twice.
Use one of 1,000 pages or more to see every step; on a small one, stopping may come too late.
"""

import argparse
import asyncio
import os
import re
import sys
import time

from playwright.async_api import async_playwright
from settings_history_check import check, person, results

ADMIN = ("sana.admin@studio.test", "Studio#Dev2026")


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		_ctx, api, page, errors = await person(browser, base, ADMIN)
		before = (await api.get("publish.get_status"))["live"]
		await page.goto(f"{base}/studio/publish")
		await page.get_by_label("Note (optional)").fill("Background check")
		start = time.monotonic()
		await page.get_by_role("button", name="Publish now").click()
		bar = page.get_by_role("progressbar", name="Publishing")
		await bar.wait_for()
		check("the screen is free again at once", time.monotonic() - start < 5, time.monotonic() - start)
		await page.get_by_text(re.compile(r"Building publication #\d+: [1-9]\d*%")).wait_for(timeout=120000)
		first = int(await bar.get_attribute("aria-valuenow"))
		await page.screenshot(path=f"{out}/background-progress.png")
		await page.wait_for_timeout(4000)
		check("the bar moves", int(await bar.get_attribute("aria-valuenow") or 0) > first)
		check("the live website is still the earlier one", (await api.get("publish.get_status"))["live"] == before)

		await page.goto(f"{base}/studio/pages")
		await page.goto(f"{base}/studio/publish")
		await bar.wait_for()
		check("coming back shows the progress again", True)
		other = await browser.new_context(viewport={"width": 390, "height": 844}, storage_state=await page.context.storage_state())
		phone = await other.new_page()
		await phone.goto(f"{base}/studio/publish")
		await phone.get_by_role("progressbar", name="Publishing").wait_for()
		check("it fits on a phone", await phone.evaluate("document.documentElement.scrollWidth <= innerWidth"))
		await phone.get_by_role("progressbar").scroll_into_view_if_needed()
		await phone.screenshot(path=f"{out}/background-phone.png")
		await other.close()

		await page.get_by_role("button", name="Stop", exact=True).click()
		await page.get_by_text(re.compile("Stopped by Sana.*hasn't changed")).first.wait_for(timeout=20000)
		check("stopping keeps the live website", (await api.get("publish.get_status"))["live"] == before)
		check("and it can be published again", await page.get_by_role("button", name="Publish now").is_enabled())
		await page.get_by_role("button", name="Publish now").click()
		await bar.wait_for()
		await page.get_by_text(re.compile(r"Publication #\d+ is live with \d+ pages")).wait_for(timeout=300000)
		await page.screenshot(path=f"{out}/background-live.png")
		status = await api.get("publish.get_status")
		check("the second one goes live by itself", status["live"]["seq"] > (before["seq"] if before else 0) and not status["running"])
		check("no errors in the browser", not errors, errors[:3])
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
