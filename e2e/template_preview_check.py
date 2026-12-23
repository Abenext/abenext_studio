"""Browser checks for previewing a template before installing it.

Usage: python e2e/template_preview_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py. Changes nothing on the site.
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright

CONTENT = ("ayesha.content@studio.test", "Studio#Dev2026")
results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:300]}" if detail and not ok else ""))


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		r = await ctx.request.post(f"{base}/api/method/login", form={"usr": CONTENT[0], "pwd": CONTENT[1]})
		assert r.status == 200, "login failed"
		page = await ctx.new_page()
		errors = []
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		await page.goto(f"{base}/studio/templates")
		await page.wait_for_selector(".tp-card")
		await page.screenshot(path=f"{out}/templates.png")
		await page.click("button[aria-label='Preview Elevate']")
		frame = page.frame_locator(".tv-stage iframe")
		await frame.locator("h1").first.wait_for()
		await page.wait_for_timeout(1500)
		await page.screenshot(path=f"{out}/template-desktop.png")
		check("the preview shows the template's home page", await frame.locator("[data-stu-section]").count() >= 8)

		await page.select_option(".tv-page select", "work")
		await frame.locator("h1", has_text="Projects, step by step").wait_for()
		await page.wait_for_function("document.querySelector('.tv-stage').getAttribute('aria-busy') === 'false'")
		link = frame.locator("main a[href*='record=']").first
		await link.scroll_into_view_if_needed()
		await link.click()
		await page.wait_for_function("document.querySelector('.tv-page select').value === 'work-detail'", timeout=10000)
		check("a link inside the template works and the page picker follows", True)

		await page.click(".tv-sizes >> text=Phone")
		await page.select_option(".tv-page select", "home")
		await page.wait_for_timeout(1500)
		width = await page.evaluate("document.querySelector('.tv-stage iframe').clientWidth")
		inner = next(f for f in page.frames if "/studio-preview/template/" in f.url)
		overflow = await inner.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
		check("the phone size is a real phone layout", width == 390 and overflow <= 0, f"{width} overflow {overflow}")
		await page.screenshot(path=f"{out}/template-phone-size.png")

		await page.keyboard.press("Escape")
		await page.wait_for_selector(".tv-stage", state="detached")
		check("Escape closes the preview", True)
		await page.click("button[aria-label='Preview Elevate']")
		await page.click(".stu-dlg__foot >> text=Review template")
		await page.wait_for_selector("text=What it uses")
		check("review follows from the preview", await page.locator(".tv-stage").count() == 0)

		await page.set_viewport_size({"width": 390, "height": 844})
		await page.goto(f"{base}/studio/templates")
		await page.click("button[aria-label='Preview Elevate']")
		await page.frame_locator(".tv-stage iframe").locator("h1").first.wait_for()
		await page.wait_for_timeout(800)
		box = await page.locator(".stu-dlg__panel").bounding_box()
		check("the preview window fits a phone", box["x"] >= 0 and box["x"] + box["width"] <= 390, box)
		await page.screenshot(path=f"{out}/template-on-phone.png")

		guest = await browser.new_context()
		r = await guest.request.get(f"{base}/studio-preview/template/elevate")
		check("visitors can't open a preview", r.status == 404, r.status)
		check("no console errors", not errors, "; ".join(errors[:3]))
		await browser.close()
	print(f"{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome", default="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	sys.exit(asyncio.run(main(a.base.rstrip("/"), a.chrome, a.out)))
