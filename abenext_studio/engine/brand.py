"""Brand choices the Branding screen offers, and the files made from the website's logo and icon."""

import io

from abenext_studio.engine import fonts, palette
from abenext_studio.engine.theme import collect_errors, contrast_report, default_tokens

SCALES = {
	"compact": {"display": [34, 52], "h1": [28, 40], "h2": [24, 31], "h3": [19, 23], "h4": [17, 18], "body": [15, 16], "small": [13, 14], "label": [12, 12]},
	"regular": default_tokens()["type"]["scale"],
	"large": {"display": [44, 76], "h1": [36, 56], "h2": [28, 42], "h3": [22, 29], "h4": [19, 22], "body": [17, 18], "small": [15, 15], "label": [13, 13]},
}  # fmt: skip
CORNERS = {
	"square": {"sm": 0, "md": 0, "lg": 0, "xl": 0, "2xl": 0},
	"soft": {"sm": 4, "md": 6, "lg": 8, "xl": 12, "2xl": 16},
	"rounded": default_tokens()["shape"]["radius"],
	"round": {"sm": 10, "md": 999, "lg": 24, "xl": 32, "2xl": 40},
}
DENSITY = {"compact": [44, 76], "regular": default_tokens()["space"]["section"], "spacious": [80, 144]}
ICON_SIZES = (32, 180)


def presets() -> dict:
	return {"scale": SCALES, "corners": CORNERS, "density": DENSITY}


def check(tokens) -> dict:
	"""What a set of tokens looks like (CSS for previews) and whether it can be published."""
	from abenext_studio.engine.render import theme_css

	errors = collect_errors(tokens)
	if errors:
		return {"errors": errors, "css": None, "report": None, "suggestions": [], "missing_fonts": []}
	return {
		"errors": [],
		"css": fonts.css(tokens) + "\n" + theme_css(tokens),
		"report": contrast_report(tokens),
		"suggestions": palette.suggestions(tokens["colors"]),
		"missing_fonts": fonts.missing(tokens),
	}


def icon_tags(asset: dict, assets) -> str:
	"""Browser tab and home screen icons from a media library image, as PNG files of this publication."""
	from PIL import Image

	from abenext_studio.engine.media import read_private

	sizes = asset.get("derivatives") or []
	if not sizes:
		return ""
	if sizes[0].get("format") == "svg":  # browsers draw it sharp themselves; phones' home screens need a PNG or WebP
		url = assets.add_private(sizes[0]["sha256"], f"icon:{asset['name']}")
		return f'<link rel="icon" type="image/svg+xml" href="{url}">'
	best = next((d for d in sizes if min(d["width"], d["height"]) >= max(ICON_SIZES)), sizes[-1])
	with Image.open(io.BytesIO(read_private(best["sha256"]))) as im:
		im = im.convert("RGBA")
	side = max(im.size)
	square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
	square.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
	tags = []
	for size in ICON_SIZES:
		icon = square.resize((size, size), Image.LANCZOS)
		if size == 180:  # phones put a black background behind transparent icons
			plain = Image.new("RGBA", icon.size, (255, 255, 255, 255))
			icon = Image.alpha_composite(plain, icon).convert("RGB")
		data = io.BytesIO()
		icon.save(data, "PNG", optimize=True)
		url = assets.add_bytes(data.getvalue(), ".png", "image", f"icon:{asset['name']}@{size}")
		tags.append(
			f'<link rel="icon" type="image/png" sizes="{size}x{size}" href="{url}">'
			if size == 32
			else f'<link rel="apple-touch-icon" href="{url}">'
		)
	return "".join(tags)
