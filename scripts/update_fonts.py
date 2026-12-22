"""Rebuild the website font library from unpacked @fontsource packages (SIL Open Font License fonts).

    npm pack @fontsource-variable/inter …   # and unpack each package into <folder>/<package>/
    python3 scripts/update_fonts.py <folder>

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
}  # fmt: skip
STATIC_WEIGHTS = ("400", "600", "700")


def main(folder: pathlib.Path):
	OUT.mkdir(parents=True, exist_ok=True)
	library = []
	for fid, (name, kind) in FAMILIES.items():
		package = next(p for p in sorted(folder.iterdir()) if re.fullmatch(rf"fontsource(-variable)?-{fid}-[\d.]+", p.name))
		info = json.loads((package / "package.json").read_text())
		assert info["license"] == "OFL-1.1", f"{fid}: {info['license']}"
		faces = []
		css = "\n".join(p.read_text() for p in sorted(package.glob("*.css")))
		for block in re.findall(r"@font-face\s*\{(.*?)\}", css, re.S):
			get = lambda k, b=block: (re.search(rf"{k}:\s*([^;]+);", b) or [None, ""])[1].strip()  # noqa: E731
			file = re.search(r"url\(\./files/([^)]+?-latin(?:-ext)?-(?:wght|\d+)-normal\.woff2)\)", block)
			if not file or get("font-style") != "normal" or not get("unicode-range"):
				continue
			weight = get("font-weight")
			if " " not in weight and weight not in STATIC_WEIGHTS:
				continue
			face = {"file": file[1], "weight": weight, "range": get("unicode-range").replace(" ", ""), "basic": "-latin-ext-" not in file[1]}
			if face not in faces:
				faces.append(face)
				shutil.copyfile(package / "files" / file[1], OUT / file[1])
		assert faces, fid
		shutil.copyfile(package / "LICENSE", OUT / f"LICENSE-{fid}.txt")
		library.append({"id": fid, "name": name, "kind": kind, "version": info["version"], "faces": sorted(faces, key=lambda f: (not f["basic"], f["weight"]))})
	(ROOT / "engine" / "fonts.json").write_text(json.dumps({"licence": "SIL OFL 1.1", "fonts": library}, indent=1) + "\n")
	print(len(library), "families,", sum(len(f["faces"]) for f in library), "files")


if __name__ == "__main__":
	main(pathlib.Path(sys.argv[1]))
