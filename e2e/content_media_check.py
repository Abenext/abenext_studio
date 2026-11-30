"""Browser checks for Milestone 1.5: media library and collections, with desktop and phone screenshots.

Covers: uploading through the screen, describing an image, draft images reachable only with a Studio login,
standard collections, creating and approving records with an image, a collection detail page, collection
cards on the home page, publishing, and what visitors get (content-addressed images, approved records only,
one page per approved record).

Usage:
    python e2e/content_media_check.py --base http://studio.localhost:8000 [--chrome /usr/bin/google-chrome] [--out e2e/output]

Needs the Juniper Bakery sample and the users from e2e/seed_users.py. Uses synthetic images only.
"""

import argparse
import asyncio
import hashlib
import io
import os
import re
import sys
import tempfile
import time

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

ADMIN = ("Administrator", "admin")
CONTENT = ("ayesha.content@studio.test", "Studio#Dev2026")
DESIGNER = ("omar.designer@studio.test", "Studio#Dev2026")  # also Website Publisher
RUN = time.strftime("%H%M%S")
results = []


def check(name, ok, detail=""):
	results.append((name, bool(ok)))
	print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))


def make_images(folder):
	"""Synthetic, licence-free pictures: soft shapes on warm backgrounds."""
	specs = (
		("celebration-cakes.png", (1800, 1200), (252, 231, 239), (194, 13, 73)),
		("country-loaves.jpg", (2400, 1600), (245, 235, 220), (154, 58, 24)),
		("baking-classes.png", (1400, 1050), (230, 244, 236), (22, 120, 80)),
	)
	paths = []
	for name, (w, h), bg, fg in specs:
		im = Image.new("RGB", (w, h), bg)
		d = ImageDraw.Draw(im)
		for i in range(6):
			r = int(min(w, h) * (0.42 - i * 0.06))
			c = tuple(int(bg[k] + (fg[k] - bg[k]) * (0.25 + i * 0.13)) for k in range(3))
			d.ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), fill=c)
		d.rounded_rectangle(
			(w * 0.08, h * 0.72, w * 0.5, h * 0.82), radius=int(h * 0.03), fill=(255, 255, 255)
		)
		path = os.path.join(folder, name)
		im.save(path, "JPEG" if name.endswith(".jpg") else "PNG", quality=90)
		paths.append(path)
	return paths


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


async def token_of(page, base, path="/studio/media"):
	await page.goto(f"{base}{path}")
	await page.wait_for_load_state("networkidle")
	return await page.evaluate("window.csrf_token")


def watch_console(page):
	errors = []
	page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
	page.on("pageerror", lambda e: errors.append(str(e)))
	return errors


async def main(base, chrome, out, password):
	os.makedirs(out, exist_ok=True)
	admin_who = (ADMIN[0], password or ADMIN[1])
	tmp = tempfile.mkdtemp(prefix="studio-e2e-")
	images = make_images(tmp)
	async with async_playwright() as p:
		browser = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}))

		# ------------------------------------------------ admin: serving mode, standard collections, clean state
		admin = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(admin, base, admin_who)
		apage = await admin.new_page()
		at = await token_of(apage, base, "/studio/content")
		await api(
			admin,
			base,
			"abenext_studio.api.publish.set_public_routing",
			"POST",
			at,
			value="Studio pages and home page",
		)
		st, cols = await api(
			admin, base, "abenext_studio.api.content.install_standard_collections", "POST", at
		)
		keys = {c["key"] for c in (cols.get("message") or {}).get("collections", [])}
		check(
			"administrator adds the standard collections",
			st == 200 and keys >= {"studio.service", "studio.industry", "studio.case-study"},
			f"{st} {str(cols)[:300]}",
		)
		_, recs = await api(admin, base, "abenext_studio.api.content.list_records", key="studio.service")
		for r in recs["message"]["records"]:
			await api(
				admin,
				base,
				"abenext_studio.api.content.delete_record",
				"POST",
				at,
				key="studio.service",
				name=r["name"],
			)
		_, pages = await api(admin, base, "abenext_studio.api.pages.list_pages")
		home = next(p for p in pages["message"] if p["route"] == "/")
		_, full = await api(admin, base, "abenext_studio.api.pages.get_page", name=home["name"])
		keep = [s for s in full["message"]["sections"] if s["component"] != "collection.cards"]
		if len(keep) != len(full["message"]["sections"]):
			await api(
				admin,
				base,
				"abenext_studio.api.pages.save_page",
				"POST",
				at,
				name=home["name"],
				base_rev=full["message"]["draft_rev"],
				changes={"sections": keep},
			)

		# ------------------------------------------------ content editor: media library screen
		ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(ctx, base, CONTENT)
		page = await ctx.new_page()
		errors = watch_console(page)
		await page.goto(f"{base}/studio/media")
		await page.wait_for_selector(".ml-head")
		check(
			"media library opens for a Content Editor", await page.is_visible("h1:has-text('Media library')")
		)
		before = await page.locator(".ml-tile").count()
		await page.set_input_files(".ml-head__actions input[type=file]", images)
		await page.wait_for_selector(".ml-notice")
		await page.wait_for_function(f"document.querySelectorAll('.ml-tile').length >= {before + 3}")
		check("three images upload from the screen", await page.locator(".ml-tile").count() >= before + 3)
		check(
			"new images ask for alternative text",
			await page.locator(".ml-tile >> text=Needs alternative text").count() >= 3,
		)
		await page.set_input_files(
			".ml-head__actions input[type=file]",
			[os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed_users.py")],
		)
		await page.wait_for_selector(".ml-failed")
		check(
			"a file that isn't an image is refused with a reason",
			"isn't a JPEG" in (await page.inner_text(".ml-failed")),
		)
		_, lst = await api(ctx, base, "abenext_studio.api.media.list_assets")
		uploaded = {a["original_name"]: a for a in lst["message"]["assets"][:3]}
		check(
			"sizes are never larger than the original",
			sorted(s["width"] for s in uploaded["baking-classes.png"]["sizes"]) == [480, 960, 1400],
		)

		# describe each image in the drawer (first one through the screen)
		first = page.locator(".ml-tile").first
		await first.click()
		await page.wait_for_selector(".ml-form")
		await page.fill(".ml-form textarea >> nth=0", "Layered celebration cake with pink icing")
		await page.fill(".ml-form input[placeholder^='e.g. Photo']", "Studio sample illustration")
		await page.click(".ml-form button[type=submit]")
		await page.wait_for_selector(".ml-notice:has-text('Image details saved')")
		check("alternative text and credit save from the drawer", True)
		check("Content Editors can't archive or delete", not await page.is_visible(".ml-manage"))
		await page.screenshot(path=f"{out}/m15-media-drawer.png")
		await page.keyboard.press("Escape")
		await page.wait_for_timeout(300)
		check("Escape closes the drawer", not await page.is_visible(".ml-form"))
		ct = await page.evaluate("window.csrf_token")
		alts = {
			"country-loaves.jpg": "Two country loaves on a floured board",
			"baking-classes.png": "Bowls and dough on a class workbench",
			"celebration-cakes.png": "Layered celebration cake with pink icing",
		}
		names = {}
		for a in lst["message"]["assets"][:3]:
			names[a["original_name"]] = a["name"]
			await api(
				ctx,
				base,
				"abenext_studio.api.media.update_asset",
				"POST",
				ct,
				name=a["name"],
				changes={"alt": alts[a["original_name"]], "title": a["title"].replace("-", " ").title()},
			)
		await page.reload()
		await page.wait_for_selector(".ml-tile")
		await page.screenshot(path=f"{out}/m15-media-library.png", full_page=True)
		check("media library has no console errors", not errors, "; ".join(errors[:2]))

		# draft media: Studio login only
		cake = names["celebration-cakes.png"]
		r = await ctx.request.get(f"{base}/studio-preview/media/{cake}?w=960")
		check(
			"a Studio user sees a draft image size",
			r.status == 200 and r.headers.get("content-type", "").startswith("image/webp"),
		)
		check("draft images aren't cached publicly", "private" in r.headers.get("cache-control", ""))
		guest = await browser.new_context()
		g = await guest.request.get(f"{base}/studio-preview/media/{cake}?w=960")
		check("visitors can't open a draft image", g.status == 404)
		_, info = await api(ctx, base, "abenext_studio.api.media.get_asset", name=cake)
		original = info["message"]["original"]
		g = await guest.request.get(f"{base}{original}")
		check(
			"visitors can't open the private original",
			g.status in (401, 403, 404) and original.startswith("/private/files/"),
		)

		# ------------------------------------------------ content editor: records with images
		await page.goto(f"{base}/studio/content")
		await page.wait_for_selector(".ct-records")
		await page.click(".ct-collections button:has-text('Services')")
		await page.click("button:has-text('New service')")
		await page.wait_for_selector(".ct-form")
		await page.fill(".ct-form input >> nth=0", "Celebration cakes")
		await page.select_option(".ct-form select >> nth=0", "Approved")
		await page.locator(".ct-form textarea").first.fill(
			"Layered cakes for birthdays and weddings, made to order."
		)
		await page.click(".ct-image button:has-text('Choose image')")
		await page.wait_for_selector(".ct-picker button")
		await page.click(".ct-picker button:has-text('Celebration Cakes')")
		await page.wait_for_timeout(200)
		await page.locator(".ct-form textarea").last.fill(
			"<p>Tell us the date and the number of guests. We bake the sponge the day before and finish it on the morning.</p>"
		)
		await page.click(".ct-form button[type=submit]")
		await page.wait_for_selector(".ct-notice")
		check(
			"a record with an image is created from the screen",
			"will appear on the website" in await page.inner_text(".ct-notice"),
		)
		await page.screenshot(path=f"{out}/m15-record-editor.png")
		await page.keyboard.press("Escape")
		ct = await page.evaluate("window.csrf_token")
		await api(
			ctx,
			base,
			"abenext_studio.api.content.save_record",
			"POST",
			ct,
			key="studio.service",
			values={
				"title": "Country loaves",
				"studio_status": "Approved",
				"sort_order": 1,
				"summary": "Naturally leavened bread, baked every morning.",
				"image": names["country-loaves.jpg"],
				"body": "<p>Our everyday loaves rest for two days.</p>",
			},
		)
		await api(
			ctx,
			base,
			"abenext_studio.api.content.save_record",
			"POST",
			ct,
			key="studio.service",
			values={
				"title": "Baking classes",
				"studio_status": "Approved",
				"sort_order": 2,
				"summary": "Saturday morning classes for small groups.",
				"image": names["baking-classes.png"],
			},
		)
		await api(
			ctx,
			base,
			"abenext_studio.api.content.save_record",
			"POST",
			ct,
			key="studio.service",
			values={
				"title": "Wholesale orders",
				"studio_status": "Draft",
				"sort_order": 3,
				"summary": "Not announced yet.",
			},
		)
		await page.reload()
		await page.wait_for_selector(".ct-table tbody tr")
		rows = await page.locator(".ct-table tbody tr").count()
		check("the records list shows every record", rows == 4, str(rows))
		await page.screenshot(path=f"{out}/m15-content.png", full_page=True)

		# ------------------------------------------------ designer/publisher: detail page, home section, publish
		des = await browser.new_context(viewport={"width": 1440, "height": 900})
		await login(des, base, DESIGNER)
		dpage = await des.new_page()
		derrors = watch_console(dpage)
		dt = await token_of(dpage, base, "/studio/content")
		_, cols = await api(des, base, "abenext_studio.api.content.get_collections")
		svc = next(c for c in cols["message"]["collections"] if c["key"] == "studio.service")
		if not svc["detail_page"]:
			st, created = await api(
				des,
				base,
				"abenext_studio.api.content.create_detail_page",
				"POST",
				dt,
				key="studio.service",
				route="/services/{slug}",
			)
			check("a designer creates the services detail page", st == 200, str(created)[:200])
			detail = created["message"]
		else:
			_, d = await api(des, base, "abenext_studio.api.pages.get_page", name=svc["detail_page"]["name"])
			detail = d["message"]
		if detail["status"] != "Included":
			await api(
				des,
				base,
				"abenext_studio.api.pages.save_page",
				"POST",
				dt,
				name=detail["name"],
				base_rev=detail["draft_rev"],
				changes={"status": "Included"},
			)
		_, hp = await api(des, base, "abenext_studio.api.pages.get_page", name=home["name"])
		st, added = await api(
			des,
			base,
			"abenext_studio.api.components.add_section",
			"POST",
			dt,
			page=home["name"],
			base_rev=hp["message"]["draft_rev"],
			component="collection.cards",
			position=3,
		)
		check("collection cards are added to the home page", st == 200, str(added)[:200])
		await dpage.goto(f"{base}/studio/content")
		await dpage.wait_for_selector(".ct-route")
		check(
			"the content screen shows the record page address",
			"/services/{slug}" in await dpage.inner_text(".ct-route"),
		)
		st, pub = await api(
			des, base, "abenext_studio.api.publish.publish", "POST", dt, note=f"1.5 browser check {RUN}"
		)
		check("the website publishes with collections and media", st == 200, str(pub)[:300])
		check("the shell has no console errors for designers", not derrors, "; ".join(derrors[:2]))

		# ------------------------------------------------ visitors
		gpage = await guest.new_page()
		gerrors = watch_console(gpage)
		resp = await gpage.goto(f"{base}/")
		html = await resp.text()
		check(
			"the home page shows the approved services",
			all(t in html for t in ("Celebration cakes", "Country loaves", "Baking classes")),
		)
		check(
			"draft records aren't published",
			"Wholesale orders" not in html and "Draft: not published" not in html,
		)
		check("cards link to each record's page", 'href="/services/celebration-cakes"' in html)
		check("nothing public points at draft media", "/studio-preview/" not in html)
		shas = set(re.findall(r"/files/studio/a/([0-9a-f]{64})\.webp", html))
		check("published images are content-addressed WebP files", len(shas) >= 6, str(len(shas)))
		sample = sorted(shas)[0]
		r = await guest.request.get(f"{base}/files/studio/a/{sample}.webp")
		check(
			"a published image is public and matches its address",
			r.status == 200 and hashlib.sha256(await r.body()).hexdigest() == sample,
		)
		check(
			"the published image has a srcset and alt text",
			'alt="Layered celebration cake with pink icing"' in html and "srcset=" in html,
		)
		await gpage.wait_for_timeout(1500)
		section = gpage.locator(".stu-c-collection-cards").first
		await section.scroll_into_view_if_needed()
		await gpage.wait_for_timeout(1400)
		await section.screenshot(path=f"{out}/m15-public-collection.png")
		resp = await gpage.goto(f"{base}/services/celebration-cakes")
		dhtml = await resp.text()
		check(
			"each approved record has its own page",
			resp.status == 200 and "<h1" in dhtml and "We bake the sponge" in dhtml,
		)
		check("the record page title names the record", "<title>Celebration cakes · " in dhtml)
		await gpage.wait_for_timeout(1500)
		await gpage.screenshot(path=f"{out}/m15-public-detail.png", full_page=True)
		r = await guest.request.get(f"{base}/services/wholesale-orders")
		check("draft records get no page", r.status == 404)
		check("public pages have no console errors", not gerrors, "; ".join(gerrors[:2]))

		# ------------------------------------------------ phone
		phone = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
		ppage = await phone.new_page()
		await ppage.goto(f"{base}/services/celebration-cakes")
		await ppage.wait_for_timeout(1500)
		await ppage.screenshot(path=f"{out}/m15-public-detail-phone.png", full_page=True)
		overflow = await ppage.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
		check("record pages fit a phone screen", not overflow)
		await ppage.goto(f"{base}/")
		sec = ppage.locator(".stu-c-collection-cards").first
		await sec.scroll_into_view_if_needed()
		await ppage.wait_for_timeout(1400)
		await sec.screenshot(path=f"{out}/m15-public-collection-phone.png")
		pe = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
		await login(pe, base, CONTENT)
		pp = await pe.new_page()
		await pp.goto(f"{base}/studio/media")
		await pp.wait_for_selector(".ml-tile")
		await pp.screenshot(path=f"{out}/m15-media-phone.png", full_page=True)
		overflow = await pp.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
		check("the media library fits a phone screen", not overflow)
		await pp.goto(f"{base}/studio/content")
		await pp.wait_for_selector(".ct-table tbody tr")
		await pp.screenshot(path=f"{out}/m15-content-phone.png", full_page=True)
		overflow = await pp.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
		check("the content screen fits a phone screen", not overflow)

		await browser.close()
	passed = sum(1 for _n, ok in results if ok)
	print(f"\n{passed}/{len(results)} checks passed")
	return passed == len(results)


if __name__ == "__main__":
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--chrome", default=None)
	ap.add_argument("--out", default="e2e/output")
	ap.add_argument("--password", default=os.environ.get("STUDIO_ADMIN_PASSWORD"))
	a = ap.parse_args()
	sys.exit(0 if asyncio.run(main(a.base, a.chrome, a.out, a.password)) else 1)
