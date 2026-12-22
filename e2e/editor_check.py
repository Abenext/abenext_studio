"""Browser checks for the visual editor.

Usage: python e2e/editor_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py and a website. Works on a page it creates, and deletes it at the end.
"""

import argparse
import asyncio
import json
import os
import re
import sys

from playwright.async_api import async_playwright

DESIGNER = ("omar.designer@studio.test", "Studio#Dev2026")
CONTENT = ("ayesha.content@studio.test", "Studio#Dev2026")
ROUTE = "/editor-check-page"
results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


class Api:
	def __init__(self, ctx, base):
		self.ctx, self.base, self.csrf = ctx, base, ""

	async def login(self, who):
		r = await self.ctx.request.post(f"{self.base}/api/method/login", form={"usr": who[0], "pwd": who[1]})
		assert r.status == 200, "login failed"
		html = await (await self.ctx.request.get(f"{self.base}/studio")).text()
		m = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.csrf = m[1] if m else ""

	async def get(self, method, **params):
		r = await self.ctx.request.get(f"{self.base}/api/method/abenext_studio.api.{method}", params=params)
		return (await r.json()).get("message")

	async def post(self, method, **params):
		r = await self.ctx.request.post(
			f"{self.base}/api/method/abenext_studio.api.{method}",
			headers={"X-Frappe-CSRF-Token": self.csrf, "Content-Type": "application/json"},
			data=json.dumps(params),
		)
		body = await r.json()
		assert r.status == 200, body
		return body.get("message")


async def remove_page(api):
	for p in await api.get("pages.list_pages"):
		if p["route"] == ROUTE:
			await api.post("pages.delete_page", name=p["name"], base_rev=p["draft_rev"])


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1600, "height": 960})
		await ctx.grant_permissions(["clipboard-read", "clipboard-write"])
		api = Api(ctx, base)
		await api.login(DESIGNER)
		await remove_page(api)
		made = await api.post("pages.create_page", title="Editor check", route=ROUTE)
		name = made["name"]
		page = await ctx.new_page()
		errors = []
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		page.on("pageerror", lambda e: errors.append(str(e)))
		try:
			await run(page, ctx, browser, api, name, base, out)
		finally:
			await page.close()
			await api.login(DESIGNER)
			await remove_page(api)
		# the offline, invalid-setting and conflict steps make the browser log their failed requests
		expected = ("net::ERR", "Failed to load resource")
		check("no unexpected console errors", not [e for e in errors if not any(x in e for x in expected)], errors)
		await browser.close()


async def run(page, ctx, browser, api, name, base, out):
	saved = page.get_by_role("status").filter(has_text=re.compile(r"^\s*Saved\s*$"))
	canvas = page.frame_locator(".cv iframe")
	rows = page.locator(".sp-row")

	async def names():
		return [t.strip() for t in await page.locator(".sp-name").all_inner_texts()]

	async def server():
		return await api.get("pages.get_page", name=name)

	async def add(component_name):
		await page.click("text=Add section")
		await page.click(f"button[aria-label='Add {component_name}']")
		await page.wait_for_selector(".stu-dlg", state="detached")

	await page.goto(f"{base}/studio/pages")
	await page.click("a[aria-label='Edit Editor check in the visual editor']")
	await page.wait_for_selector(".sp h2:has-text('Editor check')")
	check("the editor opens from Pages", "/editor/" in page.url)
	await canvas.locator(".stu-ed-empty").wait_for()
	check("a page without content says what to do", True)
	# work on this page's own header and footer, so the website's shared ones aren't touched
	while await rows.count():
		await rows.first.click()
		await page.click("button[aria-label='Delete section']")
		await page.click(".stu-dlg__foot >> text=Delete section")
		await page.wait_for_selector(".stu-dlg", state="detached")

	for c in ("Hero", "Feature grid", "Text", "Site footer", "Site header"):
		await add(c)
	await canvas.locator("[data-stu-section]").nth(4).wait_for()
	got = await names()
	check("sections are added, with the header first and the footer last", got[0].startswith("Site header") and got[-1].startswith("Site footer") and len(got) == 5, got)
	await saved.wait_for(timeout=15000)
	check("changes save by themselves", [s["label"] for s in (await server())["sections"]] == got)

	# click the headline on the page, type, see it change without a reload
	await canvas.locator("body").evaluate("() => { window.keptAlive = true; }")
	await canvas.locator("h1").click()
	focused = await page.wait_for_function("document.activeElement && document.activeElement.closest('[data-ed-path]') && document.activeElement.closest('[data-ed-path]').dataset.edPath")
	check("clicking the headline opens its text", await focused.json_value() == "props.heading", await focused.json_value())
	await page.keyboard.press("Control+A")
	await page.keyboard.type("Fresh bread, baked before sunrise", delay=8)
	await canvas.locator("h1", has_text="Fresh bread, baked before sunrise").wait_for()
	check("the page updates while typing, without reloading", await canvas.locator("body").evaluate("() => window.keptAlive === true"))
	visible = await canvas.locator("h1").evaluate("e => getComputedStyle(e).opacity")
	check("updated text stays visible", visible == "1", visible)
	await page.screenshot(path=f"{out}/editor-desktop.png")

	# undo and redo
	await page.click("button[aria-label='Undo']")
	await canvas.locator("h1", has_text="Fresh bread").wait_for(state="detached")
	await page.keyboard.press("Control+Shift+Z")
	await canvas.locator("h1", has_text="Fresh bread").wait_for()
	check("undo and redo work", True)

	# layout, style and motion
	await page.click("#ed-tab-layout")
	await page.click("text=Image on the left")
	await canvas.locator(".stu-c-hero-split--v-image-left").wait_for()
	await page.click("#ed-tab-style")
	await page.locator(".ed-choice label", has_text="Dark").first.click()
	await canvas.locator(".stu-c-hero-split--s-surface-dark").wait_for()
	await page.click("#ed-tab-motion")
	await page.locator(".si-body select").first.select_option("none")
	await page.wait_for_function("document.querySelector('.si-body select').value === 'none'")
	check("layout, background and motion change on the page", True)
	await page.screenshot(path=f"{out}/editor-motion.png")

	# reorder with the keyboard, then by dragging
	before = await names()
	await rows.nth(1).focus()
	await page.keyboard.press("Alt+ArrowDown")
	after = await names()
	check("Alt + arrow moves a section and keeps the focus on it", after[1] == before[2] and after[2] == before[1] and await page.evaluate("document.activeElement.querySelector('.sp-name').innerText.trim()") == before[1], after)
	await page.locator(".sp-list li").nth(2).drag_to(page.locator(".sp-list li").nth(1), target_position={"x": 40, "y": 4})
	check("dragging moves it back", await names() == before, await names())
	await rows.nth(1).focus()
	await page.keyboard.press("Alt+ArrowUp")
	check("nothing moves above the header", await names() == before)

	# hide, duplicate, delete, undo
	await rows.nth(3).click()
	await page.click("button[aria-label='Duplicate']")
	check("duplicate adds a copy below", len(await names()) == 6 and (await names())[4].endswith("copy"), await names())
	await page.click("button[aria-label='Hide section']")
	await page.wait_for_function("document.querySelectorAll('.sp-list li.is-hidden').length === 1")
	await page.wait_for_timeout(700)
	check("a hidden section leaves the page but stays in the list", await canvas.locator("[data-stu-section]").count() == 5 and len(await names()) == 6)
	await page.click("button[aria-label='Delete section']")
	await page.click(".stu-dlg__foot >> text=Delete section")
	check("delete asks first, then removes", len(await names()) == 5)
	await page.keyboard.press("Control+Z")
	check("undo brings a deleted section back", len(await names()) == 6)
	await page.keyboard.press("Control+Shift+Z")

	# lists and links
	await rows.nth(2).click()
	await page.click("#ed-tab-content")
	lists = page.locator(".ed-list").first
	count = await lists.locator("ol > li").count()
	await lists.locator("> button:has-text('Add')").click()
	await page.keyboard.type("Wholesale orders")
	await canvas.locator("h3", has_text="Wholesale orders").wait_for()
	check("a list item is added and typed into", await lists.locator("ol > li").count() == count + 1)
	await canvas.locator("h3", has_text="Wholesale orders").click()
	await page.wait_for_timeout(300)
	check("clicking a list item on the page opens it", await page.evaluate("document.activeElement.value") == "Wholesale orders")

	# rich text
	await rows.nth(3).click()
	box = page.locator("[contenteditable=true]")
	await box.click()
	await page.keyboard.press("Control+A")
	await page.keyboard.type("We mill our own flour.")
	await page.keyboard.press("Control+A")
	await page.click("button[aria-label='Bold']")
	await canvas.locator("strong, b", has_text="We mill our own flour.").first.wait_for()
	check("formatted text works", True)

	# a wrong setting: named next to the field, page kept, then fixed
	await rows.nth(1).click()
	heading = page.locator("[data-ed-path='props.heading'] textarea")
	await heading.fill("")
	await page.locator("[data-ed-path='props.heading'] [role=alert]").wait_for()
	await page.locator(".ev-notice.is-bad").wait_for(timeout=12000)
	check("a missing headline is explained and isn't saved", "attention" in await page.locator(".ev-notice.is-bad").inner_text())
	check("the page keeps its last good state", await canvas.locator("h1").count() == 1)
	await page.screenshot(path=f"{out}/editor-problem.png")
	await heading.fill("Open every morning from six")
	await saved.wait_for(timeout=15000)
	check("fixing it saves again", "from six" in json.dumps(await server()))

	# offline
	await ctx.set_offline(True)
	await heading.fill("Written on a train")
	await page.get_by_role("status").filter(has_text="Offline").wait_for(timeout=15000)
	check("losing the connection is shown", True)
	await ctx.set_offline(False)
	await saved.wait_for(timeout=20000)
	check("the change is saved when the connection returns", "Written on a train" in json.dumps(await server()))

	# screen sizes: the page inside has the real width
	for label, width in (("Phone, 390 pixels", 390), ("Tablet, upright, 768 pixels", 768), ("Desktop, 1440 pixels", 1440)):
		await page.click(f"button[aria-label='{label}']")
		await page.wait_for_timeout(250)
		inner = await canvas.locator("html").evaluate("e => e.ownerDocument.defaultView.innerWidth")
		check(f"{label.split(',')[0]} preview is really {width} px wide", inner == width, inner)
		if width == 390:
			await page.screenshot(path=f"{out}/editor-phone-size.png")

	# someone else saves first
	other = await browser.new_context()
	them = Api(other, base)
	await them.login(CONTENT)
	theirs = await them.get("pages.get_page", name=name)
	next(s for s in theirs["sections"] if s["component"] == "hero.split")["props"]["lead"] = "Changed by Ayesha"
	await them.post("pages.save_page", name=name, base_rev=theirs["draft_rev"], changes={"sections": theirs["sections"]})
	await heading.fill("My own headline")
	notice = page.locator(".ev-notice.is-bad")
	await notice.filter(has_text="Ayesha").wait_for(timeout=15000)
	await page.get_by_role("button", name="Compare").click()
	await page.locator(".ev-diff li").first.wait_for()
	check("a conflict names the person and what differs", "content" in await page.locator(".ev-diff").inner_text(), await page.locator(".ev-diff").inner_text())
	await page.screenshot(path=f"{out}/editor-conflict.png")
	await page.get_by_role("button", name="Copy my changes").click()
	await page.locator("text=Copied").wait_for()
	check("my words can be copied", "My own headline" in await page.evaluate("navigator.clipboard.readText()"))
	check("nothing of theirs was overwritten", "Changed by Ayesha" in json.dumps(await server()))
	await page.get_by_role("button", name="Open the newer version").click()
	await page.locator(".ev-notice.is-bad").wait_for(state="detached")
	await canvas.locator("text=Changed by Ayesha").wait_for()
	check("their version opens", await saved.count() == 1)

	# leaving with something that can't be saved, then coming back
	await rows.nth(1).click()
	await page.locator("[data-ed-path='props.lead'] textarea").fill("Kept for later")
	await heading.fill("")
	await page.click("a[aria-label='Back to Pages']")
	await page.locator(".stu-dlg:has-text(\"aren't saved\")").wait_for()
	await page.click(".stu-dlg__foot >> text=Leave")
	await page.wait_for_url("**/studio/pages")
	await page.goto(f"{base}/studio/editor/{name}")
	await page.click("text=Bring them back")
	await canvas.locator("text=Changed by Ayesha").wait_for()
	await rows.nth(1).click()
	check("unsaved changes are offered again", await page.locator("[data-ed-path='props.lead'] textarea").input_value() == "Kept for later")
	await page.locator("[data-ed-path='props.heading'] textarea").fill("Back again")
	await saved.wait_for(timeout=15000)

	# a phone: content only, panels from below
	await page.set_viewport_size({"width": 390, "height": 844})
	await page.reload()
	await canvas.locator("h1").wait_for()
	await canvas.locator("h1").click()
	await page.locator("[data-ed-path='props.heading'] textarea").wait_for()
	wide = await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
	check("on a phone, text can be edited and layout can't", wide and await page.locator("[role=tab]").count() == 0)
	await page.screenshot(path=f"{out}/editor-on-phone.png")

	# a content editor
	c2 = await browser.new_context(viewport={"width": 1440, "height": 900})
	api2 = Api(c2, base)
	await api2.login(CONTENT)
	p2 = await c2.new_page()
	await p2.goto(f"{base}/studio/editor/{name}")
	await p2.locator(".sp-row").nth(1).click()
	await p2.locator("[data-ed-path='props.heading'] textarea").fill("Words by the content editor")
	await p2.get_by_role("status").filter(has_text=re.compile(r"^\s*Saved\s*$")).wait_for(timeout=15000)
	await p2.wait_for_timeout(2500)
	await p2.get_by_role("status").filter(has_text=re.compile(r"^\s*Saved\s*$")).wait_for(timeout=15000)
	check("a content editor changes words but gets no design tools", "content editor" in json.dumps(await server()) and await p2.locator("text=Add section").count() == 0 and await p2.locator("text=Designer").count() == 0)
	await p2.screenshot(path=f"{out}/editor-content-role.png")
	await c2.close()
	await other.close()


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome", default=os.environ.get("STUDIO_CHROME", "/usr/bin/google-chrome"))
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	asyncio.run(main(a.base.rstrip("/"), a.chrome if os.path.exists(a.chrome) else None, a.out))
	print(f"{sum(results)}/{len(results)} passed")
	sys.exit(0 if all(results) else 1)
