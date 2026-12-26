"""Browser check: the published Stitch website, its quote form with artwork, and the enquiry in Studio.

Run seed_stitch.py first; needs the users from seed_users.py.
    python e2e/stitch_check.py --base http://studio-fresh.localhost:8004
"""

import argparse
import asyncio
import io
import os
import sys

from PIL import Image
from playwright.async_api import async_playwright

results = []
PASSWORD = "Studio#Dev2026"


def check(name, ok, detail=""):
	results.append(bool(ok))
	print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:300]}" if detail and not ok else ""))


def picture():
	out = io.BytesIO()
	Image.new("RGB", (300, 200), "#a43e29").save(out, "PNG")
	return out.getvalue()


async def fill(page, email):
	await page.fill("[name=full_name]", "Hina Aslam")
	await page.fill("[name=email]", email)
	await page.fill("[name=q2]", "250")
	await page.select_option("[name=q4]", "Iron-on")


async def main(a):
	os.makedirs(a.out, exist_ok=True)
	errors = []
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {}))
		page = await (await browser.new_context(viewport={"width": 1440, "height": 900})).new_page()
		page.on("pageerror", lambda e: errors.append(str(e)))
		page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "417" not in m.text else None)
		for path in ("/", "/products", "/backing-options", "/how-to-order", "/gallery", "/quote", "/products/pvc-patches"):
			r = await page.goto(a.base + path)
			broken = await page.evaluate("[...document.images].filter(i => i.complete && !i.naturalWidth).length")
			check(f"{path} opens with one main heading and its pictures", r.status == 200 and await page.locator("h1").count() == 1 and broken == 0, (r.status, broken))
		await page.goto(a.base + "/")
		links = await page.eval_on_selector_all("a[href^='/']", "els => [...new Set(els.map(e => e.getAttribute('href').split('#')[0]))]")
		bad = [h for h in links if h and (await page.request.get(a.base + h)).status != 200]
		check("every link on the home page leads somewhere", not bad, bad)

		await page.goto(a.base + "/products/pvc-patches")
		await page.click("text=Ask for a quote")
		await page.wait_for_url("**/quote**")
		check("the form knows which product it's about", await page.input_value("[name=q1]") == "PVC patches", await page.input_value("[name=q1]"))
		await fill(page, "hina@example.com")
		await page.set_input_files("[name=files]", [{"name": "page.html", "mimeType": "text/html", "buffer": b"<html>"}])
		await page.click("button[type=submit]")
		await page.wait_for_selector(".stu-c-form-enquiry__error.is-shown")
		check("a web page isn't accepted as artwork", "page.html" in await page.inner_text(".stu-c-form-enquiry__error"))
		await page.set_input_files("[name=files]", [{"name": "Our logo.png", "mimeType": "image/png", "buffer": picture()}, {"name": "cap.dst", "mimeType": "application/octet-stream", "buffer": b"LA:cap" + b" " * 506}])
		await page.click("button[type=submit]")
		await page.wait_for_selector(".stu-c-form-enquiry__done.is-shown")
		check("the request is sent with two files and no message", True)

		plain = await (await browser.new_context(java_script_enabled=False)).new_page()
		await plain.goto(a.base + "/quote")
		await fill(plain, "nojs@example.com")
		await plain.select_option("[name=q1]", "Name tapes")
		await plain.set_input_files("[name=files]", [{"name": "sketch.png", "mimeType": "image/png", "buffer": picture()}])
		await plain.click("button[type=submit]")
		await plain.wait_for_url("**-sent")
		check("it works without JavaScript too", await plain.locator(".stu-c-form-enquiry__done").is_visible())

		ctx = await browser.new_context(viewport={"width": 1440, "height": 950}, accept_downloads=True)
		inbox = await ctx.new_page()
		await inbox.request.post(f"{a.base}/api/method/login", form={"usr": "ayesha.content@studio.test", "pwd": PASSWORD})
		await inbox.goto(a.base + "/studio/enquiries")
		await inbox.locator(".en-row", has_text="interested in: PVC patches").first.click()
		await inbox.wait_for_selector(".en-files a")
		text = await inbox.inner_text(".en-main")
		check("Studio shows the answers and files", all(t in text for t in ("PVC patches", "250", "Iron-on", "Our logo.png", "cap.dst")), text)
		await inbox.screenshot(path=f"{a.out}/stitch-enquiry.png")
		href = await inbox.get_attribute(".en-files a >> nth=0", "href")
		async with inbox.expect_download() as d:
			await inbox.click(".en-files a >> nth=0")
		got = await d.value
		check("a file is downloaded, not opened", got.suggested_filename == "Our logo.png" and open(await got.path(), "rb").read() == picture(), got.suggested_filename)
		check("visitors can't get the file", (await page.request.get(a.base + href)).status in (401, 403))
		phone = await (await browser.new_context(viewport={"width": 390, "height": 844})).new_page()
		for path in ("/", "/quote", "/gallery", "/backing-options"):
			await phone.goto(a.base + path)
			check(f"{path} fits on a phone", not await phone.evaluate("document.documentElement.scrollWidth > innerWidth"))
		check("no errors in the browser", not errors, errors)
		await browser.close()
	print(f"\n{sum(results)}/{len(results)} passed")
	return 0 if all(results) else 1


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--chrome")
	ap.add_argument("--out", default="e2e/output")
	sys.exit(asyncio.run(main(ap.parse_args())))
