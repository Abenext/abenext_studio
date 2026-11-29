"""Browser checks for Milestone 1.4: publish, the public website, concurrent publishing, failures, rollback,
preview links and role locks, with desktop and phone screenshots.

Usage:
    python e2e/publish_check.py --base http://studio.localhost:8000 [--chrome /usr/bin/google-chrome] [--out e2e/output]

Needs the Juniper Bakery sample (abenext_studio.samples.loader.install) and the users from e2e/seed_users.py.
It switches the site to "Studio pages and home page" so the published home page is served at /.
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright

ADMIN = ("Administrator", "admin")
CONTENT = ("ayesha.content@studio.test", "Studio#Dev2026")
PUBLISHER = ("omar.designer@studio.test", "Studio#Dev2026")
results = []


def check(name, ok, detail=""):
	results.append((name, bool(ok)))
	print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))


async def login(ctx, base, who):
	r = await ctx.request.post(f"{base}/api/method/login", form={"usr": who[0], "pwd": who[1]})
	return r.status == 200


async def api(ctx, base, method, http="GET", token=None, **kw):
	url = f"{base}/api/method/{method}"
	if http == "GET":
		r = await ctx.request.get(url, params=kw)
	else:
		r = await ctx.request.post(url, data=kw, headers={"X-Frappe-CSRF-Token": token or ""})
	try:
		body = await r.json()
	except Exception:
		body = {}
	return r.status, body


async def csrf(page, base):
	await page.goto(f"{base}/studio/publish")
	await page.wait_for_selector(".pb-head")
	return await page.evaluate("window.csrf_token")


async def scroll_through(page):
	h = await page.evaluate("document.body.scrollHeight")
	for y in range(0, h, 400):
		await page.evaluate(f"window.scrollTo(0, {y})")
		await page.wait_for_timeout(80)
	await page.evaluate("window.scrollTo(0, 0)")
	await page.wait_for_timeout(1300)


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))

		# ------------------------------------------------ admin: serve the home page too
		admin = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(admin, base, ADMIN)
		apage = await admin.new_page()
		admin_token = await csrf(apage, base)
		status, _ = await api(
			admin,
			base,
			"abenext_studio.api.publish.set_public_routing",
			"POST",
			admin_token,
			value="Studio pages and home page",
		)
		check("administrator can choose what the site serves", status == 200)
		# start from a clean state: every sample page included (a previous interrupted run may have left one out)
		_, plist = await api(admin, base, "abenext_studio.api.pages.list_pages")
		for row in plist["message"]:
			if row["route"] in ("/", "/about-us", "/our-bakes", "/visit-us") and row["status"] != "Included":
				await api(
					admin,
					base,
					"abenext_studio.api.pages.save_page",
					"POST",
					admin_token,
					name=row["name"],
					base_rev=row["draft_rev"],
					changes={"status": "Included"},
				)

		# ------------------------------------------------ publisher: check and publish from the screen
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, PUBLISHER)
		page = await ctx.new_page()
		errors = []
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		await page.goto(f"{base}/studio/publish")
		await page.wait_for_selector(".pb-publish")
		await page.wait_for_timeout(500)
		await page.click("text=Check before publishing")
		await page.wait_for_selector(".pb-report")
		check("pre-publish check reports no problems", await page.is_visible("text=No problems found"))
		await page.fill("input[placeholder^='What changed']", "Browser check publish")
		await page.click("button:has-text('Publish now')")
		await page.wait_for_selector(".pb-notice >> text=is live", timeout=20000)
		await page.wait_for_timeout(400)
		await page.screenshot(path=f"{out}/m14-publish.png", full_page=True)
		live_text = await page.inner_text(".pb-live__head h2")
		live_seq = live_text.replace("Publication #", "").strip()
		check("publishing from the screen makes a new live publication", live_seq.isdigit())
		check("publish screen has no console errors", not errors, "; ".join(errors[:2]))

		# ------------------------------------------------ the public website, as a visitor
		guest = await browser.new_context(viewport={"width": 1440, "height": 900})
		gpage = await guest.new_page()
		gerr = []
		gpage.on("console", lambda m: gerr.append(m.text) if m.type in ("error", "warning") else None)
		r = await gpage.goto(f"{base}/")
		check(
			"visitors get the published home page",
			r.status == 200 and r.headers.get("x-studio-publication") == live_seq,
		)
		csp = r.headers.get("content-security-policy", "")
		check(
			"public pages have a strict content security policy",
			"default-src 'self'" in csp and "frame-ancestors 'none'" in csp,
		)
		await scroll_through(gpage)
		await gpage.screenshot(path=f"{out}/m14-public-home.png", full_page=True)
		check("published page runs without console errors (CSP-clean)", not gerr, "; ".join(gerr[:2]))
		started = await gpage.evaluate("!!(window.StudioMotion && StudioMotion.started)")
		check("animations run from the published bundle", started)
		html = await gpage.content()
		check(
			"published HTML has no draft-preview or app asset paths",
			"/studio-preview/" not in html and "/assets/" not in html,
		)
		check("published HTML has no Abenext identifiers (sample website)", "abenext" not in html.lower())
		css = await gpage.evaluate(
			"[...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.getAttribute('href'))"
		)
		check(
			"styles come from a content-addressed file",
			len(css) == 1 and css[0].startswith("/files/studio/a/") and css[0].endswith(".css"),
		)
		r = await gpage.goto(f"{base}/about-us")
		check("published inner pages are served", r.status == 200)
		r = await gpage.goto(f"{base}/wholesale")
		check("draft pages are not public", r.status == 404)
		r = await gpage.goto(f"{base}/studio-preview/page/anything")
		check("draft previews are not public", r.status == 404)
		r = await gpage.goto(f"{base}/private/studio/publications/")
		check("publication files are not publicly listed", r.status in (403, 404))
		r = await gpage.goto(f"{base}/login")
		check("Frappe's own routes still work", r.status == 200)
		await guest.close()

		phone = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
		ppage = await phone.new_page()
		await ppage.goto(f"{base}/")
		await scroll_through(ppage)
		await ppage.screenshot(path=f"{out}/m14-public-home-phone.png", full_page=True)
		check(
			"published site has no sideways scrolling on phones",
			not await ppage.evaluate("document.documentElement.scrollWidth > innerWidth + 1"),
		)
		await phone.close()

		# ------------------------------------------------ concurrent publishing from two sessions
		pub_token = await page.evaluate("window.csrf_token")
		res = await asyncio.gather(
			api(ctx, base, "abenext_studio.api.publish.publish", "POST", pub_token, note="concurrent A"),
			api(admin, base, "abenext_studio.api.publish.publish", "POST", admin_token, note="concurrent B"),
		)
		codes = sorted(c for c, _ in res)
		check(
			"concurrent publishes: each either succeeds or is refused as busy",
			set(codes) <= {200, 409} and 200 in codes,
			str(codes),
		)
		_, st = await api(admin, base, "abenext_studio.api.publish.get_status")
		pubs = st["message"]["publications"]
		live = [x for x in pubs if x["status"] == "Live"]
		stuck = [x for x in pubs if x["status"] in ("Capturing", "Validating", "Rendering")]
		check(
			"exactly one publication is live afterwards",
			len(live) == 1 and live[0]["name"] == st["message"]["live"]["name"],
		)
		check("no publication is left half-finished", not stuck)

		# ------------------------------------------------ a failing publish leaves the live site alone
		_, before = await api(admin, base, "abenext_studio.api.publish.get_status")
		live_before = before["message"]["live"]
		_, plist = await api(admin, base, "abenext_studio.api.pages.list_pages")
		bakes = next(x for x in plist["message"] if x["route"] == "/our-bakes")
		await api(
			admin,
			base,
			"abenext_studio.api.pages.save_page",
			"POST",
			admin_token,
			name=bakes["name"],
			base_rev=bakes["draft_rev"],
			changes={"status": "Draft"},
		)
		await page.goto(f"{base}/studio/publish")
		await page.wait_for_selector(".pb-publish")
		await page.click("button:has-text('Publish now')")
		await page.wait_for_selector(".pb-report.is-bad", timeout=20000)
		await page.wait_for_selector("text=Our bakes (will be removed)", timeout=10000)
		check("a published page taken out of the website shows as a pending removal", True)
		check(
			"the refusal reads as a plain message", not await page.is_visible("text=PublishValidationError")
		)
		await page.wait_for_timeout(300)
		await page.screenshot(path=f"{out}/m14-publish-failed.png", full_page=True)
		check(
			"a failed publish explains what to fix",
			await page.is_visible("text=isn't included in the website"),
		)
		_, after = await api(admin, base, "abenext_studio.api.publish.get_status")
		check(
			"a failed publish leaves the live website unchanged",
			after["message"]["live"]["name"] == live_before["name"],
		)
		g2 = await browser.new_context()
		rr = await (await g2.new_page()).goto(f"{base}/our-bakes")
		check("visitors still see the page the failed publish would have removed", rr.status == 200)
		await g2.close()
		_, plist = await api(admin, base, "abenext_studio.api.pages.list_pages")
		bakes = next(x for x in plist["message"] if x["route"] == "/our-bakes")
		await api(
			admin,
			base,
			"abenext_studio.api.pages.save_page",
			"POST",
			admin_token,
			name=bakes["name"],
			base_rev=bakes["draft_rev"],
			changes={"status": "Included"},
		)

		# ------------------------------------------------ restore an earlier publication from the screen
		await page.goto(f"{base}/studio/publish")
		await page.wait_for_selector(".pb-table")
		target_row = page.locator(".pb-table tbody tr", has=page.locator("button:has-text('Restore')")).first
		target_seq = (await target_row.locator(".pb-seq").inner_text()).strip("#")
		await target_row.locator("button:has-text('Restore')").click()
		await page.wait_for_selector("role=dialog")
		await page.screenshot(path=f"{out}/m14-restore-dialog.png")
		await page.click("role=dialog >> button:has-text('live')")
		await page.wait_for_selector(".pb-notice >> text=live again", timeout=20000)
		g3 = await browser.new_context()
		rr = await (await g3.new_page()).goto(f"{base}/")
		check(
			"restoring switches the live website to the earlier version",
			rr.headers.get("x-studio-publication") == target_seq,
			f"{rr.headers.get('x-studio-publication')} vs {target_seq}",
		)
		await g3.close()
		await page.wait_for_timeout(300)
		await page.screenshot(path=f"{out}/m14-history.png", full_page=True)

		# view an earlier publication through a signed link
		async with ctx.expect_page() as new_page_info:
			await page.locator(".pb-table tbody tr button:has-text('View')").first.click()
		viewer = await new_page_info.value
		await viewer.wait_for_url("**/studio-preview/pub/**", timeout=15000)
		await viewer.wait_for_load_state()
		check(
			"earlier publications open through a signed preview link",
			"/studio-preview/pub/" in viewer.url and "t=" in viewer.url,
		)
		check(
			"the publication preview shows the published page",
			await viewer.locator("[data-stu-section]").count() >= 3,
		)
		await viewer.screenshot(path=f"{out}/m14-publication-view.png")
		await viewer.close()

		# phone layout of the Publish screen
		mob = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
		await login(mob, base, PUBLISHER)
		mpage = await mob.new_page()
		await mpage.goto(f"{base}/studio/publish")
		await mpage.wait_for_selector(".pb-table")
		await mpage.wait_for_timeout(500)
		await mpage.screenshot(path=f"{out}/m14-publish-phone.png", full_page=True)
		check(
			"publish screen fits a phone",
			not await mpage.evaluate("document.documentElement.scrollWidth > innerWidth + 1"),
		)
		await mob.close()
		await ctx.close()

		# ------------------------------------------------ content editors can check but not publish
		ce = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ce, base, CONTENT)
		cpage = await ce.new_page()
		await cpage.goto(f"{base}/studio/publish")
		await cpage.wait_for_selector(".pb-publish")
		check(
			"content editors see why they can't publish",
			await cpage.is_visible("text=Publishing needs the Website Publisher role"),
		)
		check(
			"content editors get no Publish button",
			not await cpage.is_visible("button:has-text('Publish now')"),
		)
		token = await cpage.evaluate("window.csrf_token")
		status, _ = await api(
			ce, base, "abenext_studio.api.publish.publish", "POST", token, note="not allowed"
		)
		check("the server refuses publishing for content editors", status == 403, str(status))
		_, plist = await api(ce, base, "abenext_studio.api.pages.list_pages")
		home = next(x for x in plist["message"] if x["route"] == "/")
		_, link = await api(ce, base, "abenext_studio.api.pages.get_preview_link", name=home["name"])
		url = base + link["message"]["url"]
		r = await cpage.goto(url)
		check(
			"a signed preview link works for the user it was issued to",
			r.status == 200 and "noindex" in (r.headers.get("x-robots-tag") or ""),
		)
		r = await cpage.goto(url[:-3] + "abc")
		check("a tampered preview link is refused", r.status == 404)
		await ce.close()
		other = await browser.new_context()
		await login(other, base, PUBLISHER)
		r = await (await other.new_page()).goto(url)
		check("a preview link can't be used by another user", r.status == 404)
		await other.close()
		await admin.close()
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
