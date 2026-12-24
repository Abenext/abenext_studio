"""Browser check: the owner's list of all customer websites, on the site where customers sign up.

Development only. Run seed_customers.py first; needs a running "long" worker and a mail server (or a stand-in):
    STUDIO_ADMIN_PASSWORD=… python e2e/customers_check.py --base http://start.sites.localhost:8007 --site bloom-1.sites.localhost
"""

import argparse
import asyncio
import os
import sys

from playwright.async_api import async_playwright

results = []


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:400]}" if detail and not ok else ""))


async def login(page, base, password):
	await page.goto(f"{base}/login")
	await page.fill("#login_email", "Administrator")
	await page.fill("#login_password", password)
	await page.click(".for-login .btn-login")
	await page.wait_for_url(lambda url: "/login" not in url)


async def main(a):
	os.makedirs(a.out, exist_ok=True)
	errors = []
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {}))
		ctx = await browser.new_context(viewport={"width": 1360, "height": 950}, timezone_id="Asia/Karachi")
		page = await ctx.new_page()
		page.on("pageerror", lambda e: errors.append(str(e)))
		await login(page, a.base, a.admin_password)
		await page.goto(f"{a.base}/studio")
		await page.click("nav >> text=Customers")
		row = page.locator(".cu-site", has=page.locator(f"text={a.site}")).first
		await row.wait_for(timeout=60000)
		check("the first visit looks at every site by itself", True)
		await page.wait_for_selector("text=/Seen just now/", timeout=60000)
		text = await row.inner_text()
		check("a customer nobody works with is noticed", "Nobody has worked in Studio for 45 days" in text, text)
		check("a waiting domain shows the command that connects it", f"bench --site {a.site} execute abenext_studio.domain.connect" in text and "e2e-bloom.example" in text, text)
		check("licence and use are shown", "Paid until" in text and "Enquiries in 30 days" in text, text)
		check("one command updates every website that is behind", "do bench --site $s execute abenext_studio.upgrade.run; done" in await page.locator(".cu-desk").inner_text())
		every = await page.locator(".cu-site").count()
		names = " ".join(await page.locator(".cu-site").all_inner_texts())
		check("spare sites and this site aren't customers", "spare-" not in names and "start.sites" not in names)
		await page.screenshot(path=f"{a.out}/customers.png", full_page=True)

		await page.fill(".cu-search input", a.site)
		check("the search finds one website", await page.locator(".cu-site").count() == 1)
		await page.fill(".cu-search input", "no such website")
		await page.wait_for_selector("text=No website matches.")
		await page.fill(".cu-search input", "")
		await page.click("text=/^Need attention/")
		some = await page.locator(".cu-site").count()
		check("the filter shows only what needs attention", 0 < some <= every and await page.locator(".cu-site:not(:has(.is-warning)):not(:has(.is-error))").count() == 0)

		await page.click("[aria-label='Approve Oak Bakery']")
		await page.wait_for_selector("text=Oak Bakery is approved")
		check("a request is approved here", "Approved, not created yet" in await page.locator(".cu-request", has_text="Oak Bakery").inner_text())
		await page.click("[aria-label='Decline Pine Studio']")
		await page.click("button:has-text('Decline request')")
		await page.wait_for_selector("text=Pine Studio is declined")
		check("a request is declined after a question", await page.locator(".cu-request", has_text="Pine Studio").count() == 0)

		await page.set_viewport_size({"width": 390, "height": 844})
		await page.wait_for_timeout(500)
		check("it fits on a phone", not await page.evaluate("document.documentElement.scrollWidth > innerWidth"))
		await page.screenshot(path=f"{a.out}/customers-phone.png")

		port = a.base.rsplit(":", 1)[-1]
		other = await (await browser.new_context()).new_page()
		await login_customer(other, f"http://{a.site}:{port}", a)
		check("a customer's site has no such menu", await other.locator("nav >> text=Licence").count() == 1 and await other.locator("nav >> text=Customers").count() == 0)
		status = await other.evaluate("fetch('/api/method/abenext_studio.api.customers.get_customers').then(r => r.status)")
		check("a customer's site refuses the list", status == 404, status)
		check("no errors in the browser", not errors, errors)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


async def login_customer(page, base, a):
	await page.goto(f"{base}/login")
	await page.fill("#login_email", a.customer)
	await page.fill("#login_password", a.customer_password)
	await page.click(".for-login .btn-login")
	await page.wait_for_url(lambda url: "/login" not in url)
	await page.goto(f"{base}/studio")
	await page.wait_for_selector("nav >> text=Licence")


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--site", required=True)
	ap.add_argument("--customer", required=True)
	ap.add_argument("--customer-password", default=os.environ.get("STUDIO_CUSTOMER_PASSWORD", ""))
	ap.add_argument("--admin-password", default=os.environ.get("STUDIO_ADMIN_PASSWORD", "admin"))
	ap.add_argument("--chrome")
	ap.add_argument("--out", default="e2e/output")
	sys.exit(asyncio.run(main(ap.parse_args())))
