"""Browser check: an administrator invites someone, who chooses a password, works, gets other roles and is removed.

Development only, on a site with only Frappe and Studio, with the users of e2e/seed_users.py. With --mails (a file with
one JSON line for each email that a stand-in mail server got) the invitation is emailed; without, the link is copied.
    python e2e/people_check.py --base http://studio.localhost:8002 [--mails /tmp/mails.jsonl]
"""

import argparse
import asyncio
import json
import os
import re
import sys
import time

from playwright.async_api import async_playwright

PASSWORD = "Studio#Dev2026"  # local test users only
results, errors = [], []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


async def main(a):
	os.makedirs(a.out, exist_ok=True)
	email = f"nadia-{int(time.time()) % 1000000}@studio.test"
	mode = "mail" if a.mails else "link"
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1440, "height": 950}, reduced_motion="reduce")
		r = await ctx.request.post(f"{a.base}/api/method/login", form={"usr": "sana.admin@studio.test", "pwd": PASSWORD})
		assert r.ok, r.status
		admin = await ctx.new_page()
		admin.on("pageerror", lambda e: errors.append(str(e)))
		await admin.goto(f"{a.base}/studio/access")
		me = admin.locator(".pc-list li", has_text="(you)")
		await me.wait_for()
		check("nobody can change their own access", await me.get_by_role("button").count() == 0)

		await admin.get_by_role("button", name="Add a person").click()
		dlg = admin.get_by_role("dialog")
		check("an email address is needed", await dlg.get_by_role("button", name="Add", exact=True).is_disabled())
		await dlg.locator("input[type=email]").fill(email)
		await dlg.locator("input[type=text]").fill("Nadia Test")
		await admin.screenshot(path=f"{a.out}/people-add.png")
		await dlg.get_by_role("button", name="Add", exact=True).click()
		row = admin.locator(".pc-list li", has_text=email)
		await row.get_by_text("not accepted yet").wait_for()
		if a.mails:
			await admin.get_by_text("Nadia Test got an email.").wait_for()
			with open(a.mails) as f:
				text = next(m["text"] for m in map(json.loads, reversed(f.readlines())) if email in m["to"])
			link = re.search(r"https?://\S+/studio-invite/[\w-]+", text).group()
		else:
			link = await admin.locator(".pc-link code").inner_text()
		check(f"the invitation is there ({mode})", "/studio-invite/" in link)
		await admin.screenshot(path=f"{a.out}/people-{mode}.png")

		theirs = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
		page = await theirs.new_page()
		page.on("pageerror", lambda e: errors.append(str(e)))
		await page.goto(link)
		await page.goto(link)  # opening it, as mail programs do, doesn't use it up
		await page.get_by_role("heading", name="Welcome, Nadia Test").wait_for()
		await page.screenshot(path=f"{a.out}/people-invite.png")
		await page.get_by_role("button", name="Choose a password").click()
		await page.wait_for_url("**/update-password**")
		for field in ("#new_password", "#confirm_password"):
			await page.locator(field).press_sequentially("Nadia#Garden-2026", delay=20)
		await page.click("#update")
		await page.wait_for_url(f"{a.base}/studio**", timeout=30000)
		check("choosing a password leads into Studio", True)
		await page.set_viewport_size({"width": 1280, "height": 900})
		await page.goto(f"{a.base}/studio/access")
		await page.get_by_text("A Studio Administrator can change your roles.").wait_for()
		check("a content editor doesn't see the people", await page.locator(".pc-list").count() == 0)
		status = await page.evaluate("fetch('/api/method/abenext_studio.api.people.get_people').then(r => r.status)")
		check("nor gets them from the server", status == 403, status)
		await page.goto(link)
		await page.get_by_text("already used").wait_for()
		check("the link works once", True)

		await admin.reload()
		await row.wait_for()
		check("the invitation counts as accepted", await row.get_by_text("not accepted yet").count() == 0)
		await row.get_by_role("button", name="Change the roles").click()
		await dlg.get_by_text("Website Publisher", exact=True).click()
		await dlg.get_by_role("button", name="Save").click()
		await row.get_by_text("Website Publisher").wait_for()
		await page.goto(f"{a.base}/studio/publish")
		can = await page.evaluate("fetch('/api/method/abenext_studio.api.shell.get_boot').then(r => r.json()).then(d => d.message.capabilities.publish)")
		check("new roles work at once", can is True, can)

		await admin.set_viewport_size({"width": 390, "height": 844})
		check("the list fits on a phone", not await admin.evaluate("document.documentElement.scrollWidth > innerWidth"))
		await row.scroll_into_view_if_needed()
		await admin.screenshot(path=f"{a.out}/people-phone.png")
		await row.get_by_role("button", name="Remove").click()
		await dlg.get_by_role("button", name="Remove access").click()
		await admin.locator(".sc-notice", has_text="can't open Studio any more").wait_for()
		check("they're gone from the list", await row.count() == 0)
		status = await page.evaluate("fetch('/api/method/abenext_studio.api.shell.get_boot').then(r => r.status)")
		check("and out of Studio straight away", status in (401, 403), status)
		check("no errors in the browser", not errors, errors)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--mails")
	ap.add_argument("--chrome")
	ap.add_argument("--out", default="e2e/output")
	sys.exit(asyncio.run(main(ap.parse_args())))
