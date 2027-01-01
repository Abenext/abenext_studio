"""Shared helpers for the template pictures: original drawings by Abenext, written as SVG and saved as WebP.

Packages take WebP, PNG or JPEG only, so each drawing is rendered with Chromium and saved into packages/<id>/media/.
"""

import io
import math
import pathlib

from PIL import Image
from playwright.sync_api import sync_playwright

PACKAGES = pathlib.Path(__file__).resolve().parents[2] / "abenext_studio" / "packages"

DEFS = """<defs>
<filter id="sh" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="14" stdDeviation="16" flood-color="#000" flood-opacity=".28"/></filter>
<filter id="ss" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="5" stdDeviation="6" flood-color="#000" flood-opacity=".25"/></filter>
<filter id="blur" x="-150%" y="-150%" width="400%" height="400%"><feGaussianBlur stdDeviation="46"/></filter>
<filter id="b60" x="-20%" y="-40%" width="140%" height="180%"><feGaussianBlur stdDeviation="60"/></filter>
<filter id="b8" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="9"/></filter>
<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="3" seed="4"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .55 -.18"/></filter>
<filter id="wood" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".004 .09" numOctaves="4" seed="8"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1.1 -.42"/></filter>
</defs>"""


def svg(w, h, body):
	return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{DEFS}{body}<rect width="{w}" height="{h}" filter="url(#grain)" opacity=".10"/></svg>'


def rect(x, y, w, h, fill, r=0, extra=""):
	return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {extra}/>'


def circle(x, y, r, fill, extra=""):
	return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" {extra}/>'


def ellipse(x, y, rx, ry, fill, extra=""):
	return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}" {extra}/>'


def path(d, fill="none", stroke=None, width=0, extra=""):
	line = f'stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"' if stroke else ""
	return f'<path d="{d}" fill="{fill}" {line} {extra}/>'


def group(body, extra=""):
	return f"<g {extra}>{body}</g>"


def at(body, x, y, rot=0, s=1, extra=""):
	return f'<g transform="translate({x} {y}) rotate({rot}) scale({s})" {extra}>{body}</g>'


def ring(n, r, offset=0):
	for i in range(n):
		a = math.radians(offset + 360 * i / n)
		yield math.cos(a) * r, math.sin(a) * r, math.degrees(a)


def leaf(size, fill, vein="#ffffff55"):
	return path(f"M0 0C{size*.45} {-size*.3} {size*.5} {-size*.8} 0 {-size}C{-size*.5} {-size*.8} {-size*.45} {-size*.3} 0 0Z", fill) + path(f"M0 0L0 {-size*.85}", stroke=vein, width=max(1.5, size * 0.03))


def plant(pot, dark, light, s=1):
	leaves = "".join(at(leaf(ln, c), x, 0, a) for a, ln, c, x in [(-62, 130, dark, -8), (58, 135, dark, 8), (-34, 185, light, -4), (32, 190, light, 4), (-8, 225, dark, 0), (14, 205, light, 2)])
	return at(leaves + path("M-58 -8L58 -8L44 96Q0 106 -44 96Z", pot) + rect(-64, -18, 128, 24, pot, 6) + rect(-64, 4, 128, 6, "#00000022"), 0, 0, 0, s)


def save(package, drawings):
	folder = PACKAGES / package / "media"
	folder.mkdir(parents=True, exist_ok=True)
	with sync_playwright() as pw:
		browser = pw.chromium.launch()
		for name, (w, h, body) in drawings.items():
			page = browser.new_page(viewport={"width": w, "height": h})
			page.set_content(f'<body style="margin:0">{svg(w, h, body)}</body>')
			image = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
			image.save(folder / f"{name}.webp", "WEBP", quality=84, method=6)
			page.close()
		browser.close()
	print(package, len(drawings), "pictures")
