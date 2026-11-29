"""Browser checks for the Studio shell (Milestone 1.1).

Usage:
    python e2e/shell_check.py --base http://studio.localhost:8000 [--chrome /usr/bin/google-chrome] [--out e2e/output]

Needs the test users created by e2e/seed_users.py. Exits non-zero if any check fails and writes
screenshots to the output folder.
"""

import argparse
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

USERS = {
	"admin": ("Administrator", "admin"),
	"content": ("ayesha.content@studio.test", "Studio#Dev2026"),
	"designer": ("omar.designer@studio.test", "Studio#Dev2026"),
	"noaccess": ("sara.noaccess@studio.test", "Studio#Dev2026"),
}
VIEWPORTS = {"desktop": (1440, 900), "tablet": (1024, 768), "phone": (390, 844)}

results = []


def check(name, ok, detail=""):
	results.append((name, bool(ok), detail))
	print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))


async def login(ctx, base, who):
	usr, pwd = USERS[who]
	r = await ctx.request.post(f"{base}/api/method/login", form={"usr": usr, "pwd": pwd})
	return r.status == 200


async def main(base, chrome, out):
	os.makedirs(out, exist_ok=True)
	async with async_playwright() as p:
		launch = {"executable_path": chrome} if chrome else {}
		browser = await p.chromium.launch(**launch)

		# 1. Guests are sent to login, and the API refuses them.
		ctx = await browser.new_context()
		page = await ctx.new_page()
		await page.goto(f"{base}/studio/pages")
		check("guest is redirected to login", "/login" in page.url and "redirect-to" in page.url, page.url)
		r = await ctx.request.get(f"{base}/api/method/abenext_studio.api.shell.get_boot")
		check("guest cannot call the boot API", r.status in (401, 403), str(r.status))
		await ctx.close()

		# 2. A user without a Studio role is refused by the server.
		ctx = await browser.new_context()
		await login(ctx, base, "noaccess")
		page = await ctx.new_page()
		resp = await page.goto(f"{base}/studio")
		check("user without a Studio role gets 403 on /studio", resp.status == 403, str(resp.status))
		r = await ctx.request.get(f"{base}/api/method/abenext_studio.api.shell.get_boot")
		check("user without a Studio role cannot call the boot API", r.status == 403, str(r.status))
		await ctx.close()

		# 3. Administrator: every viewport, overview and an area page, no console errors.
		for vp_name, (w, h) in VIEWPORTS.items():
			ctx = await browser.new_context(viewport={"width": w, "height": h})
			await login(ctx, base, "admin")
			page = await ctx.new_page()
			errors = []
			page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
			page.on("console", lambda m, errors=errors: errors.append(m.text) if m.type == "error" else None)
			await page.goto(f"{base}/studio")
			await page.wait_for_selector(".ov-check", timeout=10000)
			await page.wait_for_timeout(600)
			await page.screenshot(path=f"{out}/overview-{vp_name}.png", full_page=True)
			overflow = await page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
			check(f"overview has no horizontal overflow ({vp_name})", not overflow)
			await page.goto(f"{base}/studio/branding")
			await page.wait_for_selector(".area-card")
			await page.wait_for_timeout(400)
			await page.screenshot(path=f"{out}/area-branding-{vp_name}.png", full_page=True)
			if vp_name == "phone":
				await page.click(".stu-top__menu")
				await page.wait_for_timeout(400)
				await page.screenshot(path=f"{out}/nav-drawer-phone.png")
				visible = await page.is_visible("#studio-nav a[href='/studio/publish']")
				check("phone navigation drawer opens", visible)
				await page.keyboard.press("Escape")
				await page.wait_for_timeout(300)
				hidden = await page.evaluate(
					"!document.querySelector('#studio-nav').classList.contains('is-open')"
				)
				check("Escape closes the phone drawer", hidden)
			check(f"no console errors ({vp_name})", not errors, "; ".join(errors[:3]))
			await ctx.close()

		# 4. Administrator: boot capabilities, collapse persistence, skip link, deep link, 404 view.
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, "admin")
		page = await ctx.new_page()
		r = await ctx.request.get(f"{base}/api/method/abenext_studio.api.shell.get_boot")
		boot = (await r.json())["message"]
		check(
			"administrator holds every capability",
			all(boot["capabilities"].values()),
			json.dumps(boot["capabilities"]),
		)
		await page.goto(f"{base}/studio/access")
		await page.wait_for_selector(".acc-caps")
		await page.screenshot(path=f"{out}/access-admin.png", full_page=True)
		check(
			"deep link to /studio/access renders the access page",
			await page.is_visible("text=Access & roles"),
		)
		await page.click(".stu-nav__collapse")
		await page.wait_for_timeout(400)
		await page.reload()
		await page.wait_for_timeout(600)
		collapsed = await page.evaluate(
			"document.querySelector('#studio-nav').classList.contains('is-collapsed')"
		)
		check("collapsed navigation is remembered after reload", collapsed)
		await page.screenshot(path=f"{out}/nav-collapsed.png")
		await page.click(".stu-nav__collapse")
		await page.reload()
		await page.wait_for_timeout(500)
		await page.keyboard.press("Tab")
		skip_visible = await page.evaluate(
			"document.activeElement && document.activeElement.classList.contains('stu-skip')"
		)
		check("first Tab reaches the skip link", skip_visible)
		await page.goto(f"{base}/studio/does-not-exist")
		await page.wait_for_timeout(500)
		check(
			"unknown Studio routes show the not-found state",
			await page.is_visible("text=We couldn't find that page"),
		)
		await ctx.close()

		# 5. Content Editor: limited capabilities, locked design areas.
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, "content")
		page = await ctx.new_page()
		r = await ctx.request.get(f"{base}/api/method/abenext_studio.api.shell.get_boot")
		caps = (await r.json())["message"]["capabilities"]
		check(
			"content editor can edit content but not design, publish or administer",
			caps["edit_content"] and not caps["design"] and not caps["publish"] and not caps["administer"],
			json.dumps(caps),
		)
		await page.goto(f"{base}/studio/branding")
		await page.wait_for_selector(".area-card")
		await page.wait_for_timeout(500)
		check(
			"content editor sees the no-access state on Branding",
			await page.is_visible("text=You don't have access to this area"),
		)
		await page.screenshot(path=f"{out}/area-branding-content-editor.png", full_page=True)
		await page.goto(f"{base}/studio")
		await page.wait_for_selector(".ov-check")
		await page.wait_for_timeout(500)
		await page.screenshot(path=f"{out}/overview-content-editor.png", full_page=True)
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
