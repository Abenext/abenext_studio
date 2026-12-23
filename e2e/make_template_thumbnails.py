"""Take a picture of each template's home page for the template library (packages/<id>/preview.webp, 960 x 600).

Usage: python3 e2e/make_template_thumbnails.py --base http://studio.localhost:8000
Run after changing a template, then commit the files. Needs the users from e2e/seed_users.py.
"""

import argparse
import io
import pathlib

from PIL import Image
from playwright.sync_api import sync_playwright

PACKAGES = pathlib.Path(__file__).resolve().parent.parent / "abenext_studio" / "packages"

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://studio.localhost:8000")
args = ap.parse_args()
with sync_playwright() as pw:
	browser = pw.chromium.launch()
	page = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce").new_page()
	page.request.post(f"{args.base}/api/method/login", form={"usr": "sana.admin@studio.test", "pwd": "Studio#Dev2026"})
	for folder in sorted(p for p in PACKAGES.iterdir() if (p / "manifest.json").exists()):
		page.goto(f"{args.base}/studio-preview/template/{folder.name}?page=home")
		page.wait_for_timeout(1200)
		shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
		shot.resize((960, 600), Image.LANCZOS).save(folder / "preview.webp", "WEBP", quality=82, method=6)
		print(folder.name, (folder / "preview.webp").stat().st_size // 1024, "KB")
	browser.close()
