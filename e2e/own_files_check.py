"""Browser checks for SVG pictures and a business's own fonts, from the upload to a visitor's browser.

Usage: python e2e/own_files_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py, a published website, and fonttools[woff]. It publishes the website with a
test logo, icon and font, then puts the earlier branding and publication back and deletes the test files.
"""

import argparse
import asyncio
import io
import os
import re
import sys

from editor_check import DESIGNER, Api
from fontTools.ttLib import TTFont
from playwright.async_api import async_playwright
from publish_check import api, csrf, login
from settings_history_check import check, results

ADMIN = ("sana.admin@studio.test", "Studio#Dev2026")
FONTS = os.path.join(os.path.dirname(__file__), "..", "abenext_studio", "public", "fonts", "site")
LOGO = b"""<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 60" onload="window.hacked=1">
<script>window.hacked = 1; document.title = "hacked"</script><style>@import "https://evil.example/x.css"; .m{fill:#0f766e}</style>
<image href="https://evil.example/track.png" width="9" height="9"/><circle class="m" cx="30" cy="30" r="26"/>
<path fill="#fff" d="M18 34c6-14 18-14 24 0-6 8-18 8-24 0z"/><path fill="#0f172a" d="M76 16h10v28H76zM96 16h28v9h-18v3h16v8h-16v8H96zM134 16h10v19h18v9h-28zM172 16h28v9h-9v19h-10V25h-9z"/></svg>"""


def brand_font(name: str) -> bytes:
	"""A library font under another name, as if the business had its own."""
	file = next(f for f in sorted(os.listdir(FONTS)) if f.startswith("playfair-display-latin-") and "ext" not in f)
	font = TTFont(os.path.join(FONTS, file))
	for record in font["name"].names:
		if record.nameID in (1, 4, 16):
			record.string = name
	font.flavor = None
	out = io.BytesIO()
	font.save(out)
	return out.getvalue()


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1440, "height": 940})
		design = Api(ctx, base)
		await design.login(DESIGNER)
		start = await design.get("branding.get_branding")
		page = await ctx.new_page()
		errors = []
		page.on("pageerror", lambda e: errors.append(str(e)))
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		admin = await browser.new_context()
		await login(admin, base, ADMIN)
		token = await csrf(await admin.new_page(), base)
		pub = "abenext_studio.api.publish."

		async def live():
			row = (await api(admin, base, pub + "get_status"))[1]["message"].get("live")
			return row["name"] if row else None

		before = await live()
		made = []
		try:
			await page.goto(f"{base}/studio/media")
			picker = page.locator("input[type=file]").first
			await picker.set_input_files({"name": "test-logo.svg", "mimeType": "image/svg+xml", "buffer": LOGO})
			await page.get_by_text("1 image added").wait_for()
			tile = page.get_by_role("button", name=re.compile("test logo, SVG"))
			check("an SVG is in the media library", await tile.is_visible())
			check("the drawing keeps its colours", ".m{fill:#0f766e}" in await (await ctx.request.get(base + await tile.locator("img").get_attribute("src"))).text())
			check("its picture is drawn", await tile.locator("img").evaluate("async e => { await e.decode(); return e.naturalWidth > 0 }"))
			await picker.set_input_files({"name": "words.svg", "mimeType": "image/svg+xml", "buffer": b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 90 30'><text y='20'>Oasis</text></svg>"})
			await page.get_by_text("convert the text to outlines").wait_for()
			check("text that isn't outlined is explained", True)
			await picker.set_input_files({"name": "empty.svg", "mimeType": "image/svg+xml", "buffer": b"<svg xmlns='http://www.w3.org/2000/svg'><script>1</script></svg>"})
			await page.get_by_text("has no drawing").wait_for()
			check("an SVG without a drawing is refused with the reason", True)
			assets = (await design.get("media.list_assets"))["assets"]
			made = [a["name"] for a in assets if a["original_name"] in ("test-logo.svg", "words.svg")]
			logo = next(a for a in assets if a["original_name"] == "test-logo.svg")
			await design.post("media.update_asset", name=logo["name"], changes={"alt": "Test logo"})

			await page.goto(f"{base}/studio/branding")
			await page.get_by_role("button", name="Add a font").click()
			dialog = page.get_by_role("dialog")
			await dialog.locator("input[type=file]").set_input_files([{"name": "Oasis.ttf", "mimeType": "font/ttf", "buffer": brand_font("Oasis Brand")}, {"name": "notes.ttf", "mimeType": "font/ttf", "buffer": b"not a font"}])
			add = dialog.get_by_role("button", name="Add font")
			check("the licence has to be confirmed first", await add.is_disabled())
			await dialog.get_by_role("checkbox").check()
			await add.click()
			await dialog.get_by_text("This isn't a font file").wait_for()
			check("a wrong file is named with the reason, the good one is added", await page.get_by_text("Oasis Brand added").count() == 1)
			await page.screenshot(path=f"{out}/own-font-dialog.png")
			await dialog.get_by_role("button", name="Close").last.click()
			for label in ("Headings",):
				await page.get_by_label(label, exact=True).select_option(label="Oasis Brand (your font)")
			await page.get_by_role("button", name=re.compile("(Replace|Choose): Logo$")).click()
			await page.get_by_role("dialog").get_by_role("button", name=re.compile("test logo")).click()
			await page.get_by_role("button", name=re.compile("(Replace|Choose): Browser icon$")).click()
			await page.get_by_role("dialog").get_by_role("button", name=re.compile("test logo")).click()
			check("the icon's limit on phones is explained", await page.get_by_text("Your browser icon is an SVG").is_visible())
			await page.wait_for_timeout(1200)
			await page.evaluate("document.fonts.ready")
			check("Branding shows the font", await page.evaluate("[...document.fonts].some(f => f.family.includes('Oasis Brand') && f.status === 'loaded')"))
			await page.get_by_text("Your own fonts").scroll_into_view_if_needed()
			await page.screenshot(path=f"{out}/own-font-branding.png")
			await page.get_by_role("button", name="Save branding").click()
			await page.get_by_text("Saved. The live website").wait_for()
			await page.reload()
			check("a font in use can't be removed", await page.get_by_role("button", name="Remove Oasis Brand").is_disabled())

			code, body = await api(admin, base, pub + "publish", "POST", token, note="Own files check")
			check("the website is published", code == 200, body)
			for _ in range(240):
				if await live() != before:
					break
				await asyncio.sleep(1)
			await asyncio.sleep(1)
			guest = await (await browser.new_context(viewport={"width": 1440, "height": 900})).new_page()
			calls = []
			guest.on("request", lambda r: calls.append(r.url))
			home = (await guest.context.request.get(base + "/abenext-home")).ok
			await guest.goto(base + ("/abenext-home" if home else "/"))
			await guest.evaluate("document.fonts.ready")
			check("a visitor's headings use the font", await guest.evaluate("getComputedStyle(document.querySelector('h1')).fontFamily.includes('Oasis Brand') && [...document.fonts].some(f => f.family.includes('Oasis Brand') && f.status === 'loaded')"))
			check("everything comes from the website itself", all(u.startswith((base, "data:")) for u in calls), calls)
			await guest.screenshot(path=f"{out}/own-files-visitor.png")
			icon = await guest.locator("link[rel=icon]").get_attribute("href")
			check("the browser icon is the SVG", icon.endswith(".svg"), icon)
			text = await (await guest.context.request.get(base + icon)).text()
			check("the public file has nothing that runs", not re.search("script|onload|import|evil", text), text[:300])
			await guest.set_content(f"<!doctype html><title>safe</title><div>{text}</div>")
			check("even inside a page it does nothing", await guest.evaluate("window.hacked === undefined && document.title === 'safe'"))
			check("no errors in the browser", not errors, errors)
		finally:
			now = await design.get("branding.get_branding")
			await design.post("branding.save_branding", website_rev=now["website_rev"], identity=start["identity"], theme_rev=now["theme"]["draft_rev"], tokens=start["theme"]["tokens"])
			current = await live()
			if before and current != before:
				code, body = await api(admin, base, pub + "rollback", "POST", token, publication=before, base_live=current)
				check("the earlier publication is live again", code == 200, body)
			for f in now["own_fonts"]:
				if f["name"] == "Oasis Brand":
					left = await design.post("branding.delete_font", name=f["id"])
					check("the font can be removed afterwards", True, left)
			for name in made:
				try:
					await design.post("media.delete_asset", name=name)
				except Exception:
					await design.post("media.archive_asset", name=name)  # the publication just rolled back still has it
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
