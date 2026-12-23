"""Rebuild the website font library from unpacked @fontsource packages (SIL Open Font License fonts).

    npm pack @fontsource-variable/inter …   # and unpack each package into <folder>/<package>/
    python3 scripts/update_fonts.py <folder>              # all families
    python3 scripts/update_fonts.py <folder> cairo tajawal  # only these; the others stay as they are

Writes public/fonts/site/*.woff2, one licence file per family and engine/fonts.json.
"""

import json
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "abenext_studio"
OUT = ROOT / "public" / "fonts" / "site"
# id: (name as CSS family, kind, fallback)
SANS, SERIF, MONO = "sans", "serif", "mono"
FAMILIES = {
	"inter": ("Inter", SANS), "manrope": ("Manrope", SANS), "plus-jakarta-sans": ("Plus Jakarta Sans", SANS),
	"dm-sans": ("DM Sans", SANS), "outfit": ("Outfit", SANS), "sora": ("Sora", SANS), "poppins": ("Poppins", SANS),
	"montserrat": ("Montserrat", SANS), "work-sans": ("Work Sans", SANS), "nunito-sans": ("Nunito Sans", SANS),
	"source-sans-3": ("Source Sans 3", SANS), "space-grotesk": ("Space Grotesk", SANS), "rubik": ("Rubik", SANS),
	"lora": ("Lora", SERIF), "playfair-display": ("Playfair Display", SERIF), "fraunces": ("Fraunces", SERIF),
	"source-serif-4": ("Source Serif 4", SERIF),
	"ibm-plex-mono": ("IBM Plex Mono", MONO), "jetbrains-mono": ("JetBrains Mono", MONO),
	"cairo": ("Cairo", SANS), "tajawal": ("Tajawal", SANS), "ibm-plex-sans-arabic": ("IBM Plex Sans Arabic", SANS),
	"noto-sans-arabic": ("Noto Sans Arabic", SANS), "noto-kufi-arabic": ("Noto Kufi Arabic", SANS),
	"noto-naskh-arabic": ("Noto Naskh Arabic", SERIF), "noto-nastaliq-urdu": ("Noto Nastaliq Urdu", SERIF),
}  # fmt: skip
# Families with Arabic letters, which Arabic and Urdu websites need.
ARABIC = {"cairo", "tajawal", "ibm-plex-sans-arabic", "noto-sans-arabic", "noto-kufi-arabic", "noto-naskh-arabic", "noto-nastaliq-urdu"}
STATIC_WEIGHTS = ("400", "600", "700")


def main(folder: pathlib.Path, only: list[str]):
	OUT.mkdir(parents=True, exist_ok=True)
	target = ROOT / "engine" / "fonts.json"
	before = {f["id"]: f for f in json.loads(target.read_text())["fonts"]} if only else {}
	library = []
	for fid, (name, kind) in FAMILIES.items():
		if only and fid not in only:
			library.append(before[fid])
			continue
		package = next(p for p in sorted(folder.iterdir()) if re.fullmatch(rf"fontsource(-variable)?-{fid}-[\d.]+", p.name))
		info = json.loads((package / "package.json").read_text())
		assert info["license"] == "OFL-1.1", f"{fid}: {info['license']}"
		faces = []
		css = "\n".join(p.read_text() for p in sorted(package.glob("*.css")))
		for block in re.findall(r"@font-face\s*\{(.*?)\}", css, re.S):
			get = lambda k, b=block: (re.search(rf"{k}:\s*([^;]+);", b) or [None, ""])[1].strip()  # noqa: E731
			file = re.search(r"url\(\./files/([^)]+?-(?:latin|latin-ext|arabic)-(?:wght|\d+)-normal\.woff2)\)", block)
			if not file or get("font-style") != "normal" or not get("unicode-range"):
				continue
			weight = get("font-weight")
			if " " not in weight and weight not in STATIC_WEIGHTS:
				continue
			arabic = bool(re.search(r"-arabic-(?:wght|\d+)-normal", file[1]))
			if arabic and fid not in ARABIC:
				continue
			face = {"file": file[1], "weight": weight, "range": get("unicode-range").replace(" ", ""), "basic": "-latin-ext-" not in file[1], **({"script": "arabic"} if arabic else {})}
			if face not in faces:
				faces.append(face)
				shutil.copyfile(package / "files" / file[1], OUT / file[1])
		assert faces, fid
		shutil.copyfile(package / "LICENSE", OUT / f"LICENSE-{fid}.txt")
		library.append({"id": fid, "name": name, "kind": kind, "version": info["version"], "faces": sorted(faces, key=lambda f: (not f["basic"], f["weight"])), **({"scripts": ["arabic"]} if fid in ARABIC else {})})
	target.write_text(json.dumps({"licence": "SIL OFL 1.1", "fonts": library}, indent=1) + "\n")
	print(len(library), "families,", sum(len(f["faces"]) for f in library), "files")


if __name__ == "__main__":
	main(pathlib.Path(sys.argv[1]), sys.argv[2:])
