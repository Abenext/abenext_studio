"""Browser checks for Milestone 1.3: draft previews, the Juniper Bakery sample, motion guarantees,
the Motion screen, the component library and role locks.

Usage:
    python e2e/components_check.py --base http://studio.localhost:8000 [--chrome /usr/bin/google-chrome] [--out e2e/output]

Needs the Juniper Bakery sample on the site (as Administrator):
    bench --site <site> execute abenext_studio.samples.loader.install
and the users from e2e/seed_users.py.
"""

import argparse
import asyncio
import os
import sys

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


async def pages_by_route(ctx, base):
	r = await ctx.request.get(f"{base}/api/method/abenext_studio.api.pages.list_pages")
	return {p["route"]: p for p in (await r.json())["message"]}


async def preview_url(ctx, base, name):
	r = await ctx.request.get(
		f"{base}/api/method/abenext_studio.api.pages.get_preview_link", params={"name": name}
	)
	return base + (await r.json())["message"]["url"]


async def scroll_through(page):
	h = await page.evaluate("document.body.scrollHeight")
	for y in range(0, h, 400):
		await page.evaluate(f"window.scrollTo(0, {y})")
		await page.wait_for_timeout(90)
	await page.evaluate("window.scrollTo(0, 0)")
	await page.wait_for_timeout(1500)


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))

		# ------------------------------------------------ draft preview of the sample website
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, ADMIN)
		pages = await pages_by_route(ctx, base)
		if "/wholesale" not in pages:  # a Draft page to add sections to; the server tests remove it
			await ctx.request.post(
				f"{base}/api/method/abenext_studio.api.pages.create_page",
				data={"title": "Wholesale", "route": "/wholesale", "status": "Draft"},
				headers={"X-Frappe-CSRF-Token": "fetch"},
			)
			pages = await pages_by_route(ctx, base)
		home = pages["/"]["name"]
		page = await ctx.new_page()
		errors = []
		page.on("pageerror", lambda e: errors.append(str(e)))
		page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") else None)
		r = await page.goto(f"{base}/studio-preview/page/{home}")
		check("draft preview without a signed link is refused", r.status == 404)
		await page.wait_for_timeout(400)
		errors.clear()  # that refusal is logged as a 404 in the console on purpose
		resp = await page.goto(await preview_url(ctx, base, home))
		check("draft preview opens with a signed link", resp.status == 200)
		headers = resp.headers
		check(
			"preview is never cached or indexed",
			"no-store" in headers.get("cache-control", "") and "noindex" in headers.get("x-robots-tag", ""),
		)
		check(
			"preview has a strict content security policy",
			"default-src 'none'" in headers.get("content-security-policy", ""),
		)
		await scroll_through(page)
		await page.screenshot(path=f"{out}/m13-juniper-home.png", full_page=True)
		check("sample page renders without console errors", not errors, "; ".join(errors[:3]))
		hidden = await page.evaluate(
			"""[...document.querySelectorAll('[data-stu-anim]:not([data-stu-anim=rotator])')].filter(el => {
				const items = el.hasAttribute('data-stu-group') ? [...el.querySelectorAll(':scope > [data-stu-item]')] : [el];
				return items.some(i => parseFloat(getComputedStyle(i).opacity) < 0.99);
			}).length"""
		)
		check("nothing stays hidden after scrolling through the page", hidden == 0, f"{hidden} hidden")
		text = await page.evaluate("document.body.innerText")
		check("no Abenext text in the sample website", "abenext" not in text.lower())
		counters = await page.evaluate(
			"[...document.querySelectorAll('[data-stu-anim=counter]')].map(e => e.textContent)"
		)
		check("counters end on their real values", counters == ["12", "1,250", "48"], str(counters))
		await page.evaluate("document.activeElement && document.activeElement.blur()")
		await page.keyboard.press("Tab")
		check(
			"skip link is the first stop",
			await page.evaluate("document.activeElement.classList.contains('stu-skip')"),
		)
		pause = page.locator(".stu-pause").first
		check("looping words get a pause control", await pause.count() == 1)
		await pause.click()
		check(
			"pause control toggles",
			await pause.get_attribute("aria-pressed") == "true"
			and await pause.get_attribute("aria-label") == "Play animation",
		)
		await ctx.close()

		# reduced motion: final states, no loops started
		ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		await page.goto(await preview_url(ctx, base, home))
		await page.wait_for_timeout(500)
		ready = await page.evaluate("document.documentElement.classList.contains('stu-motion-ready')")
		visible = await page.evaluate(
			"[...document.querySelectorAll('[data-stu-item]')].every(i => getComputedStyle(i).opacity === '1' || i.closest('[data-stu-anim=rotator]'))"
		)
		check("reduced motion shows final states immediately", not ready and visible)
		check("reduced motion never starts loops", await page.locator(".stu-pause").count() == 0)
		await ctx.close()

		# no JavaScript: content still visible
		ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, java_script_enabled=False)
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		await page.goto(await preview_url(ctx, base, home))
		low = await page.evaluate(
			"[...document.querySelectorAll('[data-stu-item], [data-stu-anim]')].filter(i => getComputedStyle(i).opacity !== '1').length"
		)
		check("content is visible without JavaScript", low == 0, f"{low} elements transparent")
		await ctx.close()

		# phone: menu and layout
		ctx = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		await page.goto(await preview_url(ctx, base, home))
		await scroll_through(page)
		await page.screenshot(path=f"{out}/m13-juniper-home-phone.png", full_page=True)
		overflow = await page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
		check("sample page has no sideways scrolling on phones", not overflow)
		await page.click(".stu-c-site-header__toggle")
		await page.wait_for_timeout(200)
		check("phone menu opens", await page.is_visible(".stu-c-site-header__sheet >> text=Our bakes"))
		await page.screenshot(path=f"{out}/m13-juniper-menu-phone.png")
		await ctx.close()

		# other pages
		ctx = await browser.new_context(viewport={"width": 1280, "height": 900})
		await login(ctx, base, ADMIN)
		page = await ctx.new_page()
		for route, shot in (("/our-bakes", "bakes"), ("/about-us", "about"), ("/visit-us", "visit")):
			r = await page.goto(await preview_url(ctx, base, pages[route]["name"]))
			await scroll_through(page)
			if shot == "bakes":
				await page.screenshot(path=f"{out}/m13-juniper-{shot}.png", full_page=True)
			check(
				f"preview of {route} renders",
				r.status == 200 and await page.locator("[data-stu-section]").count() >= 3,
			)
		await page.goto(await preview_url(ctx, base, home))
		await page.click(".stu-c-site-header__list >> text=About us")
		await page.wait_for_load_state()
		check(
			"menu links move between draft previews",
			"/studio-preview/page/" in page.url and await page.is_visible("text=Good bread takes time"),
		)
		await ctx.close()

		# guests never see drafts
		ctx = await browser.new_context()
		page = await ctx.new_page()
		r = await page.goto(f"{base}/studio-preview/page/{home}")
		check("guests get 'not found' for draft previews", r.status == 404)
		r = await page.goto(f"{base}/studio-preview/motion/reveal")
		check("guests get 'not found' for motion previews", r.status == 404)
		await ctx.close()

		# ------------------------------------------------ Motion screen
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, DESIGNER)
		page = await ctx.new_page()
		await page.goto(f"{base}/studio/motion")
		await page.wait_for_selector(".mo-card")
		await page.wait_for_timeout(1500)
		r = await ctx.request.get(f"{base}/api/method/abenext_studio.api.components.list_presets")
		installed = len((await r.json())["message"])
		check(
			"motion screen lists the installed presets",
			installed >= 8 and await page.locator(".mo-card").count() == installed,
		)
		await page.click(".mo-card__name >> text=Counter")
		await page.wait_for_timeout(300)
		check("selecting a preset shows its settings", await page.is_visible(".mo-panel h2 >> text=Counter"))
		duration = page.get_by_label("Duration (milliseconds)")
		await duration.fill("99999")
		check(
			"out-of-range options are flagged",
			await page.is_visible("text=Use at most 3000.")
			and await page.is_disabled("text=Replay animation"),
		)
		await duration.fill("900")
		await page.click("text=Replay animation")
		await page.wait_for_timeout(1600)
		frame = page.frame_locator(".mo-card.is-selected iframe")
		check(
			"preview runs the real preset",
			await frame.locator("[data-stu-anim=counter]").inner_text() == "1,250",
		)
		src = await page.get_attribute(".mo-card.is-selected iframe", "src")
		check("tuned options reach the preview", "%22duration%22%3A900" in (src or ""))
		await page.click(".mo-card__name >> text=Word rotator")
		await page.wait_for_timeout(1800)
		await page.screenshot(path=f"{out}/m13-motion.png", full_page=True)
		await ctx.close()

		# ------------------------------------------------ Pages: sections, preview link, library
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, DESIGNER)
		page = await ctx.new_page()
		await page.goto(f"{base}/studio/pages")
		await page.wait_for_selector(".pg-row")
		await page.click(".pg-title__btn >> text=Home")
		await page.wait_for_selector(".pg-secs li")
		await page.wait_for_timeout(400)
		home_sections = await page.evaluate(
			"""async () => { const l = await (await fetch('/api/method/abenext_studio.api.pages.list_pages')).json();
			const h = l.message.find((p) => p.route === '/');
			const d = await (await fetch('/api/method/abenext_studio.api.pages.get_page?name=' + encodeURIComponent(h.name))).json();
			return d.message.sections.length; }"""
		)
		check(
			"page settings list the page's sections",
			await page.locator(".pg-secs li").count() == home_sections,
		)
		await page.wait_for_selector("a:has-text('Preview draft')", timeout=10000)
		href = await page.get_attribute("a:has-text('Preview draft')", "href")
		check(
			"preview draft link is a signed preview link",
			(href or "").startswith(f"/studio-preview/page/{home}?t="),
		)
		await page.screenshot(path=f"{out}/m13-page-sections.png")
		await page.keyboard.press("Escape")
		await page.wait_for_timeout(300)

		wholesale = pages["/wholesale"]
		await page.click(".pg-title__btn >> text=Wholesale")
		await page.wait_for_selector("text=Add a section")
		before = await page.locator(".pg-secs li").count()
		await page.click("button:has-text('Add a section')")
		await page.wait_for_selector(".lib-card")
		await page.wait_for_timeout(1200)
		check(
			"component library lists the installed components",
			await page.locator(".lib-card").count()
			== await page.evaluate(
				"async () => (await (await fetch('/api/method/abenext_studio.api.components.list_components')).json()).message.components.length"
			),
		)
		broken = await page.evaluate(
			"[...document.querySelectorAll('.lib-thumb img')].filter(i => !i.naturalWidth).length"
		)
		check("library thumbnails load", broken == 0, f"{broken} broken")
		await page.screenshot(path=f"{out}/m13-component-library.png")
		await page.click(".lib-chip >> text=Call to action")
		check("library filters by category", await page.locator(".lib-card").count() == 1)
		await page.click("button[aria-label='Add Call to action']")
		await page.wait_for_selector(".pg-notice >> text=Call to action was added")
		await page.wait_for_timeout(400)
		check("adding a section updates the page", await page.locator(".pg-secs li").count() == before + 1)
		await page.screenshot(path=f"{out}/m13-section-added.png")
		await page.click("button:has-text('Add a section')")
		await page.wait_for_selector(".lib-card")
		await page.keyboard.press("Escape")
		await page.wait_for_timeout(400)
		check(
			"Escape closes the library and returns to the page settings",
			await page.is_visible(".pg-secs") and not await page.is_visible(".lib-card"),
		)
		await ctx.close()
		del wholesale

		# Content Editors: no adding sections, previews still available
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, CONTENT)
		page = await ctx.new_page()
		await page.goto(f"{base}/studio/pages")
		await page.wait_for_selector(".pg-row")
		await page.click(".pg-title__btn >> text=Home")
		await page.wait_for_selector(".pg-secs li")
		check(
			"content editors can't add sections",
			not await page.is_visible("button:has-text('Add a section')"),
		)
		await page.wait_for_selector("a:has-text('Preview draft')", timeout=10000)
		check("content editors can preview drafts", await page.is_visible("a:has-text('Preview draft')"))
		token = await page.evaluate("window.csrf_token")
		r = await ctx.request.post(
			f"{base}/api/method/abenext_studio.api.components.add_section",
			data={"page": home, "base_rev": 1, "component": "cta.band"},
			headers={"X-Frappe-CSRF-Token": token},
		)
		check(
			"the server refuses add_section for content editors",
			r.status == 403,
			f"HTTP {r.status}: {(await r.text())[:160]}",
		)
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
