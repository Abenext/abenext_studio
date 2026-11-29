"""Browser checks for Milestone 1.2: Overview with real data, Pages list, create, edit, conflicts and role locks.

Usage:
    python e2e/pages_check.py --base http://studio.localhost:8000 [--chrome /usr/bin/google-chrome] [--out e2e/output]

Needs a Studio website on the site (create one as Administrator: abenext_studio.api.website.create_website)
and the users from e2e/seed_users.py.
"""

import argparse
import asyncio
import os
import sys
import time

from playwright.async_api import async_playwright

ADMIN = ("Administrator", "admin")
CONTENT = ("ayesha.content@studio.test", "Studio#Dev2026")
DESIGNER = ("omar.designer@studio.test", "Studio#Dev2026")
results = []


def check(name, ok, detail=""):
	results.append((name, bool(ok)))
	print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))


async def login(ctx, base, who):
	r = await ctx.request.post(f"{base}/api/method/login", form={"usr": who[0], "pwd": who[1]})
	return r.status == 200


async def api(ctx, base, method, http="GET", **kw):
	url = f"{base}/api/method/{method}"
	if http == "GET":
		r = await ctx.request.get(url, params=kw)
	else:
		r = await ctx.request.post(url, data=kw, headers={"X-Frappe-CSRF-Token": "x"})
	return r.status, await r.json()


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))

		# Overview with a real website
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		errors = []
		page.on("pageerror", lambda e: errors.append(str(e)))
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		await page.goto(f"{base}/studio")
		await page.wait_for_selector(".ov-site", timeout=10000)
		await page.wait_for_timeout(700)
		await page.screenshot(path=f"{out}/m12-overview.png", full_page=True)
		check("overview shows the real website card", await page.is_visible(".ov-site__head h2"))
		check("overview shows the launch checklist", await page.is_visible("text=Launch checklist"))

		# Pages list and new page dialog (designer-capable admin)
		await page.goto(f"{base}/studio/pages")
		await page.wait_for_selector(".pg-row")
		await page.wait_for_timeout(400)
		await page.screenshot(path=f"{out}/m12-pages.png", full_page=True)
		rows_before = await page.locator(".pg-row").count()
		check("pages list shows pages", rows_before >= 1)
		await page.click("text=New page")
		await page.wait_for_selector("role=dialog")
		await page.wait_for_timeout(300)
		focused_in_dialog = await page.evaluate("!!document.activeElement.closest('[role=dialog]')")
		check("new page dialog takes focus", focused_in_dialog)
		await page.fill("role=dialog >> input >> nth=0", "Login")
		await page.fill("role=dialog >> input >> nth=1", "/login")
		await page.wait_for_timeout(700)
		check("reserved route is flagged while typing", await page.is_visible("text=belongs to frappe"))
		title = f"Our story {int(time.time()) % 100000}"
		await page.fill("role=dialog >> input >> nth=0", title)
		await page.fill("role=dialog >> input >> nth=1", "")
		await page.fill("role=dialog >> input >> nth=1", f"/our-story-{int(time.time()) % 100000}")
		await page.wait_for_timeout(700)
		await page.screenshot(path=f"{out}/m12-new-page.png")
		await page.click("role=dialog >> text=Create page")
		await page.wait_for_selector(".pg-notice")
		check("creating a page adds it to the list", await page.locator(".pg-row").count() == rows_before + 1)
		await page.keyboard.press("Tab")
		check("no console errors (admin)", not errors, "; ".join(errors[:3]))
		await ctx.close()

		# Content editor: locked fields, then a real conflict with a designer
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, CONTENT)
		page = await ctx.new_page()
		await page.goto(f"{base}/studio/pages")
		await page.wait_for_selector(".pg-row")
		check("content editor has no New page button", not await page.is_visible("text=New page"))
		await page.locator(".pg-row", has_text=title).click()
		await page.wait_for_selector(".stu-dlg--drawer >> text=Search engines")
		await page.wait_for_timeout(400)
		locked = await page.locator(".stu-dlg--drawer .stu-field__lock").count()
		check("route and status are locked for content editors", locked >= 2, str(locked))
		await page.screenshot(path=f"{out}/m12-drawer-content-editor.png")

		# The designer saves the same page from another browser first
		dctx = await browser.new_context()
		await login(dctx, base, DESIGNER)
		_s, pages = await api(dctx, base, "abenext_studio.api.pages.list_pages")
		target = next(x for x in pages["message"] if x["title"] == title)
		status, _r = await api(
			dctx, base, "abenext_studio.api.pages.save_page", http="POST",
			name=target["name"], base_rev=target["draft_rev"], changes='{"seo_title": "Saved by the designer"}',
		)  # fmt: skip
		check("designer saves first", status == 200, str(status))
		await dctx.close()

		await page.fill(".stu-dlg--drawer input >> nth=0", title + " (edited)")
		await page.click(".stu-dlg--drawer >> text=Save changes")
		await page.wait_for_selector(".pg-conflict", timeout=8000)
		await page.wait_for_timeout(300)
		await page.screenshot(path=f"{out}/m12-conflict.png")
		check(
			"stale save shows the conflict banner, nothing overwritten",
			await page.is_visible("text=saved a newer version"),
		)
		await page.click("text=Reload latest")
		await page.wait_for_timeout(300)
		seo = await page.get_by_label("SEO title").input_value()
		check("reload latest shows the designer's version", seo == "Saved by the designer", seo)
		focus_ok = await page.evaluate("!!document.activeElement.closest('.stu-dlg--drawer')")
		check("focus stays in the drawer after reloading", focus_ok)
		await page.keyboard.press("Escape")
		await page.wait_for_timeout(400)
		check("Escape closes the drawer", not await page.is_visible(".stu-dlg--drawer"))
		await ctx.close()

		# Phone: drawer keeps focus inside the navigation (K1)
		ctx = await browser.new_context(viewport={"width": 390, "height": 844})
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		await page.goto(f"{base}/studio/pages")
		await page.wait_for_selector(".pg-row")
		await page.wait_for_timeout(400)
		await page.screenshot(path=f"{out}/m12-pages-phone.png", full_page=True)
		await page.click(".stu-top__menu")
		await page.wait_for_timeout(400)
		inside = True
		for _i in range(25):
			await page.keyboard.press("Tab")
			inside = inside and await page.evaluate("!!document.activeElement.closest('#studio-nav')")
		check("phone navigation keeps keyboard focus inside the drawer", inside)
		await ctx.close()

		await browser.close()
	failed = [r for r in results if not r[1]]
	print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
	return 1 if failed else 0


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome", default=None)
	ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "output"))
	a = ap.parse_args()
	sys.exit(asyncio.run(main(a.base, a.chrome, a.out)))
