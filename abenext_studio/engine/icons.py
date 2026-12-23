"""Server-side icons: a curated Lucide subset (ISC licence) stored in icons.json.

Regenerate with ``python3 scripts/extract_icons.py``. Icons render as inline SVG, so pages need no icon
font or script, and every icon is decorative (``aria-hidden``) unless a label is given.
"""

import json
import os
from functools import lru_cache

from markupsafe import Markup, escape


@lru_cache(maxsize=1)
def _icons() -> dict:
	with open(os.path.join(os.path.dirname(__file__), "icons.json"), encoding="utf-8") as f:
		return json.load(f)["icons"]


def icon_names() -> frozenset:
	return frozenset(_icons())


# Icons that point along the line of text; on right-to-left pages they are mirrored.
DIRECTIONAL = frozenset({"arrow-left", "arrow-right", "chevron-left", "chevron-right", "send", "log-in", "log-out", "arrow-up-right"})


def render_icon(name: str, cls: str = "", label: str | None = None, size: int = 24) -> Markup:
	nodes = _icons().get(name)
	if not nodes:
		return Markup("")
	children = "".join(
		f"<{tag} " + " ".join(f'{escape(k)}="{escape(v)}"' for k, v in attrs.items()) + " />"
		for tag, attrs in nodes
	)
	a11y = f'role="img" aria-label="{escape(label)}"' if label else 'aria-hidden="true" focusable="false"'
	return Markup(
		f'<svg class="stu-icon {escape(cls)}" xmlns="http://www.w3.org/2000/svg" width="{int(size)}" height="{int(size)}" '
		f'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
		f'stroke-linejoin="round" {a11y}>{children}</svg>'
	)
