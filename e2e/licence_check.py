"""Browser checks for the licence page, the banner and the view-only state, against a real licensing server.

Development only. The site under test must talk to a local licensing server; the two commands print an activation
code and set how many days from today the licence is paid:
    python e2e/licence_check.py --base http://studio.localhost:8002 --password '<admin>' --code-cmd '<cmd>' --paid-cmd '<cmd> {days}'
Needs a published Studio website without a licence and the users from e2e/seed_users.py.
"""

import argparse
import asyncio
import os
import subprocess
import sys

from playwright.async_api import async_playwright

CONTENT = ("ayesha.content@studio.test", "Studio#Dev2026")
results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:300]}" if detail and not ok else ""))


def shell(cmd):
	return subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True).stdout.strip().split("\n")[-1]


async def main(a):
	os.makedirs(a.out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {}))

		async def session(who):
			ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
			r = await ctx.request.post(f"{a.base}/api/method/login", form={"usr": who[0], "pwd": who[1]})
			assert r.status == 200, "login failed"
			return ctx, await ctx.new_page()

		async def post(ctx, page, method, **kw):
			token = await page.evaluate("window.csrf_token")
			r = await ctx.request.post(f"{a.base}/api/method/abenext_studio.api.{method}", data=kw, headers={"X-Frappe-CSRF-Token": token})
			return r.status, await r.json()

		ctx, page = await session(("Administrator", a.password))
		await page.goto(f"{a.base}/studio/pages")
		await page.wait_for_selector(".lb")
		check("without a licence the banner offers activation", "Activate Studio" in await page.inner_text(".lb"))
		status, body = await post(ctx, page, "pages.create_page", title="Licence test")
		check("creating a page is refused with 402", status == 402, (status, body))
		r = await ctx.request.get(f"{a.base}/")
		check("the published website is online without a licence", r.status == 200)
		await page.click(".lb >> text=Activate Studio")
		await page.wait_for_selector("text=Activation code")
		await page.screenshot(path=f"{a.out}/licence-activate.png")
		await page.fill("input.stu-mono", "ABX-STUD-0000-0000-0000")
		await page.click("form >> button:has-text('Activate')")
		await page.wait_for_selector("text=This activation code isn't valid")
		check("a wrong code is explained", True)
		await page.fill("input.stu-mono", shell(a.code_cmd))
		await page.click("form >> button:has-text('Activate')")
		await page.wait_for_selector("text=Studio is activated on this site.")
		check("activation shows the licence as active", await page.is_visible(".lc-state >> text=Active"))
		await page.wait_for_timeout(300)
		await page.screenshot(path=f"{a.out}/licence-active.png")
		status, body = await post(ctx, page, "pages.create_page", title="Licence test")
		check("a page can be created now", status == 200, body)
		made = body["message"]

		shell(a.paid_cmd.format(days=-2))
		await page.click("text=Check licence")
		await page.wait_for_selector(".lc-state >> text=Renewal due")
		await page.goto(f"{a.base}/studio/pages")
		await page.wait_for_selector(".lb.is-warning")
		check("the grace period shows a reminder", "Everything keeps working until" in await page.inner_text(".lb"))

		shell(a.paid_cmd.format(days=-60))
		status, _ = await post(ctx, page, "licence.check")
		await page.reload()
		await page.wait_for_selector(".lb.is-error")
		check("an expired licence is announced", "has expired" in await page.inner_text(".lb"))
		await page.click("button:has-text('Licence test')")
		await page.wait_for_selector(".pg-section")
		await page.locator(".stu-dlg--drawer .stu-field__control").first.fill("Changed")
		await page.click("text=Save changes")
		await page.wait_for_selector(".pg-form-error")
		text = await page.inner_text(".pg-form-error")
		check("saving says why it's refused", "has expired" in text and "stays online" in text, text)
		await page.screenshot(path=f"{a.out}/licence-expired.png")
		r = await ctx.request.get(f"{a.base}/")
		check("the published website is still online", r.status == 200)
		r = await ctx.request.get(f"{a.base}/api/method/abenext_studio.api.pages.list_pages")
		check("pages can still be viewed", r.status == 200)

		cctx, cpage = await session(CONTENT)
		await cpage.goto(f"{a.base}/studio/licence")
		await cpage.wait_for_selector(".lc-state")
		seen = await cpage.inner_text("#stu-main")
		check("editors see the state but no licence details", "Studio Administrator manages" in seen and "ABX-LIC" not in seen, seen)
		await cpage.set_viewport_size({"width": 390, "height": 844})
		await cpage.goto(f"{a.base}/studio/pages")
		await cpage.wait_for_selector(".lb")
		await cpage.screenshot(path=f"{a.out}/licence-phone.png")

		shell(a.paid_cmd.format(days=30))
		await page.goto(f"{a.base}/studio/licence")
		await page.click("text=Check licence")
		await page.wait_for_selector(".lc-state >> text=Active")
		status, body = await post(ctx, page, "pages.delete_page", name=made["name"], base_rev=made["draft_rev"])
		check("after renewal everything works again", status == 200, body)
		await browser.close()
	print(f"{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8002")
	ap.add_argument("--password", default=os.environ.get("STUDIO_ADMIN_PASSWORD", "admin"))
	ap.add_argument("--code-cmd", required=True)
	ap.add_argument("--paid-cmd", required=True)
	ap.add_argument("--chrome", default="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
	ap.add_argument("--out", default="e2e/output")
	sys.exit(asyncio.run(main(ap.parse_args())))
