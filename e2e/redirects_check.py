"""Browser checks for redirects and robots.txt: the Pages and Publish screens, role locks and what visitors get.

Usage:
    python e2e/redirects_check.py --base http://studio.localhost:8000 --password '<Administrator password>' [--out e2e/output]

Needs a published Studio website and the users from e2e/seed_users.py. It adds pages and redirects whose addresses
start with /e2e-, publishes, and removes them again at the end.
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright

DESIGNER = ("omar.designer@studio.test", "Studio#Dev2026")  # designer and publisher
CONTENT = ("ayesha.content@studio.test", "Studio#Dev2026")
results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))


async def main(base, password, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))

		async def session(who, **kw):
			ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, **kw)
			r = await ctx.request.post(f"{base}/api/method/login", form={"usr": who[0], "pwd": who[1]})
			assert r.status == 200, f"login failed for {who[0]}"
			page = await ctx.new_page()
			page.errors = []
			page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" else None)
			return ctx, page

		async def api(ctx, page, method, http="GET", **kw):
			url = f"{base}/api/method/abenext_studio.api.{method}"
			if http == "GET":
				r = await ctx.request.get(url, params=kw)
			else:
				token = await page.evaluate("window.csrf_token")
				r = await ctx.request.post(url, data=kw, headers={"X-Frappe-CSRF-Token": token})
			return r.status, await r.json()

		async def visit(path):
			ctx = await browser.new_context()
			r = await ctx.request.get(f"{base}{path}", max_redirects=0)
			out_ = (r.status, r.headers.get("location"), await r.text())
			await ctx.close()
			return out_

		async def publish(ctx, page):
			status, body = await api(ctx, page, "publish.publish", "POST", note="Redirects browser check")
			assert status == 200, body

		async def clean(ctx, page):
			for r in (await api(ctx, page, "redirects.list_redirects"))[1]["message"]:
				if r["from_path"].startswith("/e2e-"):
					await api(ctx, page, "redirects.delete_redirect", "POST", name=r["name"], base_rev=r["draft_rev"])
			for r in (await api(ctx, page, "pages.list_pages"))[1]["message"]:
				if r["route"].startswith("/e2e-"):
					await api(ctx, page, "pages.delete_page", "POST", name=r["name"], base_rev=r["draft_rev"])

		ctx, page = await session(DESIGNER)
		await page.goto(f"{base}/studio/pages")
		await page.wait_for_selector(".rd-head")
		await clean(ctx, page)

		# a published page to move, with the sections of a page that already works
		pages = (await api(ctx, page, "pages.list_pages"))[1]["message"]
		source = next(r for r in pages if not r["is_home"] and r["status"] == "Included" and "{" not in r["route"] and r["section_count"])
		full = (await api(ctx, page, "pages.get_page", name=source["name"]))[1]["message"]
		sections = [{k: v for k, v in s.items() if k != "section_id"} for s in full["sections"]]
		new = (await api(ctx, page, "pages.create_page", "POST", title="E2E moving page", route="/e2e-first"))[1]["message"]
		status, body = await api(
			ctx, page, "pages.save_page", "POST", name=new["name"], base_rev=new["draft_rev"], changes={"sections": sections, "status": "Included"}
		)
		check("a page to move is ready", status == 200, str(body)[:300])
		await publish(ctx, page)
		check("the page is live", (await visit("/e2e-first"))[0] == 200)

		# ---------------------------------------------- add a redirect from the screen
		await page.reload()
		await page.click("text=Add a redirect")
		await page.fill("#rd-from", "/login")
		await page.wait_for_selector("text=belongs to frappe")
		check("a system address is refused while typing", True)
		await page.fill("#rd-from", "/E2E-Old.html")
		await page.fill("#rd-to", source["route"])
		await page.wait_for_timeout(700)
		await page.screenshot(path=f"{out}/redirect-dialog.png")
		await page.click("button:has-text('Save')")
		await page.wait_for_selector(".rd-list >> text=/e2e-old")
		check("the new redirect is listed as not published", await page.is_visible(".rd-list li:has-text('/e2e-old') >> text=Not published yet"))
		check("visitors don't get a draft redirect", (await visit("/e2e-old"))[0] == 404)

		# ---------------------------------------------- moving a live page offers a redirect
		await page.click("button:has-text('E2E moving page')")
		await page.wait_for_selector(".pg-section")
		await page.fill(".stu-dlg--drawer input.stu-mono", "/e2e-second")
		await page.click("text=Save changes")
		await page.wait_for_selector(".pg-moved--drawer")
		await page.screenshot(path=f"{out}/redirect-offer.png")
		await page.click(".pg-moved--drawer button")
		await page.wait_for_selector(".rd-list >> text=/e2e-first")
		check("moving a live page offers and adds the redirect", True)
		await page.click(".stu-dlg__foot >> text=Close")
		await page.wait_for_timeout(500)
		await page.goto(f"{base}/studio/publish")
		await page.wait_for_selector(".pb-pending")
		pending = await page.inner_text(".pb-pending")
		check("the Publish screen lists the redirects as changes", "Redirect from /e2e-first" in pending, pending)
		await page.click("button:has-text('Publish now')")
		await page.wait_for_selector(".pb-notice >> text=is live", timeout=30000)
		s, loc, _ = await visit("/e2e-first?utm_source=card")
		check("visitors are sent on, keeping campaign tags", (s, loc) == (301, "/e2e-second?utm_source=card"), f"{s} {loc}")
		s, loc, _ = await visit("/E2E-OLD")
		check("capitals don't matter", (s, loc) == (301, source["route"]), f"{s} {loc}")
		s, loc, _ = await visit("/e2e-old.html")
		check("a .html ending doesn't matter", (s, loc) == (301, source["route"]), f"{s} {loc}")
		guest = await (await browser.new_context()).new_page()
		r = await guest.goto(f"{base}/e2e-first#top")
		check("a browser lands on the moved page", r.status == 200 and guest.url.split("#")[0].endswith("/e2e-second"), guest.url)
		sitemap = (await visit("/sitemap.xml"))[2]
		check("the sitemap has the new address only", "/e2e-second" in sitemap and "/e2e-first" not in sitemap)

		await page.goto(f"{base}/studio/pages")
		await page.wait_for_selector(".rd-list")
		await page.screenshot(path=f"{out}/redirects-desktop.png", full_page=True)
		check("published redirects show as live", await page.locator(".rd-list li:has-text('/e2e-') >> text=Live").count() == 2)
		await page.set_viewport_size({"width": 390, "height": 844})
		await page.wait_for_timeout(300)
		overflow = await page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
		await page.locator(".rd").scroll_into_view_if_needed()
		await page.locator(".rd").screenshot(path=f"{out}/redirects-phone.png")
		box = await page.locator(".rd").bounding_box()
		check("the redirects card fits a phone", box["x"] >= 0 and box["x"] + box["width"] <= 390, f"{box} page overflow {overflow}")
		await page.set_viewport_size({"width": 1440, "height": 900})

		# ---------------------------------------------- roles
		cctx, cpage = await session(CONTENT)
		await cpage.goto(f"{base}/studio/pages")
		await cpage.wait_for_selector(".rd-list")
		check("content editors see redirects but can't change them", await cpage.locator(".rd button").count() == 0)
		status, _ = await api(cctx, cpage, "redirects.create_redirect", "POST", from_path="/e2e-x", to_path="/")
		check("the server refuses a content editor", status == 403, str(status))
		await page.goto(f"{base}/studio/publish")
		await page.wait_for_selector(".pb-live")
		check("designers can't edit robots.txt", await page.locator("text=Edit robots.txt").count() == 0)

		# ---------------------------------------------- robots.txt
		actx, apage = await session(("Administrator", password))
		await apage.goto(f"{base}/studio/publish")
		await apage.click("text=Edit robots.txt")
		await apage.wait_for_selector(".pb-robots textarea")
		await apage.fill(".pb-robots textarea", "User-agent: *\nDissallow: /x")
		await apage.click(".stu-dlg__foot >> text=Save")
		await apage.wait_for_selector(".pb-dialog-error >> text=Line 2")
		check("a typing mistake is refused with its line", True)
		await apage.fill(".pb-robots textarea", "User-agent: *\nDisallow: /")
		await apage.click(".stu-dlg__foot >> text=Save")
		await apage.wait_for_selector(".pb-robots >> text=whole website")
		await apage.wait_for_timeout(300)
		await apage.screenshot(path=f"{out}/robots-warning.png")
		check("hiding the whole website is pointed out", True)
		await apage.fill(".pb-robots textarea", "User-agent: *\nDisallow: /e2e-second")
		await apage.click(".stu-dlg__foot >> text=Save")
		await apage.wait_for_selector(".pb-robots >> text=/e2e-second")
		check("the live robots.txt waits for publishing", "e2e-second" not in (await visit("/robots.txt"))[2])
		await publish(actx, apage)
		text = (await visit("/robots.txt"))[2]
		check("the published robots.txt has the rules and the sitemap", "Disallow: /e2e-second" in text and "Sitemap: " in text, text)

		# ---------------------------------------------- put everything back
		rob = (await api(actx, apage, "website.get_robots"))[1]["message"]
		await api(actx, apage, "website.save_robots", "POST", base_rev=rob["draft_rev"], text="")
		await clean(ctx, page)
		await publish(ctx, page)
		check("deleted redirects stop working after publishing", (await visit("/e2e-old"))[0] == 404 and "e2e" not in (await visit("/robots.txt"))[2])
		unexpected = [e for e in page.errors + apage.errors + cpage.errors if "status of 4" not in e]
		check("no console errors", not unexpected, "; ".join(unexpected[:3]))
		await browser.close()
	print(f"{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--password", default=os.environ.get("STUDIO_ADMIN_PASSWORD", "admin"))
	ap.add_argument("--chrome", default="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
	ap.add_argument("--out", default="e2e/output")
	a = ap.parse_args()
	sys.exit(asyncio.run(main(a.base.rstrip("/"), a.password, a.chrome, a.out)))
