"""Font files a business has bought or had made, for websites that need the brand's own letters (R90).

A file is read with fontTools, which also Frappe uses, and saved again as WOFF2 without parts a browser doesn't
need. Name, weight, slant and letters come from the file itself. Files are private like pictures (engine/media.py);
a publication gets its own copy (engine/fonts.py). Fonts that forbid embedding are refused, and the person who adds
a font confirms that its licence allows use on a website.
"""

import hashlib
import io
import re

import frappe
from frappe import _

from abenext_studio.licensing.licence import licensed

MAX_BYTES = 5 * 1024 * 1024
MAX_UNPACKED = 40 * 1024 * 1024
ARABIC = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"
URDU = "ٹڈڑںھہیےپچژکگ"
DROP = ("DSIG", "SVG ", "FFTM", "meta", "LTSH", "VDMX", "hdmx", "PCLT", "EBDT", "EBLC", "EBSC")
SIGNATURES = (b"wOF2", b"wOFF", b"OTTO", b"\x00\x01\x00\x00", b"true")


class FontError(frappe.ValidationError):
	pass


def _name(font, *ids) -> str:
	for i in ids:
		if value := font["name"].getDebugName(i):
			return value.strip()
	return ""


def read(data: bytes) -> dict:
	"""What a font file is, and its WOFF2 version. FontError says why a file can't be used."""
	from fontTools.ttLib import TTFont

	if len(data) > MAX_BYTES:
		raise FontError(_("The file is larger than {0} MB.").format(MAX_BYTES // (1024 * 1024)))
	if not data.startswith(SIGNATURES):
		raise FontError(_("This isn't a font file. Use WOFF2, WOFF, TTF or OTF."))
	if data[:3] == b"wOF" and int.from_bytes(data[16:20], "big") > MAX_UNPACKED:
		raise FontError(_("The font is too large for a website."))
	try:
		font = TTFont(io.BytesIO(data), lazy=False, recalcTimestamp=False)
		letters = set(font.getBestCmap() or {})
		os2 = font["OS/2"]
		family = _name(font, 16, 1) if os2.usWidthClass == 5 else _name(font, 1, 16)
		weight = str(min(1000, max(1, os2.usWeightClass or 400)))
		if "fvar" in font:
			axis = next((a for a in font["fvar"].axes if a.axisTag == "wght"), None)
			if axis:
				weight = f"{max(1, int(axis.minValue))} {min(1000, int(axis.maxValue))}"
		italic = bool(os2.fsSelection & 1 or font["head"].macStyle & 2)
		mono = bool(font["post"].isFixedPitch)
		panose = os2.panose
		serif = panose.bFamilyType == 2 and 2 <= panose.bSerifStyle <= 10
		restricted = (os2.fsType & 0xF) == 2
		for table in DROP:
			if table in font:
				del font[table]
		font.flavor = "woff2"
		out = io.BytesIO()
		font.save(out)
	except Exception as e:
		raise FontError(_("The font is damaged or can't be read.")) from e
	if restricted:
		raise FontError(_("The maker of this font doesn't allow it on websites. Ask them for a web font licence and file."))
	family = " ".join(re.sub(r"[^A-Za-z0-9 \-]", " ", family).split())[:60]
	if not family:
		raise FontError(_("The font doesn't say its name in Latin letters."))
	arabic = all(ord(c) in letters for c in ARABIC)
	if not arabic and not all(ord(c) in letters for c in "abcxyzABCXYZ0123456789"):
		raise FontError(_("The font has no Latin or Arabic letters."))
	encoded = out.getvalue()
	return {
		"family": family,
		"kind": "mono" if mono else "serif" if serif else "sans",
		"weight": weight,
		"style": "italic" if italic else "normal",
		"arabic": arabic,
		"urdu": arabic and all(ord(c) in letters for c in URDU),
		"data": encoded,
		"bytes": len(encoded),
		"sha256": hashlib.sha256(encoded).hexdigest(),
	}


@licensed
def add(data: bytes, filename: str) -> str:
	"""Add one file to its family (made when it's new). The same weight and slant replaces the earlier file."""
	from abenext_studio.engine import fonts, media

	info = read(data)
	if fonts.in_library(info["family"]):
		raise FontError(_("Studio already has {0}. Choose it from the list.").format(info["family"]))
	name = frappe.db.get_value("Studio Font", {"family": info["family"]}, "name")
	doc = frappe.get_doc("Studio Font", name, for_update=True) if name else frappe.new_doc("Studio Font")
	first = not name
	old = [f.sha256 for f in doc.files if (f.weight, f.style) == (info["weight"], info["style"])]
	doc.set("files", [f for f in doc.files if (f.weight, f.style) != (info["weight"], info["style"])])
	if first or not any(f.style == "normal" for f in doc.files) or info["style"] == "normal":
		doc.update({"family": info["family"], "kind": info["kind"], "arabic": int(info["arabic"]), "urdu": int(info["urdu"])})
	media.store_private(info["data"], info["sha256"], ".woff2")
	doc.append("files", {k: info[k] for k in ("weight", "style", "sha256", "bytes")} | {"original_name": media._clean_name(filename)})
	doc.files.sort(key=lambda f: (f.style != "normal", int(f.weight.split()[0])))
	for i, f in enumerate(doc.files, 1):
		f.idx = i
	doc.confirmed_by, doc.confirmed_on = frappe.session.user, frappe.utils.now()
	doc.flags.studio_pipeline = True
	doc.save(ignore_permissions=True)
	remove_files(old)
	return doc.name


def remove_files(shas) -> None:
	from abenext_studio.engine import media

	for sha in set(shas):
		if not frappe.db.exists("Studio Font File", {"sha256": sha}):
			media.remove_file(sha)


def catalogue() -> list[dict]:
	"""The site's own fonts in the same form as the library's (engine/fonts.json)."""
	if not frappe.db or not frappe.db.table_exists("Studio Font"):
		return []  # updated code on a site that hasn't been upgraded yet
	out = []
	for row in frappe.get_all("Studio Font", fields=["name", "family", "kind", "arabic", "urdu"], order_by="family asc"):
		files = frappe.get_all(
			"Studio Font File",
			filters={"parent": row.name, "parenttype": "Studio Font"},
			fields=["weight", "style", "sha256", "bytes", "original_name"],
			order_by="idx asc",
		)
		upright = [f for f in files if f.style == "normal"]
		out.append(
			{
				"id": row.name,
				"name": row.family,
				"kind": row.kind,
				"own": True,
				"scripts": ["arabic"] if row.arabic else [],
				"lacks": ["ur"] if row.arabic and not row.urdu else [],
				"faces": [
					{**f, "basic": len(upright) == 1 and f.style == "normal", "script": "arabic" if row.arabic else None}
					for f in files
				],
			}
		)
	return out


def in_use(family: str) -> bool:
	"""Whether the website's current design uses the font. Publications keep their own copies."""
	import json

	from abenext_studio.engine import fonts

	for tokens in frappe.get_all("Studio Theme", pluck="tokens"):
		families = (json.loads(tokens or "{}").get("type") or {}).get("families") or {}
		if any(fonts.first_name(v).lower() == family.lower() for v in families.values()):
			return True
	return False
