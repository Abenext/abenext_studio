"""Make a complete, readable set of theme colours from one or two brand colours (architecture §10).

Every text pair the publishing checks look at passes by construction: a colour that would be hard to read is
moved to the nearest darker (or lighter) shade that isn't, and keeps its hue.
"""

import colorsys

from abenext_studio.engine.theme import _pairs, contrast_ratio, default_tokens

WHITE = "#ffffff"


def _rgb(color: str) -> tuple:
	h = color.lstrip("#")
	if len(h) == 3:
		h = "".join(c * 2 for c in h)
	return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb) -> str:
	return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02x}" for c in rgb)


def mix(a: str, b: str, share: float) -> str:
	"""`share` of a, the rest b."""
	return _hex(x * share + y * (1 - share) for x, y in zip(_rgb(a), _rgb(b), strict=True))


def _with_lightness(color: str, lightness: float) -> str:
	h, _l, s = colorsys.rgb_to_hls(*_rgb(color))
	return _hex(colorsys.hls_to_rgb(h, max(0.0, min(1.0, lightness)), s))


def lightness(color: str) -> float:
	return colorsys.rgb_to_hls(*_rgb(color))[1]


def readable(color: str, against, ratio: float = 4.5) -> str:
	"""The nearest shade of `color` with at least `ratio` contrast to every colour in `against`."""
	against = [against] if isinstance(against, str) else list(against)
	ok = lambda c: all(contrast_ratio(c, b) >= ratio for b in against)  # noqa: E731
	if ok(color):
		return _hex(_rgb(color))
	darker = sum(lightness(b) for b in against) / len(against) > 0.5
	start = lightness(color)
	for step in range(1, 201):
		value = start - step / 200 if darker else start + step / 200
		candidate = _with_lightness(color, value)
		if ok(candidate):
			return candidate
	return "#000000" if darker else WHITE


def derive(brand: str, ink: str | None = None) -> dict:
	"""All colour tokens. `brand` is the main colour, `ink` the colour of text and dark areas."""
	h, _l, s = colorsys.rgb_to_hls(*_rgb(brand))
	ink = ink or _hex(colorsys.hls_to_rgb(h, 0.11, min(s, 0.5)))
	surface, alt, tint = WHITE, mix(ink, WHITE, 0.035), mix(brand, WHITE, 0.09)
	light = (surface, alt, tint)
	ink = readable(ink, light, 7)
	main = readable(brand, light)
	hover = _with_lightness(main, lightness(main) * 0.84)
	active = _with_lightness(main, lightness(main) * 0.7)
	dark = ink if lightness(ink) <= 0.2 else _with_lightness(ink, 0.14)
	elevated = mix(dark, WHITE, 0.92)
	return {
		**default_tokens()["colors"],
		"brand": main, "brand-on": WHITE,
		"action": main, "action-hover": hover, "action-active": active, "action-on": WHITE,
		"ink": ink, "ink-muted": readable(mix(ink, WHITE, 0.72), light), "ink-subtle": readable(mix(ink, WHITE, 0.62), light),
		"ink-inverse": WHITE, "link": main, "link-hover": active,
		"surface": surface, "surface-alt": alt, "surface-tint": tint,
		"surface-dark": dark, "surface-dark-elevated": elevated,
		"border": mix(ink, WHITE, 0.12), "border-strong": mix(ink, WHITE, 0.22),
		"border-interactive": readable(mix(ink, WHITE, 0.6), light, 3), "border-dark": mix(dark, WHITE, 0.78),
		"focus-ring": main, "focus-ring-on-dark": readable(main, (dark, elevated), 4.5),
	}  # fmt: skip


def suggestions(colors: dict) -> list[dict]:
	"""For every token in a failing pair: the nearest shade that passes all the pairs it's the text colour of."""
	needs: dict = {}
	failing = set()
	for fg, bg, required, _blocking in _pairs():
		# a button's text stays as it is; its background changes
		token, other = (bg, fg) if fg in ("action-on", "brand-on") else (fg, bg)
		needs.setdefault(token, []).append((colors[other], required))
		if contrast_ratio(colors[fg], colors[bg]) < required:
			failing.add(token)
	out = []
	for token in sorted(failing):
		value = readable(colors[token], [c for c, _r in needs[token]], max(r for _c, r in needs[token]))
		if all(contrast_ratio(value, c) >= r for c, r in needs[token]):
			out.append({"token": token, "from": colors[token], "to": value})
	return out
