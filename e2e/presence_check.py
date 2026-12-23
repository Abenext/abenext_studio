"""Browser checks with two people at once: who else is editing, taking over their saves, and leaving.

Usage: python e2e/presence_check.py --base http://studio.localhost:8000 [--out e2e/output]
Needs the users from e2e/seed_users.py. Works on a page of its own and deletes it afterwards.
"""

import argparse
import asyncio
import os
import re
import sys

from editor_check import CONTENT, DESIGNER, Api
from playwright.async_api import async_playwright
from settings_history_check import check, results

ROUTE = "/presence-check"
THERE = re.compile("Ayesha.* (is also editing|is in this section)")


async def someone(browser, base, who, width=1440):
	ctx = await browser.new_context(viewport={"width": width, "height": 900})
	api = Api(ctx, base)
	await api.login(who)
	page = await ctx.new_page()
	errors = []
	page.on("pageerror", lambda e: errors.append(str(e)))
	return api, page, errors


async def clean(api):
	for p in await api.get("pages.list_pages"):
		if p["route"] == ROUTE:
			await api.post("pages.delete_page", name=p["name"], base_rev=p["draft_rev"])


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
		omar, a, e1 = await someone(browser, base, DESIGNER)
		ayesha, b, e2 = await someone(browser, base, CONTENT)
		await clean(omar)
		try:
			made = await omar.post("pages.create_page", title="Presence check", route=ROUTE)
			text = lambda t: {"component": "content.rich-text", "props": {"heading": t}}
			made = await omar.post("pages.save_page", name=made["name"], base_rev=made["draft_rev"], changes={"sections": [text("First part"), text("Second part")]})
			first, second = (s["section_id"] for s in made["sections"])
			url = f"{base}/studio/editor/{made['name']}"
			await a.goto(url)
			await a.locator(f'[data-id="{first}"]').click()
			await a.wait_for_timeout(1500)

			await b.goto(f"{base}/studio/pages")
			row = b.locator("tr", has_text=ROUTE)
			await row.get_by_text("is editing").wait_for()
			check("the page list says who is editing", re.search("Omar.* is editing", await row.inner_text()), await row.inner_text())
			await row.scroll_into_view_if_needed()
			await b.screenshot(path=f"{out}/presence-list.png")
			await b.goto(url)
			note = b.locator(".ev-notice", has_text="also editing this page")
			await note.wait_for()
			check("the editor names the person and the section", re.search("Omar.* is also editing this page, in “", await note.inner_text()), await note.inner_text())
			check("the section carries their initials", await b.locator(f'[data-id="{first}"] .sp-who').count() == 1)
			await b.screenshot(path=f"{out}/presence-editor.png")
			await a.locator(".ev-notice", has_text=THERE).wait_for(timeout=20000)
			check("the first person learns about the second", True)
			await b.locator(f'[data-id="{first}"]').click()
			await b.get_by_text("is in this section too").wait_for()
			check("being in the same section is pointed out", True)
			await b.locator(f'[data-id="{second}"]').click()

			heading = lambda page: page.get_by_label(re.compile("^Heading")).first
			await heading(a).fill("First part, by Omar")
			await a.locator(".ev-chip", has_text="Saved").wait_for()
			await b.get_by_text("You now see the newest version").wait_for(timeout=20000)
			check("a save arrives for the other without a reload", await b.locator(f'[data-id="{first}"]', has_text="First part, by Omar").count() == 1)
			await b.frame_locator("iframe").get_by_text("First part, by Omar").wait_for()
			check("the page itself shows it too", True)
			check("the other's place on the page stays", await b.locator(f'[data-id="{second}"][aria-current=true]').count() == 1)
			await b.screenshot(path=f"{out}/presence-newest.png")
			await heading(b).fill("Second part, by Ayesha")
			await b.locator(".ev-chip", has_text="Unsaved").wait_for()
			await b.locator(".ev-chip", has_text="Saved").wait_for()
			await a.locator(f'[data-id="{second}"]', has_text="by Ayesha").wait_for(timeout=20000)
			check("both can take turns without a conflict", not await b.get_by_text("saved a newer version").count())

			# unsaved work is never replaced: hold back Ayesha's saves while Omar saves
			await b.route("**/api/method/abenext_studio.api.pages.save_page", lambda r: r.abort())
			await heading(b).fill("Not saved yet")
			await b.locator(".ev-chip", has_text="Offline").wait_for()
			await heading(a).fill("First part, again")
			await a.locator(".ev-chip", has_text="Unsaved").wait_for()
			await a.locator(".ev-chip", has_text="Saved").wait_for()
			await b.wait_for_timeout(7000)
			check("unsaved work is left alone", await heading(b).input_value() == "Not saved yet" and not await b.locator(f'[data-id="{first}"]', has_text="again").count())
			await b.unroute("**/api/method/abenext_studio.api.pages.save_page")
			await b.locator(".ev-notice.is-bad", has_text="saved a newer version").wait_for(timeout=20000)
			check("saving it then explains the conflict", True)
			await b.get_by_role("button", name="Open the newer version").click()
			await b.locator(f'[data-id="{first}"]', has_text="again").wait_for()

			await b.goto(f"{base}/studio/pages")
			await a.locator(".ev-notice", has_text=THERE).wait_for(state="detached", timeout=20000)
			check("someone who leaves disappears", True)
			await b.goto(url)
			await a.locator(".ev-notice", has_text=THERE).wait_for(timeout=20000)
			await b.close()
			await a.locator(".ev-notice", has_text=THERE).wait_for(state="detached", timeout=20000)
			check("closing the tab counts as leaving", True)

			b = await b.context.new_page()
			for path, what in (("menus", "this menu"), ("branding", "the branding")):
				await a.goto(f"{base}/studio/{path}")
				await a.wait_for_timeout(1500)
				await b.goto(f"{base}/studio/{path}")
				await b.get_by_text(f"is also editing {what}").wait_for()
			check("Menus and Branding say it too", True)
			for person in (a, b):
				await person.goto(f"{base}/studio/content")
				await person.locator("tbody button").first.click()
				await person.get_by_role("dialog").wait_for()
				await person.wait_for_timeout(1500)
			await b.get_by_role("dialog").get_by_text("is also editing this entry").wait_for()
			await b.screenshot(path=f"{out}/presence-content.png")
			check("Content says it for one entry", True)
			check("no errors in the browser", not e1 and not e2, [*e1, *e2][:3])
		finally:
			await clean(omar)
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
