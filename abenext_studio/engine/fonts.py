"""Website fonts: a bundled library of openly licensed families, delivered from the website itself.

A theme names its fonts as CSS font lists. When the first name of a list is a family of the library, pages get
its @font-face rules; publishing copies the files into the publication like images, so visitors never contact a
font service and an old publication keeps its fonts. A business's own fonts (engine/own_fonts.py) work the same way.
Other names are only used if the visitor has them.
"""

import json
import os
from functools import lru_cache

from abenext_studio.engine.theme import FAMILY_ROLES

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "fonts", "site")
PREVIEW_URL = "/assets/abenext_studio/fonts/site/"
OWN_PREVIEW_URL = "/studio-preview/font/"  # needs a Studio login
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
def _library() -> dict:
	with open(os.path.join(os.path.dirname(__file__), "fonts.json"), encoding="utf-8") as f:
		return {font["name"].lower(): font for font in json.load(f)["fonts"]}


def _by_name() -> dict:
	from abenext_studio.engine import own_fonts

	return {**_library(), **{f["name"].lower(): f for f in own_fonts.catalogue()}}


def in_library(name: str) -> bool:
	return name.lower() in _library()


def stack(font: dict) -> str:
	return f"'{font['name']}', {FALLBACK[font['kind']]}"


def library() -> list[dict]:
	return [
		{
			"id": f["id"], "name": f["name"], "kind": f["kind"], "stack": stack(f), "scripts": f.get("scripts") or [],
			"own": bool(f.get("own")), "lacks": f.get("lacks") or [],
		}  # fmt: skip
		for f in _by_name().values()
	]


def first_name(families: str) -> str:
	return (families or "").split(",")[0].strip().strip("'\"")


def covers(families: str, script: str, code: str | None = None) -> bool:
	"""Whether the first font of a list has the letters of this script, and of this language (Urdu has more)."""
	font = _by_name().get(first_name(families).lower()) or {}
	return script in (font.get("scripts") or []) and code not in (font.get("lacks") or [])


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


def _url(face: dict, assets, own_url=None) -> str:
	if sha := face.get("sha256"):
		if assets is None:
			return own_url(sha) if own_url else OWN_PREVIEW_URL + sha
		return assets.add_private(sha, f"font:own:{sha[:12]}", "font")
	file = face["file"]
	if assets is None:
		return PREVIEW_URL + file
	with open(os.path.join(FOLDER, file), "rb") as f:
		return assets.add_bytes(f.read(), ".woff2", "font", f"font:{file}")


def faces(fonts: list[dict], assets=None, own_url=None) -> str:
	"""@font-face rules. The browser downloads a file only when a page uses its characters and weight."""
	return "\n".join(
		f"@font-face{{font-family:'{font['name']}';font-style:{face.get('style', 'normal')};font-weight:{face['weight']};"
		f"font-display:swap;src:url({_url(face, assets, own_url)}) format('woff2')"
		+ (f";unicode-range:{face['range']}}}" if face.get("range") else "}")
		for font in fonts
		for face in font["faces"]
	)


def css(tokens: dict, assets=None, companion: str | None = None, own_url=None) -> str:
	"""`companion` is a font whose Arabic letters go with fonts that have none (engine/language.py)."""
	fonts = used(tokens)
	if companion:
		font = _library()[companion.lower()]
		if font not in fonts:
			fonts = [*fonts, {**font, "faces": [f for f in font["faces"] if f.get("script") == "arabic"]}]
	return faces(fonts, assets, own_url)


def preload_tags(tokens: dict, assets, script: str | None = None, companion: str | None = None, code: str | None = None) -> str:
	"""Fetch the body and heading fonts early, so text doesn't change its look while the page loads. Only fonts
	that come as one file for all weights: preloading several files would slow the first view down."""
	tags = []
	for role in ("body", "heading"):
		families = tokens["type"]["families"][role]
		if script and not covers(families, script, code):
			families = companion or families
		font = _by_name().get(first_name(families).lower())
		basic = [f for f in font["faces"] if f["basic"] and (font.get("own") or f.get("script") == script)] if font else []
		if len(basic) == 1:
			tag = f'<link rel="preload" as="font" type="font/woff2" crossorigin href="{_url(basic[0], assets)}">'
			if tag not in tags:
				tags.append(tag)
	return "".join(tags)


def all_faces() -> str:
	"""Every family, for choosing one in Studio."""
	return faces(list(_by_name().values()))
