"""Checks for component and preset stylesheets.

Every selector must stay inside its own scope, so one component can't restyle another component, the
engine or the visitor-facing page. Colours, fonts and shadows come from theme tokens (``var(--stu-…)``),
so templates follow the website's branding. External resources (``url()``, ``@import``) are refused:
images arrive through component props and fonts through the theme.
"""

import re

_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_LITERAL_COLOUR = re.compile(r"(#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\s*\()")
_FORBIDDEN_VALUE = re.compile(
	r"(url\s*\(|expression\s*\(|javascript:|-moz-binding|behavior\s*:|@import)", re.I
)
_NESTING_AT = ("@media", "@supports", "@container")
MAX_CSS_BYTES = 64_000


def _split_top(text: str, sep: str = ",") -> list[str]:
	parts, depth, cur = [], 0, []
	for ch in text:
		if ch in "([":
			depth += 1
		elif ch in ")]":
			depth -= 1
		if ch == sep and depth == 0:
			parts.append("".join(cur))
			cur = []
		else:
			cur.append(ch)
	parts.append("".join(cur))
	return [p.strip() for p in parts if p.strip()]


def _blocks(css: str):
	"""Yield (prelude, body) for each top-level block; raise ValueError on unbalanced braces."""
	i, n = 0, len(css)
	while i < n:
		start = css.find("{", i)
		if start == -1:
			rest = css[i:].strip()
			if rest:
				yield rest, None
			return
		prelude = css[i:start].strip()
		depth, j = 1, start + 1
		while j < n and depth:
			if css[j] == "{":
				depth += 1
			elif css[j] == "}":
				depth -= 1
			j += 1
		if depth:
			raise ValueError("unbalanced braces")
		yield prelude, css[start + 1 : j - 1]
		i = j


def check_css(css: str, *, scope_selector: re.Pattern, scope_label: str, keyframe_prefix: str) -> list[str]:
	"""Return problems. scope_selector must match the start of every selector."""
	if len(css.encode()) > MAX_CSS_BYTES:
		return [f"style.css is larger than {MAX_CSS_BYTES // 1000} KB."]
	css = _COMMENT.sub("", css)
	errors: list[str] = []
	try:
		_check_blocks(css, errors, scope_selector, scope_label, keyframe_prefix)
	except ValueError:
		errors.append("the stylesheet has unbalanced { } braces.")
	return errors


def _check_blocks(css, errors, scope, label, kf_prefix):
	for prelude, body in _blocks(css):
		if body is None:
			if prelude.startswith("@"):
				errors.append(f"'{prelude.split()[0]}' isn't allowed in component styles.")
			else:
				errors.append(f"unexpected text outside a rule: '{prelude[:40]}'.")
			continue
		if prelude.startswith("@"):
			at = prelude.split()[0].lower()
			if at in _NESTING_AT:
				_check_blocks(body, errors, scope, label, kf_prefix)
			elif at in ("@keyframes", "@-webkit-keyframes"):
				name = prelude.split(None, 1)[1].strip() if " " in prelude else ""
				if not name.startswith(kf_prefix):
					errors.append(f"keyframes '{name}' must be named {kf_prefix}….")
				_check_values(body, errors)
			else:
				errors.append(f"'{at}' isn't allowed in component styles.")
			continue
		for sel in _split_top(prelude):
			if not scope.match(sel):
				errors.append(f"selector '{sel[:60]}' must start with {label}.")
		_check_values(body, errors)


def _check_values(body: str, errors):
	if "{" in body and "}" in body:
		# keyframe steps: check every declaration block inside
		for _prelude, inner in _blocks(body):
			if inner is not None:
				_check_values(inner, errors)
		return
	for decl in body.split(";"):
		decl = decl.strip()
		if not decl:
			continue
		prop, _, value = decl.partition(":")
		if _FORBIDDEN_VALUE.search(decl):
			errors.append(f"'{decl[:50]}' loads external resources or script, which isn't allowed.")
		elif prop.strip().startswith("--"):
			continue
		elif _LITERAL_COLOUR.search(value):
			errors.append(
				f"'{decl[:50]}': use theme colour tokens such as var(--stu-ink) instead of fixed colours."
			)


def component_scope(component_id: str) -> tuple[re.Pattern, str, str]:
	slug = component_id.replace(".", "-")
	cls = f"stu-c-{slug}"
	pattern = re.compile(rf"^\.{re.escape(cls)}(?:(?:--|__)[a-z0-9-]+)*(?=$|[\s.:\[>+~#)])")
	return pattern, f".{cls}", cls


def preset_scope(preset_id: str) -> tuple[re.Pattern, str, str]:
	attr = re.escape(f'[data-stu-anim="{preset_id}"]')
	pattern = re.compile(rf"^(?:\.stu-motion-ready\s+|\.stu-motion-ready)?[^,]*{attr}")
	return pattern, f'a selector containing [data-stu-anim="{preset_id}"]', f"stu-m-{preset_id}"


_JS_FORBIDDEN = [
	(r"\beval\s*\(", "eval()"),
	(r"\bnew\s+Function\b|\bFunction\s*\(", "the Function constructor"),
	(r"\bfetch\s*\(|XMLHttpRequest|\bWebSocket\b|\bEventSource\b|sendBeacon", "network requests"),
	(r"\bimport\s*\(|\bimportScripts\b", "loading other code"),
	(r"document\.cookie|localStorage|sessionStorage|indexedDB", "visitor storage"),
	(r"\.innerHTML\s*=|\.outerHTML\s*=|insertAdjacentHTML|document\.write", "writing raw HTML"),
	(r"set(?:Timeout|Interval)\s*\(\s*['\"`]", "string timers"),
]


def check_js(source: str, *, must_register: str) -> list[str]:
	"""Defence in depth for trusted code packs: refuse patterns no component or preset needs."""
	errors = []
	if len(source.encode()) > 32_000:
		errors.append("the script is larger than 32 KB.")
	code = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)
	for pattern, what in _JS_FORBIDDEN:
		if re.search(pattern, code):
			errors.append(f"the script uses {what}, which isn't allowed.")
	if must_register not in code:
		errors.append(f"the script must call {must_register}…).")
	return errors
