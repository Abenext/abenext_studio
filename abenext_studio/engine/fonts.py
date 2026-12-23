"""Website fonts: a bundled library of openly licensed families, delivered from the website itself.

A theme names its fonts as CSS font lists. When the first name of a list is a family of the library, pages get
its @font-face rules; publishing copies the files into the publication like images, so visitors never contact a
font service and an old publication keeps its fonts. Other names are only used if the visitor has them.
"""

import json
import os
from functools import lru_cache

from abenext_studio.engine.theme import FAMILY_ROLES

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "fonts", "site")
PREVIEW_URL = "/assets/abenext_studio/fonts/site/"
FALLBACK = {
	"sans": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
	"serif": "Georgia, 'Times New Roman', serif",
	"mono": "ui-monospace, SFMono-Regular, Menlo, monospace",
}
# Names every device resolves to something sensible.
SYSTEM = {
	"system-ui", "-apple-system", "blinkmacsystemfont", "sans-serif", "serif", "monospace", "ui-monospace", "ui-serif",
	"ui-sans-serif", "georgia", "arial", "helvetica", "helvetica neue", "times new roman", "verdana", "tahoma",
	"segoe ui", "roboto", "menlo", "consolas", "courier new", "sfmono-regular",
}  # fmt: skip


@lru_cache(maxsize=1)
def _by_name() -> dict:
	with open(os.path.join(os.path.dirname(__file__), "fonts.json"), encoding="utf-8") as f:
		return {font["name"].lower(): font for font in json.load(f)["fonts"]}


def stack(font: dict) -> str:
	return f"'{font['name']}', {FALLBACK[font['kind']]}"


def library() -> list[dict]:
	return [
		{"id": f["id"], "name": f["name"], "kind": f["kind"], "stack": stack(f), "scripts": f.get("scripts") or []}
		for f in _by_name().values()
	]


def first_name(families: str) -> str:
	return (families or "").split(",")[0].strip().strip("'\"")


def covers(families: str, script: str) -> bool:
	"""Whether the first font of a list has the letters of this script."""
	return script in (_by_name().get(first_name(families).lower()) or {}).get("scripts", [])


def used(tokens: dict) -> list[dict]:
	"""Library fonts the theme uses, body and headings first."""
	out = []
	for role in ("body", "heading", *FAMILY_ROLES):
		font = _by_name().get(first_name(tokens["type"]["families"].get(role)).lower())
		if font and font not in out:
			out.append(font)
	return out


def missing(tokens: dict) -> list[str]:
	"""Font names that are neither in the library nor on every device."""
	names = {first_name(tokens["type"]["families"][role]) for role in FAMILY_ROLES}
	return sorted(n for n in names if n and n.lower() not in _by_name() and n.lower() not in SYSTEM)


def _url(file: str, assets) -> str:
	if assets is None:
		return PREVIEW_URL + file
	with open(os.path.join(FOLDER, file), "rb") as f:
		return assets.add_bytes(f.read(), ".woff2", "font", f"font:{file}")


def faces(fonts: list[dict], assets=None) -> str:
	"""@font-face rules. The browser downloads a file only when a page uses its characters and weight."""
	return "\n".join(
		f"@font-face{{font-family:'{font['name']}';font-style:normal;font-weight:{face['weight']};font-display:swap;"
		f"src:url({_url(face['file'], assets)}) format('woff2');unicode-range:{face['range']}}}"
		for font in fonts
		for face in font["faces"]
	)


def css(tokens: dict, assets=None, companion: str | None = None) -> str:
	"""`companion` is a font whose Arabic letters go with fonts that have none (engine/language.py)."""
	fonts = used(tokens)
	if companion:
		font = _by_name()[companion.lower()]
		if font not in fonts:
			fonts = [*fonts, {**font, "faces": [f for f in font["faces"] if f.get("script") == "arabic"]}]
	return faces(fonts, assets)


def preload_tags(tokens: dict, assets, script: str | None = None, companion: str | None = None) -> str:
	"""Fetch the body and heading fonts early, so text doesn't change its look while the page loads. Only fonts
	that come as one file for all weights: preloading several files would slow the first view down."""
	tags = []
	for role in ("body", "heading"):
		families = tokens["type"]["families"][role]
		if script and not covers(families, script):
			families = companion or families
		font = _by_name().get(first_name(families).lower())
		basic = [f for f in font["faces"] if f["basic"] and f.get("script") == script] if font else []
		if len(basic) == 1:
			tag = f'<link rel="preload" as="font" type="font/woff2" crossorigin href="{_url(basic[0]["file"], assets)}">'
			if tag not in tags:
				tags.append(tag)
	return "".join(tags)


def all_faces() -> str:
	"""Every family, for choosing one in Studio."""
	return faces(list(_by_name().values()))
