"""Build abenext_studio/engine/icons.json: a curated Lucide subset (ISC licence) for server rendering.

Run from the repository root after `yarn install` in frontend/:  python3 scripts/extract_icons.py
"""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "frontend/node_modules/lucide-vue-next/dist/esm/icons"
OUT = ROOT / "abenext_studio/engine/icons.json"

ICONS = """
arrow-down arrow-left arrow-right arrow-up-right award badge-check banknote bell bot boxes
briefcase building building-2 cake-slice calendar calendar-check camera chart-column chart-line
check chef-hat chevron-down circle-alert circle-check circle-check-big clipboard-list clock cloud
coffee compass cookie cpu credit-card croissant database droplet facebook factory file-check
file-text flame gift git-branch globe handshake headset heart hospital house inbox instagram
landmark layers leaf lightbulb linkedin lock mail map-pin menu message-circle minus moon package
palette pencil-ruler phone pill play plus quote receipt-text refresh-cw rocket scan-text send
server settings settings-2 shield-check shopping-bag smartphone smile snowflake sparkles star store
sun target thumbs-up tractor truck user users utensils wallet wheat workflow x youtube zap
calculator shopping-cart clipboard-check egg flask-conical hammer printer scissors split stethoscope tag cloud-upload
activity book-open code download github life-buoy plug search
""".split()

ATTR = re.compile(r"(?<=[{,\s])([a-zA-Z][a-zA-Z0-9-]*):")


def load(name):
	text = (SRC / f"{name}.js").read_text()
	m = re.search(r"createLucideIcon\(\"\w+\", (\[.*\])\);", text, re.S)
	if not m:
		raise SystemExit(f"Can't read icon {name}")
	nodes = json.loads(ATTR.sub(r'"\1":', m.group(1)))
	out = []
	for tag, attrs in nodes:
		attrs = {k: v for k, v in attrs.items() if k != "key"}
		if tag not in ("path", "circle", "rect", "line", "polyline", "polygon", "ellipse"):
			raise SystemExit(f"Unexpected element {tag} in {name}")
		out.append([tag, attrs])
	return out


def main():
	icons = {name: load(name) for name in ICONS}
	version = json.loads((SRC.parent.parent.parent / "package.json").read_text())["version"]
	OUT.write_text(
		json.dumps(
			{"source": f"lucide-vue-next {version} (ISC)", "icons": icons},
			indent=None,
			separators=(",", ":"),
			sort_keys=True,
		)
		+ "\n"
	)
	print(f"Wrote {len(icons)} icons to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
	sys.exit(main())
