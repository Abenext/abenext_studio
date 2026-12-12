"""Browser checks for the enquiry form (milestone 1.6c): a published page with form.enquiry, sent by a visitor
with and without JavaScript, field checks, the honeypot, and desktop and phone screenshots.

Usage:
    python e2e/forms_check.py --base http://studio.localhost:8000 [--chrome /usr/bin/google-chrome] [--out e2e/output]

Publishes the current Studio website with an extra page at /talk-to-us and sets public routing to at least
"Studio pages". Run it on a development site.
"""

import argparse
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

ADMIN = ("Administrator", "admin")
ROUTE = "/talk-to-us"
results = []


def check(name, ok, detail=""):
	results.append((name, bool(ok)))
	print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))


async def call(ctx, base, method, http="GET", token="", **kw):
	url = f"{base}/api/method/{method}"
	if http == "GET":
		r = await ctx.request.get(url, params=kw)
	else:
		r = await ctx.request.post(url, data=kw, headers={"X-Frappe-CSRF-Token": token})
	try:
		return r.status, (await r.json()).get("message")
	except Exception:
		return r.status, None


async def setup(browser, base):
	ctx = await browser.new_context()
	await ctx.request.post(f"{base}/api/method/login", form={"usr": ADMIN[0], "pwd": ADMIN[1]})
	page = await ctx.new_page()
	await page.goto(f"{base}/studio/pages")
	await page.wait_for_load_state("networkidle")
	token = await page.evaluate("window.csrf_token")
	_s, pages = await call(ctx, base, "abenext_studio.api.pages.list_pages")
	for home in [p for p in pages or [] if p.get("is_home") and not p.get("section_count")]:
		_s, hd = await call(ctx, base, "abenext_studio.api.pages.get_page", name=home["name"])
		await call(
			ctx, base, "abenext_studio.api.pages.save_page", "POST", token,
			name=home["name"], base_rev=hd["draft_rev"], changes=json.dumps({"sections": [{"component": "content.rich-text"}]}),
		)  # fmt: skip
	existing = next((p for p in pages or [] if p.get("route") == ROUTE), None)
	if existing:
		name = existing["name"]
	else:
		_s, created = await call(ctx, base, "abenext_studio.api.pages.create_page", "POST", token, title="Talk to us", route=ROUTE)
		name = created["name"]
	_s, doc = await call(ctx, base, "abenext_studio.api.pages.get_page", name=name)
	sections = [
		{
			"component": "form.enquiry",
			"props": {
				"eyebrow": "Talk to us",
				"heading": "Tell us about your business",
				"lead": "Share what you need and our team will reply within one working day.",
				"interests": [{"label": "ERPNext implementation"}, {"label": "Support and training"}, {"label": "Abenext products"}],
			},
		}
	]
	s, saved = await call(
		ctx, base, "abenext_studio.api.pages.save_page", "POST", token,
		name=name, base_rev=doc["draft_rev"], changes=json.dumps({"sections": sections, "status": "Included"}),
	)  # fmt: skip
	check("page with the form saved", s == 200 and not (saved or {}).get("errors"), f"{s} {saved}"[:300])
	_s, info = await call(ctx, base, "abenext_studio.api.publish.get_status")
	if (info or {}).get("routing", "Off") == "Off":
		await call(ctx, base, "abenext_studio.api.publish.set_public_routing", "POST", token, value="Studio pages")
	s, pub = await call(ctx, base, "abenext_studio.api.publish.publish", "POST", token, note="Enquiry form check")
	check("website published", s == 200, f"{s} {pub}"[:300])
	await ctx.close()
	return name


async def count_enquiries(browser, base, email):
	ctx = await browser.new_context()
	await ctx.request.post(f"{base}/api/method/login", form={"usr": ADMIN[0], "pwd": ADMIN[1]})
	r = await ctx.request.get(
		f"{base}/api/resource/Studio Enquiry",
		params={"filters": json.dumps([["email", "=", email]]), "fields": json.dumps(["name", "lead", "page_route"])},
	)
	rows = (await r.json()).get("data", [])
	await ctx.close()
	return rows


async def fill(page, email, honeypot=False):
	await page.fill("input[name=full_name]", "Ayesha Khan")
	await page.fill("input[name=email]", email)
	if await page.locator("input[name=company]").count():
		await page.fill("input[name=company]", "Example Traders")
	await page.select_option("select[name=interest]", "Support and training")
	await page.fill("textarea[name=message]", "We run three branches and need help with month-end closing.")
	if honeypot:
		await page.evaluate("document.querySelector('input[name=url]').value = 'http://spam.example'")


async def main(args):
	os.makedirs(args.out, exist_ok=True)
	async with async_playwright() as p:
		browser = await p.chromium.launch(executable_path=args.chrome) if args.chrome else await p.chromium.launch()
		await setup(browser, args.base)

		# ---------------------------------------------- visitor with JavaScript, desktop
		ctx = await browser.new_context(viewport={"width": 1366, "height": 900})
		page = await ctx.new_page()
		errors = []
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
		r = await page.goto(args.base + ROUTE)
		check("published form page is served", r.status == 200, str(r.status))
		await page.wait_for_selector("form[data-stu-form]")
		await page.wait_for_timeout(800)
		await page.screenshot(path=f"{args.out}/form-enquiry-desktop.png", full_page=True)

		await page.click("form[data-stu-form] button[type=submit]")
		await page.wait_for_timeout(300)
		check("empty form shows the field message", await page.locator(".stu-c-form-enquiry__error.is-shown").count() == 1)
		check("missing fields are marked", await page.locator("[aria-invalid=true]").count() >= 3)

		email = f"visitor-{os.getpid()}@example.com"
		await fill(page, "not-an-email")
		await page.click("form[data-stu-form] button[type=submit]")
		await page.wait_for_timeout(300)
		check("bad email is caught in the browser", await page.locator("input[name=email][aria-invalid=true]").count() == 1)

		await fill(page, email)
		await page.click("form[data-stu-form] button[type=submit]")
		await page.wait_for_selector(".stu-c-form-enquiry__done.is-shown", timeout=8000)
		check("visitor sees the thank-you message", True)
		check("form is cleared after sending", await page.input_value("input[name=email]") == "")
		await page.screenshot(path=f"{args.out}/form-enquiry-sent-desktop.png")
		check("no script errors", not [e for e in errors if "Content Security Policy" in e or "Uncaught" in e], "; ".join(errors)[:300])
		rows = await count_enquiries(browser, args.base, email)
		check("enquiry saved with the page route", len(rows) == 1 and rows[0]["page_route"] == ROUTE, str(rows))
		check("enquiry linked to a Lead", bool(rows and rows[0].get("lead")), str(rows))
		await ctx.close()

		# ---------------------------------------------- honeypot: looks sent, saves nothing
		ctx = await browser.new_context()
		page = await ctx.new_page()
		await page.goto(args.base + ROUTE)
		bot = f"bot-{os.getpid()}@example.com"
		await fill(page, bot, honeypot=True)
		await page.click("form[data-stu-form] button[type=submit]")
		await page.wait_for_selector(".stu-c-form-enquiry__done.is-shown", timeout=8000)
		check("honeypot submission is not saved", not await count_enquiries(browser, args.base, bot))
		await ctx.close()

		# ---------------------------------------------- visitor without JavaScript, phone
		ctx = await browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844}, is_mobile=True)
		page = await ctx.new_page()
		await page.goto(args.base + ROUTE)
		email2 = f"nojs-{os.getpid()}@example.com"
		await fill(page, email2)
		# pressing Enter in a field submits the form the same way a tap on the button does
		await page.press("input[name=email]", "Enter", no_wait_after=True)
		await page.wait_for_url("**/*-sent", timeout=10000)
		check("without JavaScript the visitor returns to the page", page.url.split("#")[0].endswith(ROUTE), page.url)
		check("and lands on the thank-you message", page.url.endswith("-sent"), page.url)
		check("thank-you panel visible without JavaScript", await page.locator(".stu-c-form-enquiry__done").is_visible())
		await page.screenshot(path=f"{args.out}/form-enquiry-sent-phone.png")
		check("no-JavaScript enquiry saved", len(await count_enquiries(browser, args.base, email2)) == 1)
		await ctx.close()

		ctx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
		page = await ctx.new_page()
		await page.goto(args.base + ROUTE)
		await page.wait_for_timeout(800)
		await page.screenshot(path=f"{args.out}/form-enquiry-phone.png", full_page=True)
		check("no sideways scrolling on a phone", not await page.evaluate("document.documentElement.scrollWidth > window.innerWidth"))
		await ctx.close()
		await browser.close()

	failed = [n for n, ok in results if not ok]
	print(f"\n{len(results) - len(failed)}/{len(results)} passed")
	sys.exit(1 if failed else 0)


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome")
	ap.add_argument("--out", default="e2e/output")
	asyncio.run(main(ap.parse_args()))
