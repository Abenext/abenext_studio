"""Render each engine component with its default content and save a library thumbnail (preview.webp).

Thumbnails come from the real renderer with the engine's neutral default theme, so they always match
what the component looks like. Run after changing a component, then commit the new preview.webp files:

	python3 e2e/make_component_previews.py --base http://studio.localhost:8000
"""

import argparse
import io
import pathlib

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMPONENTS = ROOT / "abenext_studio" / "components"
CANVAS = (1280, 800)
THUMB = (640, 400)


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default="http://studio.localhost:8000")
	ap.add_argument("--user", default="Administrator")
	ap.add_argument("--password", default="admin")
	ap.add_argument("--chrome", default="/usr/bin/google-chrome")
	ap.add_argument("--only", default="", help="component ids, separated by commas")
	args = ap.parse_args()
	ap_ids = [i for i in args.only.split(",") if i]
	ids = ap_ids or sorted(p.name for p in COMPONENTS.iterdir() if (p / "component.json").exists())
	with sync_playwright() as pw:
		browser = pw.chromium.launch(executable_path=args.chrome, args=["--no-sandbox"])
		ctx = browser.new_context(viewport={"width": CANVAS[0], "height": CANVAS[1]}, reduced_motion="reduce")
		page = ctx.new_page()
		page.request.post(f"{args.base}/api/method/login", data={"usr": args.user, "pwd": args.password})
		for cid in ids:
			page.goto(f"{args.base}/studio-preview/component/{cid}?theme=default")
			page.wait_for_timeout(300)
			el = page.locator("[data-stu-section]").first
			shot = Image.open(io.BytesIO(el.screenshot())).convert("RGB")
			canvas = Image.new("RGB", CANVAS, (241, 244, 248))
			if (
				shot.height < CANVAS[1] * 0.45
			):  # short components: header at the top, footer at the bottom, others centred
				h = min(shot.height, CANVAS[1])
				y = 0 if "header" in cid else CANVAS[1] - h if "footer" in cid else (CANVAS[1] - h) // 2
				canvas.paste(shot.crop((0, 0, CANVAS[0], min(shot.height, CANVAS[1]))), (0, y))
			else:
				canvas.paste(shot.crop((0, 0, CANVAS[0], min(shot.height, CANVAS[1]))), (0, 0))
			out = COMPONENTS / cid / "preview.webp"
			canvas.resize(THUMB, Image.LANCZOS).save(out, "WEBP", quality=82, method=6)
			print(f"{cid}: {out.stat().st_size // 1024} KB")
		browser.close()


if __name__ == "__main__":
	main()
