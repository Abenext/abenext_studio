"""Browser check: a customer signs up, is approved, enters an activation code and gets a website of their own.

Development only. Needs a bench served by host name, a sign-up site with a spare site and rules "I approve each
customer first" and "An activation code is needed", a mail server that writes each email as a JSON line to a file,
and a command that prints an activation code for a site:
    STUDIO_ADMIN_PASSWORD=… python e2e/signup_check.py --base http://start.sites.localhost:8007 --domain sites.localhost \
        --mails /tmp/mails.jsonl --code-cmd '/tmp/code.sh {site}'
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time

from playwright.async_api import async_playwright

results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


async def mail(path, to, subject, seen):
	for _ in range(40):
		with open(path) as f:
			rows = [json.loads(line) for line in f][seen:]
		for row in rows:
			if to in row["to"] and subject in row["subject"]:
				return row["text"]
		await asyncio.sleep(0.5)
	raise AssertionError(f"no email “{subject}” to {to}")


def link(text):
	return re.search(r"https?://\S+/studio-signup/[\w-]+", text).group()


async def main(a):
	os.makedirs(a.out, exist_ok=True)
	address = f"bloom-{int(time.time()) % 100000}"
	site, email = f"{address}.{a.domain}", f"{address}@example.com"
	port = a.base.rsplit(":", 1)[-1]
	home = f"{a.base.split('://')[0]}://{site}:{port}"
	seen = sum(1 for _ in open(a.mails))
	errors = []
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, timezone_id="Asia/Dubai", ignore_https_errors=a.insecure)
		page = await ctx.new_page()
		page.on("pageerror", lambda e: errors.append(str(e)))
		await page.goto(f"{a.base}/studio-signup")
		await page.fill("#business", "Bloom Prints")
		check("the address is suggested from the name", await page.input_value("#address") == "bloom-prints")
		await page.fill("#address", "login")
		await page.wait_for_selector("text=This address can't be used")
		await page.fill("#address", address)
		await page.wait_for_selector("text=This address is free")
		check("the address is checked while typing", True)
		await page.fill("#person", "Amira Khan")
		await page.fill("#email", email)
		await page.click("button")
		await page.wait_for_selector(".su-error:has-text(\"Agree to the privacy policy\")")
		check("without agreeing nothing is sent", True)
		await page.check("[name=agree]")
		await page.screenshot(path=f"{a.out}/signup-form.png")
		await page.click("button")
		await page.wait_for_selector("text=Check your email")
		other = await ctx.new_page()

		async def status(url):  # through the browser, which knows that every *.localhost is this computer
			return (await other.goto(url)).status

		check("nothing exists before the email is confirmed", await status(home) == 404)

		await page.goto(link(await mail(a.mails, email, "Confirm your email", seen)))
		await page.click("button:has-text('Confirm')")
		await page.wait_for_selector("text=we're on it")
		check("the request waits for approval", True)
		again = await page.evaluate("fetch('/api/method/abenext_studio.api.signup.create', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({token: window.su.token})}).then(r => r.status)")
		check("it can't be created without approval", again == 417, again)

		office = await browser.new_context(ignore_https_errors=a.insecure)
		desk = await office.new_page()
		await desk.goto(f"{a.base}/login")
		await desk.fill("#login_email", "Administrator")
		await desk.fill("#login_password", a.admin_password)
		await desk.click(".for-login .btn-login")
		await desk.wait_for_url(lambda url: "/login" not in url)
		text = await mail(a.mails, "owner@example.com", "New website request", seen)
		await desk.goto(re.search(r"https?://\S+/app/studio-sign-up/\w+", text).group())
		await desk.click("button:has-text('Approve')")
		await desk.wait_for_selector(".indicator-pill:has-text('Approved')")
		check("the owner approves it in Desk", True)
		await desk.screenshot(path=f"{a.out}/signup-desk.png")

		await page.goto(link(await mail(a.mails, email, "approved", seen)))
		await page.fill("#code", "ABX-STUD-0000-0000-0000")
		await page.click("button")
		await page.wait_for_selector(".su-error:has-text(\"This activation code isn't valid\")", timeout=60000)
		check("a wrong code is explained", True)
		await page.fill("#code", "")
		await page.click("button")
		await page.wait_for_selector(".su-error:has-text(\"Enter your activation code\")", timeout=60000)
		check("a wrong code first doesn't open a way around the code", True)
		code = subprocess.run(a.code_cmd.format(site=site), shell=True, capture_output=True, text=True, check=True).stdout.strip().split("\n")[-1]
		await page.fill("#code", code)
		await page.screenshot(path=f"{a.out}/signup-code.png")
		t = time.time()
		await page.click("button")
		await page.wait_for_url(f"{home}/update-password**", timeout=90000)
		print(f"     created in {time.time() - t:.1f} s")
		await page.locator("#new_password").press_sequentially("Bloom#Garden-2026", delay=20)
		await page.locator("#confirm_password").press_sequentially("Bloom#Garden-2026", delay=20)
		await page.screenshot(path=f"{a.out}/signup-password.png")
		await page.click("#update")
		await page.wait_for_url(f"{home}/studio**", timeout=30000)
		check("choosing a password leads into Studio on their own site", True)
		await page.goto(f"{home}/studio/start")
		await page.wait_for_selector("text=Choose")
		await page.wait_for_timeout(1500)
		await page.screenshot(path=f"{a.out}/signup-start.png")

		async def api(method, post=False, **kw):
			return await page.evaluate(
				"""async ([method, post, kw]) => {
					const r = await fetch(`/api/method/abenext_studio.api.${method}`, post ? { method: "POST", headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": window.csrf_token }, body: JSON.stringify(kw) } : {});
					return [r.status, (await r.json()).message];
				}""",
				[method, post, kw],
			)

		_s, state = await api("start.get_start")
		business = state["state"]["data"].get("business") or {}
		check("the name and email are already filled in", business.get("name") == "Bloom Prints" and business.get("email") == email, business)
		_s, boot = await api("shell.get_boot")
		check("the licence is active on the new site", boot["licence"]["state"] == "active", boot["licence"])
		check("the time zone is the customer's", boot["environment"]["time_zone"] == "Asia/Dubai", boot["environment"])
		rev = state["state"]["rev"]
		s, state = await api("start.save_step", post=True, base_rev=rev, step="template", data={"id": "canvas"})
		s, made = await api("start.create_draft", post=True)
		check("the customer creates the draft website", s == 200 and made.get("website"), (s, made))
		check("the customer isn't the site's system manager", await status(f"{home}/api/resource/System%20Settings/System%20Settings") == 403)
		check("their login means nothing on the sign-up site", await status(f"{a.base}/api/method/abenext_studio.api.shell.get_boot") == 403)
		check("their site has no sign-up page", await status(f"{home}/studio-signup") == 404)

		phone = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, ignore_https_errors=a.insecure)
		small = await phone.new_page()
		await small.goto(f"{a.base}/studio-signup")
		wide = await small.evaluate("document.documentElement.scrollWidth > innerWidth")
		await small.screenshot(path=f"{a.out}/signup-phone.png")
		check("the form fits on a phone", not wide)
		check("no errors in the browser", not errors, errors)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--domain", required=True)
	ap.add_argument("--mails", required=True)
	ap.add_argument("--code-cmd", required=True)
	ap.add_argument("--admin-password", default=os.environ.get("STUDIO_ADMIN_PASSWORD", "admin"))
	ap.add_argument("--chrome")
	ap.add_argument("--insecure", action="store_true", help="accept a home-made certificate")
	ap.add_argument("--out", default="e2e/output")
	sys.exit(asyncio.run(main(ap.parse_args())))
