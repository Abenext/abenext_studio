"""Browser check: a customer asks for a domain, sets the DNS, the owner's command connects it, the website answers there.

Development only: a customer's site with a website, served by nginx and gunicorn, a stand-in certificate authority, and
Studio Settings → server addresses set to this computer. The commands are given as arguments:
    python e2e/own_domain_check.py --base https://shop.sites.localhost --user … --password … --domain shop.example \
        --dns-cmd 'point {domain} here' --connect-cmd 'connect {domain}'
"""

import argparse
import asyncio
import os
import subprocess
import sys

from playwright.async_api import async_playwright

results, errors = [], []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


def run(command, domain):
	return subprocess.run(command.format(domain=domain), shell=True, capture_output=True, text=True).stdout


async def main(a):
	os.makedirs(a.out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1440, "height": 950}, ignore_https_errors=True, reduced_motion="reduce")
		page = await ctx.new_page()
		page.on("pageerror", lambda e: errors.append(str(e)))
		await page.goto(f"{a.base}/login")
		await page.fill("#login_email", a.user)
		await page.fill("#login_password", a.password)
		await page.click(".for-login .btn-login")
		await page.wait_for_url(lambda url: "/login" not in url)
		await page.goto(f"{a.base}/studio/publish")
		await page.get_by_role("button", name="Connect your domain").click()
		dlg = page.get_by_role("dialog")
		await dlg.get_by_label("Your domain").fill("not a domain")
		await dlg.get_by_role("button", name="Continue").click()
		await dlg.get_by_text("isn't a domain name").wait_for()
		check("a wrong name is explained", True)
		await dlg.get_by_label("Your domain").fill(f"https://{a.domain}/")
		await dlg.get_by_role("button", name="Continue").click()
		await dlg.get_by_text("Doesn't point anywhere yet.").first.wait_for()
		check("the DNS records are shown", await dlg.locator("tbody tr").count() == 2)
		await page.screenshot(path=f"{a.out}/domain-dns.png")
		run(a.dns_cmd, a.domain)
		await dlg.get_by_role("button", name="Look again").click()
		await dlg.get_by_text("Ready for this").wait_for()
		check("Studio sees when the DNS is right", True)
		await dlg.get_by_role("button", name="Close", exact=True).last.click()
		await page.get_by_text("it's connected soon").wait_for()

		said = run(a.connect_cmd, a.domain)
		check("the owner's one command connects it", '"connected": true' in said and "look_at" not in said, said[-600:])
		await page.reload()
		await page.locator(".dc-main", has_text=a.domain).wait_for()
		check("it's the website's main address now", True)
		await page.screenshot(path=f"{a.out}/domain-done.png")
		await page.set_viewport_size({"width": 390, "height": 844})
		await page.wait_for_timeout(700)  # the navigation moves away
		await page.locator(".dc-main").scroll_into_view_if_needed()
		await page.screenshot(path=f"{a.out}/domain-phone.png")
		check("it fits on a phone", not await page.evaluate("document.documentElement.scrollWidth > innerWidth"))

		visitor = await (await browser.new_context(ignore_https_errors=True)).new_page()
		r = await visitor.goto(f"http://{a.domain}/login")
		check("visitors arrive over a secure connection", visitor.url.startswith(f"https://{a.domain}/login") and r.status == 200, visitor.url)
		r = await visitor.goto(f"{a.base}/login")
		check("the first address keeps working", r.status == 200)
		check("no errors in the browser", not errors, errors)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	for name in ("base", "user", "password", "domain", "dns-cmd", "connect-cmd"):
		ap.add_argument(f"--{name}", required=True)
	ap.add_argument("--chrome")
	ap.add_argument("--out", default="e2e/output")
	sys.exit(asyncio.run(main(ap.parse_args())))
