"""SVG uploads: the drawing is rebuilt from a list of allowed elements, attributes and values.

An SVG file is a small web page: it can hold scripts, links and requests to other servers, and a visitor can open
its address directly on the website's domain. So nothing is "cleaned out" of the uploaded file. A new file is
written that holds only known drawing elements with harmless values, and only that file is stored (R89). Pages show
it with <img>, which also keeps scripts from running.
"""

import base64
import re
from xml.etree import ElementTree as ET

import frappe
from frappe import _

NS = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
MAX_BYTES = 1024 * 1024
MAX_ELEMENTS = 20_000
MAX_DRAWN = 100_000  # elements after <use> copies are counted
LONG_SIDE = 1200  # nominal size in pixels; vectors are sharp at any size

SHAPES = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "image", "use"}
ELEMENTS = SHAPES | {
	"svg", "g", "defs", "symbol", "tspan", "textPath", "title", "desc", "style", "linearGradient", "radialGradient",
	"stop", "clipPath", "mask", "pattern", "marker", "filter", "feBlend", "feColorMatrix", "feComponentTransfer",
	"feComposite", "feDropShadow", "feFlood", "feFuncA", "feFuncB", "feFuncG", "feFuncR", "feGaussianBlur", "feMerge",
	"feMergeNode", "feMorphology", "feOffset",
}  # fmt: skip
UNWRAP = {"a", "switch"}  # keep what's inside
STYLES = {
	"fill", "fill-rule", "fill-opacity", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
	"stroke-miterlimit", "stroke-dasharray", "stroke-dashoffset", "stroke-opacity", "opacity", "color", "display",
	"visibility", "overflow", "clip-path", "clip-rule", "mask", "mask-type", "filter", "stop-color", "stop-opacity",
	"flood-color", "flood-opacity", "font-family", "font-size", "font-weight", "font-style", "font-stretch",
	"font-variant", "text-anchor", "text-decoration", "letter-spacing", "word-spacing", "dominant-baseline",
	"alignment-baseline", "baseline-shift", "direction", "writing-mode", "paint-order", "vector-effect",
	"shape-rendering", "text-rendering", "image-rendering", "color-interpolation", "color-interpolation-filters",
	"mix-blend-mode", "isolation", "marker", "marker-start", "marker-mid", "marker-end", "transform",
	"transform-origin", "transform-box",
}  # fmt: skip
ATTRIBUTES = STYLES | {
	"id", "class", "x", "y", "width", "height", "cx", "cy", "r", "rx", "ry", "x1", "y1", "x2", "y2", "fx", "fy", "fr",
	"d", "points", "dx", "dy", "rotate", "textLength", "lengthAdjust", "startOffset", "pathLength", "viewBox",
	"preserveAspectRatio", "offset", "gradientUnits", "gradientTransform", "spreadMethod", "patternUnits",
	"patternContentUnits", "patternTransform", "clipPathUnits", "maskUnits", "maskContentUnits", "filterUnits",
	"primitiveUnits", "markerWidth", "markerHeight", "markerUnits", "refX", "refY", "orient", "in", "in2", "result",
	"stdDeviation", "mode", "operator", "k1", "k2", "k3", "k4", "type", "values", "tableValues", "slope", "intercept",
	"amplitude", "exponent", "radius", "edgeMode",
}  # fmt: skip
FUNCTIONS = {
	"url", "rgb", "rgba", "hsl", "hsla", "matrix", "translate", "translatex", "translatey", "scale", "scalex", "scaley",
	"rotate", "skewx", "skewy", "calc",
}  # fmt: skip
_LOCAL_URL = re.compile(r"""url\(\s*(["']?)#[\w.:\-]+\1\s*\)""", re.I)
_FUNCTION = re.compile(r"([\w-]+)\s*\(")
_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
_SELECTOR = re.compile(r"^[\w\s.#,>*:\-]+$")
_DATA = re.compile(r"^data:image/(?:png|jpe?g|webp|gif);base64,([A-Za-z0-9+/=\s]+)$", re.I)
_LENGTH = re.compile(r"^\s*([0-9]*\.?[0-9]+(?:e[+-]?\d+)?)\s*(px|pt|pc|mm|cm|in)?\s*$", re.I)
_PX = {"": 1, "px": 1, "pt": 4 / 3, "pc": 16, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96}


class SvgError(frappe.ValidationError):
	pass


def looks_like(data: bytes) -> bool:
	head = data[:4096].removeprefix(b"\xef\xbb\xbf").lstrip().lower()
	return head.startswith(b"<svg") or (head.startswith((b"<?xml", b"<!--", b"<!doctype svg")) and b"<svg" in data[:65536].lower())


def safe_value(value: str) -> bool:
	"""Only plain values, colours, transforms and references to other parts of the same drawing."""
	if "\\" in value or "<" in value or "@" in value or "/*" in value:
		return False
	if any(name.lower() not in FUNCTIONS for name in _FUNCTION.findall(value)):
		return False
	return "url" not in _LOCAL_URL.sub("", value).lower() and "script:" not in value.lower()


def _declarations(text: str) -> str:
	out = []
	for part in text.split(";"):
		name, sep, value = part.partition(":")
		name, value = name.strip().lower(), value.strip()
		if sep and name in STYLES and value and safe_value(value):
			out.append(f"{name}:{value}")
	return ";".join(out)


def _stylesheet(text: str) -> str:
	text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
	rules = []
	for selector, body in _RULE.findall(text):
		# an "@import …;" or "@charset …;" before a rule goes, the rule stays
		selector, body = " ".join(selector.rpartition(";")[2].split()), _declarations(body)
		if body and _SELECTOR.match(selector):
			rules.append(f"{selector}{{{body}}}")
	return "".join(rules)


def _picture(href: str) -> str | None:
	"""A picture stored inside the drawing, or None. Pictures from other addresses are never kept."""
	from abenext_studio.engine import media

	match = _DATA.match(href.strip())
	if not match:
		return None
	try:
		raw = base64.b64decode("".join(match[1].split()), validate=True)
		return f"data:{media.sniff(raw)};base64,{base64.b64encode(raw).decode()}"
	except (ValueError, media.MediaError):
		return None


def _local(tag) -> str | None:
	if not isinstance(tag, str):
		return None  # comments and processing instructions
	space, _sep, name = tag[1:].partition("}") if tag.startswith("{") else ("", "", tag)
	return name if space in ("", NS) else None


def _attributes(source, name: str) -> dict:
	out = {}
	for key, value in source.attrib.items():
		if key in ("href", f"{{{XLINK}}}href"):
			if name == "image":
				value = _picture(value)
			elif name in ("use", "textPath", "linearGradient", "radialGradient", "pattern"):
				value = value.strip() if re.match(r"^\s*#[\w.:\-]+\s*$", value) else None
			else:
				value = None
			if value:
				out["href"] = value
		elif key == "style":
			if value := _declarations(value):
				out["style"] = value
		elif key == "{http://www.w3.org/XML/1998/namespace}space":
			out[key] = "preserve" if value == "preserve" else "default"
		elif key in ATTRIBUTES and safe_value(value):
			out[key] = value
	return out


def _copy(source, parent, count: list):
	count[0] += 1
	if count[0] > MAX_ELEMENTS:
		raise SvgError(_("This SVG has too many parts for a website. Simplify it, or export it as PNG."))
	name = _local(source.tag)
	if name in UNWRAP:
		name = "g"
	if name not in ELEMENTS:
		return None
	if name == "style":
		if text := _stylesheet("".join(source.itertext())):
			ET.SubElement(parent, f"{{{NS}}}style").text = text
		return None
	attributes = _attributes(source, name)
	if name in ("image", "use") and "href" not in attributes:
		return None
	node = ET.Element(f"{{{NS}}}{name}", attributes) if parent is None else ET.SubElement(parent, f"{{{NS}}}{name}", attributes)
	words = name in ("text", "tspan", "textPath", "title", "desc")
	if words:
		node.text = source.text
	for child in source:
		made = _copy(child, node, count)
		if words and child.tail:
			if made is not None:
				made.tail = child.tail
			elif len(node):
				node[-1].tail = (node[-1].tail or "") + child.tail
			else:
				node.text = (node.text or "") + child.tail
	return node


def _check_copies(root):
	"""<use> can copy parts that copy parts: a tiny file could draw millions of shapes."""
	ids = {}
	for node in root.iter():
		ids.setdefault(node.get("id"), node)
	sizes: dict = {}

	def size(node, above) -> int:
		if id(node) in above:
			raise SvgError(_("This SVG refers to itself and can't be drawn."))
		if id(node) not in sizes:
			inside = above | {id(node)}
			total = 1 + sum(size(child, inside) for child in node)
			if node.tag == f"{{{NS}}}use" and (target := ids.get(node.get("href", "")[1:])) is not None:
				total += size(target, inside)
			if total > MAX_DRAWN:
				raise SvgError(_("This SVG has too many parts for a website. Simplify it, or export it as PNG."))
			sizes[id(node)] = total
		return sizes[id(node)]

	try:
		size(root, frozenset())
	except RecursionError as e:
		raise SvgError(_("This SVG has too many parts for a website. Simplify it, or export it as PNG.")) from e


def _pixels(value) -> float | None:
	match = _LENGTH.match(value or "")
	return float(match[1]) * _PX[(match[2] or "").lower()] if match else None


def _measure(root) -> tuple[int, int]:
	width, height = _pixels(root.get("width")), _pixels(root.get("height"))
	try:
		box = [float(n) for n in re.split(r"[\s,]+", (root.get("viewBox") or "").strip())]
	except ValueError:
		box = []
	if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
		if not width or not height:
			raise SvgError(_("This SVG doesn't say how large it is. Export it again with a width and height."))
		root.set("viewBox", f"0 0 {width:g} {height:g}")
	elif not width or not height:
		width, height = box[2], box[3]
	if not 1 / 50 <= width / height <= 50:
		raise SvgError(_("This SVG is too narrow to be shown on a page."))
	scale = LONG_SIDE / max(width, height)
	return max(1, round(width * scale)), max(1, round(height * scale))


def clean(data: bytes) -> dict:
	"""{"data", "width", "height", "has_text"} of the rebuilt drawing, or SvgError with what to do about it."""
	from lxml import etree

	if len(data) > MAX_BYTES:
		raise SvgError(_("This SVG is larger than 1 MB. Simplify it, or export it as PNG."))
	try:
		text = data.decode("utf-8-sig")
	except UnicodeDecodeError as e:
		raise SvgError(_("This SVG can't be read. Export it again as UTF-8 text.")) from e
	if "<!entity" in text.lower():
		raise SvgError(_("This SVG uses shortcuts Studio doesn't read. Export it as “SVG 1.1”, without editing data for the drawing program."))
	text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text)
	parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False, remove_comments=True, remove_pis=True)
	try:
		source = etree.fromstring(text.encode(), parser)
	except etree.XMLSyntaxError as e:
		raise SvgError(_("This SVG is damaged or incomplete.")) from e
	if _local(source.tag) != "svg":
		raise SvgError(_("This file isn't an SVG drawing."))
	root = _copy(source, None, [0])
	if not any(node.tag.removeprefix(f"{{{NS}}}") in SHAPES for node in root.iter()):
		raise SvgError(_("This SVG has no drawing Studio can show."))
	_check_copies(root)
	width, height = _measure(root)
	root.set("width", str(width))
	root.set("height", str(height))
	ET.register_namespace("", NS)
	return {
		"data": ET.tostring(root, encoding="unicode").encode(),
		"width": width,
		"height": height,
		"has_text": any((n.text or "").strip() or len(n) for n in root.iter(f"{{{NS}}}text")),
	}
