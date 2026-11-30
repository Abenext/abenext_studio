"""A strict JSON Schema subset for component props, style options and animation options.

Why a subset instead of a full JSON Schema library: every schema here is written by a component author
and every value is written by a website editor, so the rules are deliberately narrow and every limit is
explicit. Schemas are checked when the registry loads (``check_schema``) and values are checked on every
save (``validate``).

Supported keywords: ``type`` (string, integer, number, boolean, array, object), ``properties``,
``required``, ``items``, ``enum``, ``default``, ``minLength``/``maxLength``, ``minimum``/``maximum``,
``minItems``/``maxItems``, ``pattern``, ``$ref`` (``#/$defs/<name>`` or a built-in ``studio://`` type),
``$defs``, ``title``, ``description`` and the Studio extensions ``x-role`` (content | design),
``x-widget`` (editor hint) and ``x-help``.

Objects never accept unknown keys. Strings need ``maxLength`` (or ``enum``) and arrays need ``maxItems``,
so nothing an editor saves can grow without bound.
"""

import re

from abenext_studio.engine.sanitize import MAX_RICH_LENGTH, is_public_image, is_safe_url

TYPES = ("string", "integer", "number", "boolean", "array", "object")
ROLES = ("content", "design")
WIDGETS = (
	"text", "textarea", "rich-text", "image", "icon", "link", "select", "list", "toggle", "number",
	"collection",
)  # fmt: skip
KEYWORDS = {
	"type", "properties", "required", "items", "enum", "default", "minLength", "maxLength", "minimum",
	"maximum", "minItems", "maxItems", "pattern", "$ref", "$defs", "title", "description",
	"x-role", "x-widget", "x-help",
}  # fmt: skip
ANCHOR = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
PAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,139}$")
MAX_DEPTH = 8
ASSET_NAME = re.compile(r"^[a-z0-9]{6,20}$")

BUILTIN_REFS = ("studio://link", "studio://icon", "studio://image", "studio://rich-text")


class SchemaError(ValueError):
	pass


# ---------------------------------------------------------------- schema checks (load time)


def check_schema(schema, where: str, *, require_roles: bool = False, icons=None) -> list[str]:
	"""Return problems with a schema written by a component or preset author."""
	errors: list[str] = []
	if not isinstance(schema, dict):
		return [f"{where} must be an object schema."]
	if schema.get("type") != "object":
		errors.append(f"{where} must have type 'object'.")
	defs = schema.get("$defs") or {}
	if not isinstance(defs, dict):
		errors.append(f"{where}.$defs must be an object.")
		defs = {}
	for name, sub in defs.items():
		_check_node(sub, f"{where}.$defs.{name}", defs, errors, 1)
	_check_node({k: v for k, v in schema.items() if k != "$defs"}, where, defs, errors, 0)
	if require_roles:
		for prop, sub in (schema.get("properties") or {}).items():
			role = sub.get("x-role") if isinstance(sub, dict) else None
			if role not in ROLES:
				errors.append(f'{where}.properties.{prop} needs "x-role": "content" or "design".')
	return errors


def _check_node(node, where, defs, errors, depth):
	if depth > MAX_DEPTH:
		errors.append(f"{where} is nested too deeply (more than {MAX_DEPTH} levels).")
		return
	if not isinstance(node, dict):
		errors.append(f"{where} must be an object.")
		return
	unknown = sorted(set(node) - KEYWORDS)
	if unknown:
		errors.append(f"{where} uses unsupported keywords: {', '.join(unknown)}.")
	if "x-role" in node and node["x-role"] not in ROLES:
		errors.append(f"{where}.x-role must be 'content' or 'design'.")
	if "x-widget" in node and node["x-widget"] not in WIDGETS:
		errors.append(f"{where}.x-widget must be one of: {', '.join(WIDGETS)}.")
	if "pattern" in node:
		try:
			re.compile(node["pattern"])
		except (re.error, TypeError):
			errors.append(f"{where}.pattern isn't a valid regular expression.")
	ref = node.get("$ref")
	if ref is not None:
		if ref in BUILTIN_REFS:
			return
		if not (isinstance(ref, str) and ref.startswith("#/$defs/") and ref[8:] in defs):
			errors.append(f"{where}.$ref '{ref}' doesn't point to a $defs entry or a studio:// type.")
		return
	typ = node.get("type")
	if "enum" in node:
		if not (isinstance(node["enum"], list) and node["enum"]):
			errors.append(f"{where}.enum must be a non-empty list.")
		elif "default" in node and node["default"] not in node["enum"]:
			errors.append(f"{where}.default must be one of its enum values.")
		if typ is None:
			return
	if typ not in TYPES:
		errors.append(f"{where}.type must be one of: {', '.join(TYPES)}.")
		return
	if typ == "string" and "maxLength" not in node and "enum" not in node:
		errors.append(f"{where} needs maxLength.")
	if typ == "array":
		if "maxItems" not in node:
			errors.append(f"{where} needs maxItems.")
		if "items" not in node:
			errors.append(f"{where} needs an items schema.")
		else:
			_check_node(node["items"], f"{where}.items", defs, errors, depth + 1)
	if typ == "object":
		props = node.get("properties")
		if not isinstance(props, dict):
			errors.append(f"{where} needs properties.")
			return
		for key, sub in props.items():
			if not re.match(r"^[a-z][a-z0-9_]{0,39}$", key):
				errors.append(
					f"{where}.properties.{key}: property names use lowercase letters, digits and _."
				)
			_check_node(sub, f"{where}.properties.{key}", defs, errors, depth + 1)
		req = node.get("required", [])
		if not isinstance(req, list) or any(r not in props for r in req):
			errors.append(f"{where}.required lists properties that don't exist.")
	if "default" in node:
		problems = validate(node["default"], node, "default", defs)
		if problems:
			errors.append(f"{where}.default is invalid: {problems[0]}")


# ---------------------------------------------------------------- value validation (save time)


def _resolve(node, defs):
	ref = node.get("$ref")
	if ref and ref.startswith("#/$defs/"):
		return {**defs[ref[8:]], **{k: v for k, v in node.items() if k != "$ref"}}
	return node


def validate(value, schema, path: str, defs=None, *, icons=None, _depth=0) -> list[str]:
	"""Return a list of 'path: problem' strings; empty when the value is valid."""
	defs = defs if defs is not None else (schema.get("$defs") or {})
	errors: list[str] = []
	_validate(value, schema, path, defs, errors, icons, _depth)
	return errors


def _is_int(v):
	return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
	return isinstance(v, int | float) and not isinstance(v, bool)


def _validate(value, node, path, defs, errors, icons, depth):
	if depth > MAX_DEPTH + 2:
		errors.append(f"{path}: nested too deeply.")
		return
	node = _resolve(node, defs)
	ref = node.get("$ref")
	if ref in BUILTIN_REFS:
		_validate_builtin(ref, value, path, errors, icons)
		return
	if "enum" in node:
		if value not in node["enum"]:
			errors.append(f"{path}: must be one of {', '.join(map(str, node['enum']))}.")
		return
	typ = node.get("type")
	if typ == "string":
		if not isinstance(value, str):
			errors.append(f"{path}: must be text.")
			return
		if len(value) > node.get("maxLength", 10_000):
			errors.append(f"{path}: must be at most {node['maxLength']} characters.")
		if len(value) < node.get("minLength", 0):
			errors.append(f"{path}: must be at least {node['minLength']} characters.")
		if node.get("pattern") and not re.fullmatch(node["pattern"], value):
			errors.append(f"{path}: isn't in the expected format.")
	elif typ in ("integer", "number"):
		if not (_is_int(value) if typ == "integer" else _is_num(value)):
			errors.append(f"{path}: must be a {'whole number' if typ == 'integer' else 'number'}.")
			return
		if "minimum" in node and value < node["minimum"]:
			errors.append(f"{path}: must be at least {node['minimum']}.")
		if "maximum" in node and value > node["maximum"]:
			errors.append(f"{path}: must be at most {node['maximum']}.")
	elif typ == "boolean":
		if not isinstance(value, bool):
			errors.append(f"{path}: must be true or false.")
	elif typ == "array":
		if not isinstance(value, list):
			errors.append(f"{path}: must be a list.")
			return
		if len(value) > node.get("maxItems", 0):
			errors.append(f"{path}: can have at most {node.get('maxItems', 0)} items.")
		if len(value) < node.get("minItems", 0):
			errors.append(f"{path}: needs at least {node['minItems']} items.")
		for i, item in enumerate(value[: node.get("maxItems", 0)]):
			_validate(item, node["items"], f"{path}[{i}]", defs, errors, icons, depth + 1)
	elif typ == "object":
		if not isinstance(value, dict):
			errors.append(f"{path}: must be an object.")
			return
		props = node.get("properties", {})
		for key in value:
			if key not in props:
				errors.append(f"{path}.{key}: isn't a known setting.")
		for key in node.get("required", []):
			if value.get(key) in (None, ""):
				errors.append(f"{path}.{key}: is required.")
		for key, sub in props.items():
			if key in value and value[key] is not None:
				_validate(value[key], sub, f"{path}.{key}", defs, errors, icons, depth + 1)


def _validate_builtin(ref, value, path, errors, icons):
	if ref == "studio://rich-text":
		if not isinstance(value, str):
			errors.append(f"{path}: must be text.")
		elif len(value) > MAX_RICH_LENGTH:
			errors.append(f"{path}: must be at most {MAX_RICH_LENGTH} characters.")
	elif ref == "studio://icon":
		if not isinstance(value, str) or (icons is not None and value and value not in icons):
			errors.append(f"{path}: isn't an available icon.")
	elif ref == "studio://image":
		if not isinstance(value, dict):
			errors.append(f"{path}: must be an image.")
			return
		unknown = set(value) - {"src", "asset", "alt", "decorative", "width", "height"}
		if unknown:
			errors.append(f"{path}: unknown image settings: {', '.join(sorted(unknown))}.")
		asset = value.get("asset")
		if asset is not None and not (isinstance(asset, str) and ASSET_NAME.match(asset)):
			errors.append(f"{path}.asset: isn't a media library image.")
		src = None if asset else value.get("src")
		if isinstance(src, str) and src.startswith("/files/") and src.lower().endswith(".svg"):
			errors.append(f"{path}.src: uploaded SVG files can't be used; use PNG, JPEG or WebP.")
		elif src and not is_public_image(src):
			errors.append(
				f"{path}.src: images must be public files under /files/ or /assets/ (private files can't be used)."
			)
		alt = value.get("alt") or ""
		if not isinstance(alt, str) or len(alt) > 250:
			errors.append(f"{path}.alt: must be text of at most 250 characters.")
		elif src and not asset and not alt.strip() and not value.get("decorative"):
			errors.append(f"{path}.alt: describe the image, or mark it as decorative.")
		for dim in ("width", "height"):
			if (
				dim in value
				and value[dim] is not None
				and not (_is_int(value[dim]) and 1 <= value[dim] <= 8000)
			):
				errors.append(f"{path}.{dim}: must be between 1 and 8000.")
	elif ref == "studio://link":
		if not isinstance(value, dict):
			errors.append(f"{path}: must be a link.")
			return
		unknown = set(value) - {"type", "page", "anchor", "url", "new_tab"}
		if unknown:
			errors.append(f"{path}: unknown link settings: {', '.join(sorted(unknown))}.")
		kind = value.get("type", "none")
		if kind not in ("none", "page", "anchor", "url"):
			errors.append(f"{path}.type: must be none, page, anchor or url.")
		elif kind == "page" and not (isinstance(value.get("page"), str) and PAGE_NAME.match(value["page"])):
			errors.append(f"{path}.page: choose a page.")
		elif kind == "anchor" and not (
			isinstance(value.get("anchor"), str) and ANCHOR.match(value["anchor"].lstrip("#"))
		):
			errors.append(f"{path}.anchor: anchors use lowercase letters, numbers and hyphens.")
		elif kind == "url" and not is_safe_url(value.get("url")):
			errors.append(f"{path}.url: only https, http, mailto and tel links are allowed.")
		if (
			"anchor" in value
			and kind == "page"
			and value["anchor"]
			and not ANCHOR.match(str(value["anchor"]).lstrip("#"))
		):
			errors.append(f"{path}.anchor: anchors use lowercase letters, numbers and hyphens.")


# ---------------------------------------------------------------- defaults and transforms


def apply_defaults(value, schema, defs=None):
	"""Fill missing object keys from schema defaults (recursively into objects, not into list items)."""
	defs = defs if defs is not None else (schema.get("$defs") or {})
	node = _resolve(schema, defs)
	if node.get("type") != "object":
		return value
	value = dict(value or {})
	for key, sub in node.get("properties", {}).items():
		sub_r = _resolve(sub, defs)
		if key not in value and "default" in sub_r:
			value[key] = _copy(sub_r["default"])
		elif key in value and isinstance(value[key], dict) and sub_r.get("type") == "object":
			value[key] = apply_defaults(value[key], sub_r, defs)
	return value


def _copy(v):
	import copy

	return copy.deepcopy(v)


def transform(value, schema, ref: str, fn, defs=None):
	"""Return a copy of value with fn applied to every value typed by the built-in `ref`."""
	defs = defs if defs is not None else (schema.get("$defs") or {})
	node = _resolve(schema, defs)
	if node.get("$ref") == ref:
		return fn(value)
	if node.get("type") == "object" and isinstance(value, dict):
		props = node.get("properties", {})
		return {k: (transform(v, props[k], ref, fn, defs) if k in props else v) for k, v in value.items()}
	if node.get("type") == "array" and isinstance(value, list):
		return [transform(v, node["items"], ref, fn, defs) for v in value]
	return value


def collect(value, schema, ref: str, defs=None) -> list:
	"""All values in `value` typed by the built-in `ref` (e.g. every link, to check page references)."""
	found = []
	transform(value, schema, ref, lambda v: found.append(v) or v, defs)
	return found
