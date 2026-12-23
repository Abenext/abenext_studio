"""Browser checks for the shared header and footer and the menu editor.

Usage: python e2e/menus_blocks_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py and a website created from a template (its header is shared). Changes the
header's button and the header menu, puts both back, and works on a page that it deletes at the end.
"""

import argparse
import asyncio
import json
import os
import re
import sys

from editor_check import CONTENT, DESIGNER, Api
from playwright.async_api import async_playwright

ROUTE = "/shared-check-page"
results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


async def clean(api):
	for p in await api.get("pages.list_pages"):
		if p["route"] == ROUTE:
			await api.post("pages.delete_page", name=p["name"], base_rev=p["draft_rev"])


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1500, "height": 940})
		api = Api(ctx, base)
		await api.login(DESIGNER)
		await clean(api)
		header = next(b for b in await api.get("blocks.list_blocks") if b["area"] == "Header")
		menu = next(m for m in await api.get("menus.list_menus") if m["location"] == "Header")
		page = await ctx.new_page()
		errors = []
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		page.on("pageerror", lambda e: errors.append(str(e)))
		try:
			await blocks(page, api, header, base, out)
			await menus(page, api, menu, base, out)
			ctx2 = await browser.new_context()
			api2 = Api(ctx2, base)
			await api2.login(CONTENT)
			p2 = await ctx2.new_page()
			await p2.goto(f"{base}/studio/menus")
			await p2.wait_for_timeout(1500)
			check("a content editor can't change menus", await p2.locator("text=Add item").count() == 0)
		finally:
			now = next(b for b in await api.get("blocks.list_blocks") if b["area"] == "Header")
			await api.post("blocks.save_block", name=now["name"], base_rev=now["draft_rev"], values=header["values"])
			m = next(m for m in await api.get("menus.list_menus") if m["name"] == menu["name"])
			await api.post("menus.save_menu", name=m["name"], base_rev=m["draft_rev"], items=menu["items"])
			await clean(api)
		check("no console errors", not errors, errors)
		await browser.close()


async def blocks(page, api, header, base, out):
	made = await api.post("pages.create_page", title="Shared check", route=ROUTE)
	check("a new page starts with the shared header and footer", len(made["sections"]) == 2 and all(s["block"] for s in made["sections"]))
	canvas = page.frame_locator(".cv iframe")
	saved = page.get_by_role("status").filter(has_text=re.compile(r"^\s*Saved\s*$"))
	await page.goto(f"{base}/studio/editor/{made['name']}")
	await canvas.locator("[data-stu-section]").first.wait_for()
	await page.locator(".sp-row").first.click()
	note = page.locator(".si-shared")
	check("the header says it's shared, and by how many pages", f"all {header['pages'] + 1} pages" in await note.inner_text(), await note.inner_text())
	label = page.locator("[data-ed-path='props.cta.label'] input")
	await label.fill("Visit the bakery")
	await canvas.locator("header a, .stu-btn", has_text="Visit the bakery").first.wait_for()
	await page.screenshot(path=f"{out}/shared-header.png")
	await saved.wait_for(timeout=15000)
	home = next(p for p in await api.get("pages.list_pages") if p["is_home"])
	check("one edit changes every page", "Visit the bakery" in json.dumps((await api.get("pages.get_page", name=home["name"]))["sections"][0]))
	check("the page itself wasn't touched", (await api.get("pages.get_page", name=made["name"]))["draft_rev"] == made["draft_rev"])
	await page.get_by_role("button", name="Make a separate header for this page").click()
	await label.fill("Only here")
	await canvas.locator("text=Only here").first.wait_for()
	await saved.wait_for(timeout=15000)
	b = next(b for b in await api.get("blocks.list_blocks") if b["area"] == "Header")
	own = (await api.get("pages.get_page", name=made["name"]))["sections"][0]
	check("a page can have its own header", not own["block"] and "Only here" in json.dumps(own["props"]) and "Only here" not in json.dumps(b["values"]))
	await page.get_by_role("button", name="Use the shared header").click()
	await canvas.locator("text=Visit the bakery").first.wait_for()
	await saved.wait_for(timeout=15000)
	check("and go back to the shared one", (await api.get("pages.get_page", name=made["name"]))["sections"][0]["block"] == b["name"])
	await page.keyboard.press("Control+Z")
	await canvas.locator("text=Only here").first.wait_for()
	check("undo works across the two", True)
	await page.keyboard.press("Control+Shift+Z")
	await saved.wait_for(timeout=15000)


async def menus(page, api, menu, base, out):
	async def server():
		return next(m for m in await api.get("menus.list_menus") if m["name"] == menu["name"])

	await page.goto(f"{base}/studio/menus")
	await page.locator(".mn-list").wait_for()
	await page.get_by_role("button", name="Add item", exact=True).click()
	await page.get_by_role("button", name="Save menu").click()
	check("an unfinished item is explained", "name" in await page.locator(".mn-form [role=alert]").inner_text())
	form = page.locator(".mn-form")
	await form.get_by_label("Name").fill("Bakery")
	await form.get_by_label("Opens", exact=True).select_option(label="Nothing: it only names a group")
	await page.get_by_role("button", name="Add an item under Bakery").click()
	await form.get_by_label("Name").fill("Our breads")
	await form.locator("select").nth(1).select_option(index=1)
	await page.screenshot(path=f"{out}/menus.png")
	await page.get_by_role("button", name="Save menu").click()
	await page.locator("text=The live website shows it after you publish").wait_for()
	items = (await server())["items"]
	group = next(i for i in items if i["label"] == "Bakery")
	check("a group with a sub-item is saved", next(i for i in items if i["label"] == "Our breads")["parent_item_id"] == group["item_id"])
	check("the other items are unchanged", [i["label"] for i in items][: len(menu["items"])] == [i["label"] for i in menu["items"]])
	await page.locator(".mn-item", has_text="Our breads").focus()
	await page.keyboard.press("Alt+ArrowLeft")
	check("Alt + arrow moves it to the main level", await page.locator(".mn-list > li > .mn-row", has_text="Our breads").count() == 1)
	await page.click("a:has-text('Pages') >> nth=0")
	await page.locator(".stu-dlg", has_text="Save your changes").wait_for()
	await page.click(".stu-dlg__foot >> text=Don't save")
	await page.wait_for_url("**/studio/pages")
	check("leaving asks about unsaved changes", True)
	home = next(p for p in await api.get("pages.list_pages") if p["is_home"])
	link = await api.get("pages.get_preview_link", name=home["name"])
	await page.goto(base + link["url"])
	check("the preview shows the new menu", await page.locator("header", has_text="Bakery").count() >= 1)


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome", default=os.environ.get("STUDIO_CHROME", "/usr/bin/google-chrome"))
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	asyncio.run(main(a.base.rstrip("/"), a.chrome if os.path.exists(a.chrome) else None, a.out))
	print(f"{sum(results)}/{len(results)} passed")
	sys.exit(0 if all(results) else 1)
