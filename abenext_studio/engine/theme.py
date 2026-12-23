"""Theme tokens: complete-set validation (architecture §10.1) and WCAG contrast report (§10.2).

Tokens are emitted into CSS custom properties by the renderer (1.4), so every value is validated
strictly here: wrong types, unknown keys and anything that could break out of a CSS value are refused.
"""

import copy
import re

import frappe
from frappe import _

COLOR_TOKENS = (
	"brand", "brand-on",
	"action", "action-hover", "action-active", "action-on", "action-disabled", "action-disabled-on",
	"ink", "ink-muted", "ink-subtle", "ink-inverse", "link", "link-hover",
	"surface", "surface-alt", "surface-tint", "surface-dark", "surface-dark-elevated",
	"border", "border-strong", "border-interactive", "border-dark",
	"focus-ring", "focus-ring-on-dark",
	"success", "success-tint", "warning", "warning-tint", "error", "error-tint", "info", "info-tint",
)  # fmt: skip
FAMILY_ROLES = ("heading", "body", "mono")
SCALE_STEPS = ("display", "h1", "h2", "h3", "h4", "body", "small", "label")
RADII = ("sm", "md", "lg", "xl", "2xl")
SHADOWS = ("sm", "md", "lg")
EASINGS = ("standard", "entrance", "exit")
# Optional theme details and their allowed values. "eyebrow": plain = brand-coloured text; dash = ink text after a
# short brand-coloured line.
DETAILS = {"eyebrow": ("plain", "dash")}

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_FAMILY = re.compile(r"^[A-Za-z0-9 ,'\"\-]{1,120}$")
_SHADOW = re.compile(r"^(none|[0-9a-zA-Z#(),.\s\-%]{1,160})$")
_EASING = re.compile(
	r"^(linear|ease|ease-in|ease-out|ease-in-out|cubic-bezier\(\s*-?[0-9.]+\s*,\s*-?[0-9.]+\s*,\s*-?[0-9.]+\s*,\s*-?[0-9.]+\s*\))$"
)

DEFAULT_TOKENS = {
	"colors": {
		"brand": "#2457d6", "brand-on": "#ffffff",
		"action": "#1d4ed8", "action-hover": "#1e40af", "action-active": "#1e3a8a", "action-on": "#ffffff",
		"action-disabled": "#e5e7eb", "action-disabled-on": "#6b7280",
		"ink": "#0f172a", "ink-muted": "#475569", "ink-subtle": "#64748b", "ink-inverse": "#ffffff",
		"link": "#1d4ed8", "link-hover": "#1e3a8a",
		"surface": "#ffffff", "surface-alt": "#f8fafc", "surface-tint": "#eef2ff",
		"surface-dark": "#0f172a", "surface-dark-elevated": "#1e293b",
		"border": "#e2e8f0", "border-strong": "#cbd5e1", "border-interactive": "#64748b", "border-dark": "#334155",
		"focus-ring": "#1d4ed8", "focus-ring-on-dark": "#93c5fd",
		"success": "#166534", "success-tint": "#dcfce7", "warning": "#854d0e", "warning-tint": "#fef9c3",
		"error": "#b91c1c", "error-tint": "#fee2e2", "info": "#1e40af", "info-tint": "#dbeafe",
	},
	"type": {
		"families": {
			"heading": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
			"body": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
			"mono": "ui-monospace, SFMono-Regular, Menlo, monospace",
		},
		"scale": {
			"display": [40, 64], "h1": [32, 48], "h2": [26, 36], "h3": [21, 26], "h4": [18, 20],
			"body": [16, 17], "small": [14, 14], "label": [12, 12],
		},
	},
	"shape": {
		"radius": {"sm": 6, "md": 10, "lg": 14, "xl": 20, "2xl": 28},
		"shadow": {
			"sm": "0 1px 2px rgba(15, 23, 42, 0.06)",
			"md": "0 12px 28px -16px rgba(15, 23, 42, 0.28)",
			"lg": "0 30px 60px -30px rgba(15, 23, 42, 0.4)",
		},
	},
	"space": {"base": 4, "section": [64, 112], "gutter": 24, "container": 1200},
	"motion": {
		"speed": 1.0,
		"easing": {
			"standard": "cubic-bezier(0.2, 0, 0, 1)",
			"entrance": "cubic-bezier(0.16, 1, 0.3, 1)",
			"exit": "cubic-bezier(0.4, 0, 1, 1)",
		},
	},
}  # fmt: skip


class ThemeTokenError(frappe.ValidationError):
	pass


def default_tokens() -> dict:
	return copy.deepcopy(DEFAULT_TOKENS)


def _keys(obj, expected, where, errors):
	if not isinstance(obj, dict):
		errors.append(_("{0} must be an object.").format(where))
		return False
	missing = [k for k in expected if k not in obj]
	unknown = [k for k in obj if k not in expected]
	if missing:
		errors.append(_("{0} is missing: {1}.").format(where, ", ".join(missing)))
	if unknown:
		errors.append(_("{0} has unknown keys: {1}.").format(where, ", ".join(unknown)))
	return True


def _num(value, lo, hi):
	return isinstance(value, int | float) and not isinstance(value, bool) and lo <= value <= hi


def collect_errors(tokens) -> list[str]:
	errors: list[str] = []
	details = tokens.get("details") if isinstance(tokens, dict) else None
	if details is not None:
		# Optional finishing details (R56): absent in older themes, so they stay valid.
		if not isinstance(details, dict) or set(details) - set(DETAILS):
			errors.append(_("details may only contain: {0}.").format(", ".join(DETAILS)))
		else:
			for k, v in details.items():
				if v not in DETAILS[k]:
					errors.append(_("details.{0} must be one of: {1}.").format(k, ", ".join(DETAILS[k])))
		tokens = {k: v for k, v in tokens.items() if k != "details"}
	if not _keys(tokens, ("colors", "type", "shape", "space", "motion"), "Tokens", errors):
		return errors

	colors = tokens.get("colors")
	if _keys(colors, COLOR_TOKENS, "colors", errors):
		for k in COLOR_TOKENS:
			v = colors.get(k)
			if k in colors and not (isinstance(v, str) and _HEX.match(v)):
				errors.append(_("colors.{0} must be a hex colour like #1d4ed8.").format(k))

	typ = tokens.get("type")
	if _keys(typ, ("families", "scale"), "type", errors):
		fam = typ.get("families")
		if _keys(fam, FAMILY_ROLES, "type.families", errors):
			for k in FAMILY_ROLES:
				if k in fam and not (isinstance(fam[k], str) and _FAMILY.match(fam[k])):
					errors.append(
						_(
							"type.families.{0} must be a font list using letters, numbers, spaces, quotes, hyphens and commas."
						).format(k)
					)
		scale = typ.get("scale")
		if _keys(scale, SCALE_STEPS, "type.scale", errors):
			for k in SCALE_STEPS:
				v = scale.get(k)
				if k in scale and not (
					isinstance(v, list) and len(v) == 2 and all(_num(x, 8, 160) for x in v)
				):
					errors.append(
						_("type.scale.{0} must be [mobile, desktop] sizes between 8 and 160 px.").format(k)
					)

	shape = tokens.get("shape")
	if _keys(shape, ("radius", "shadow"), "shape", errors):
		radius = shape.get("radius")
		if _keys(radius, RADII, "shape.radius", errors):
			for k in RADII:
				if k in radius and not _num(radius[k], 0, 999):
					errors.append(_("shape.radius.{0} must be a number of pixels (0 to 999).").format(k))
		shadow = shape.get("shadow")
		if _keys(shadow, SHADOWS, "shape.shadow", errors):
			for k in SHADOWS:
				if k in shadow and not (isinstance(shadow[k], str) and _SHADOW.match(shadow[k])):
					errors.append(_("shape.shadow.{0} isn't a valid shadow.").format(k))

	space = tokens.get("space")
	if _keys(space, ("base", "section", "gutter", "container"), "space", errors):
		if "base" in space and not _num(space["base"], 2, 16):
			errors.append(_("space.base must be between 2 and 16 px."))
		sec = space.get("section")
		if "section" in space and not (
			isinstance(sec, list) and len(sec) == 2 and all(_num(x, 0, 400) for x in sec)
		):
			errors.append(_("space.section must be [mobile, desktop] between 0 and 400 px."))
		if "gutter" in space and not _num(space["gutter"], 0, 120):
			errors.append(_("space.gutter must be between 0 and 120 px."))
		if "container" in space and not _num(space["container"], 600, 2400):
			errors.append(_("space.container must be between 600 and 2400 px."))

	motion = tokens.get("motion")
	if _keys(motion, ("speed", "easing"), "motion", errors):
		if "speed" in motion and not _num(motion["speed"], 0.25, 4):
			errors.append(_("motion.speed must be between 0.25 and 4."))
		easing = motion.get("easing")
		if _keys(easing, EASINGS, "motion.easing", errors):
			for k in EASINGS:
				if k in easing and not (isinstance(easing[k], str) and _EASING.match(easing[k])):
					errors.append(
						_(
							"motion.easing.{0} must be a CSS easing such as cubic-bezier(0.2, 0, 0, 1)."
						).format(k)
					)
	return errors


def validate_tokens(tokens) -> None:
	errors = collect_errors(tokens)
	if errors:
		frappe.throw("<br>".join(errors), ThemeTokenError, title=_("Theme tokens are incomplete or invalid"))


# ---------------------------------------------------------------- contrast (WCAG 2.2)


def _luminance(hex_color: str) -> float:
	h = hex_color.lstrip("#")
	if len(h) == 3:
		h = "".join(c * 2 for c in h)
	rgb = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
	lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
	return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(fg: str, bg: str) -> float:
	a, b = _luminance(fg), _luminance(bg)
	hi, lo = max(a, b), min(a, b)
	return round((hi + 0.05) / (lo + 0.05), 2)


def _pairs():
	light = ("surface", "surface-alt", "surface-tint")
	dark = ("surface-dark", "surface-dark-elevated")
	for s in light:
		yield ("ink", s, 4.5, True)
		yield ("ink-muted", s, 4.5, True)
		yield ("link", s, 4.5, True)
		yield ("link-hover", s, 4.5, True)
		yield ("brand", s, 4.5, True)  # components use the brand colour for small text (eyebrows, labels)
		yield ("border-interactive", s, 3.0, False)
		yield ("focus-ring", s, 3.0, False)
	for s in ("surface", "surface-alt"):
		yield ("ink-subtle", s, 4.5, True)  # captions and footnotes
	for s in dark:
		yield ("ink-inverse", s, 4.5, True)
		yield ("focus-ring-on-dark", s, 3.0, False)
	for a in ("action", "action-hover", "action-active"):
		yield ("action-on", a, 4.5, True)
	yield ("brand-on", "brand", 4.5, True)
	yield ("action-disabled-on", "action-disabled", 3.0, False)
	for f in ("success", "warning", "error", "info"):
		yield (f, f + "-tint", 4.5, True)


def contrast_report(tokens: dict) -> dict:
	"""Checked pairs per §10.2. Text pairs are blocking at publish; decorative pairs are warnings."""
	colors = tokens["colors"]
	checks = []
	for fg, bg, required, blocking in _pairs():
		ratio = contrast_ratio(colors[fg], colors[bg])
		checks.append(
			{
				"fg": fg,
				"bg": bg,
				"ratio": ratio,
				"required": required,
				"blocking": blocking,
				"pass": ratio >= required,
			}
		)
	failures = [c for c in checks if not c["pass"] and c["blocking"]]
	warnings = [c for c in checks if not c["pass"] and not c["blocking"]]
	return {"ok": not failures, "failures": len(failures), "warnings": len(warnings), "checks": checks}
