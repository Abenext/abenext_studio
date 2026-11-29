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
arrow-right arrow-up-right arrow-down check circle-check star heart phone mail map-pin clock calendar
user users shield-check sparkles zap leaf wheat coffee cake-slice croissant cookie truck package gift
shopping-bag store chef-hat utensils award thumbs-up message-circle globe house building-2 briefcase
chart-column settings lightbulb rocket target layers palette camera instagram facebook linkedin youtube
menu x plus minus quote smile sun moon flame snowflake handshake badge-check wallet credit-card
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
