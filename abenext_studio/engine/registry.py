"""Component and animation preset registries (architecture §7, §9).

Sources, in order:
1. the engine's own ``abenext_studio/components/`` and ``abenext_studio/motion/presets/``;
2. folders that installed apps declare in their hooks::

       studio_components = ["my_app/studio/components"]  # relative to the app's folder
       studio_animation_presets = ["my_app/studio/presets"]  # (the one containing the package)

Apps registered this way are trusted code packs installed by a system administrator. Imported template
packages can never add components or presets.

Every component and preset is validated when the registry is built. Invalid entries are left out and
reported with a clear reason (``Registry.problems``). A component whose dependencies are missing is
left out too. One implementation per major version may be installed; ``get(id, major)`` returns that
implementation and ``latest(id)`` the newest major.
"""

import json
import os
import re
from dataclasses import dataclass, field

import frappe

from abenext_studio.engine import semver
from abenext_studio.engine.css_check import check_css, check_js, component_scope, preset_scope
from abenext_studio.engine.schema import ROLES, apply_defaults, check_schema, validate
from abenext_studio.engine.templating import check_template, compile_template

ENGINE_VERSION = "1.0.0"
# Sections that show one record; they belong on collection detail pages only.
DETAIL_COMPONENTS = ("collection.detail", "collection.product-detail")
COMPONENT_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\.[a-z0-9]+(?:-[a-z0-9]+)*$")
PRESET_ID = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
SLUG = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
CATEGORIES = (
	"site", "hero", "features", "cards", "cta", "content", "media", "social-proof", "pricing", "faq",
	"contact", "layout",
)  # fmt: skip
PRESET_CATEGORIES = ("entrance", "text", "number", "loop", "interaction", "scroll")
LANDMARKS = ("banner", "contentinfo", "navigation", "main", "region", "none")

COMPONENT_KEYS_REQUIRED = (
	"id",
	"version",
	"name",
	"category",
	"description",
	"engine",
	"props_schema",
	"variants",
	"defaults",
)
COMPONENT_KEYS_OPTIONAL = (
	"tags",
	"style_schema",
	"responsive",
	"animations",
	"a11y",
	"migrations",
	"requires",
	"capabilities",
)
# Engine services a component may ask for. Its own script still can't make network requests:
# "forms" adds the engine's form helper, which posts only to Studio's own enquiry endpoint.
CAPABILITIES = ("forms",)
PRESET_KEYS_REQUIRED = (
	"id",
	"version",
	"name",
	"description",
	"category",
	"targets",
	"options_schema",
	"reduced_motion",
	"loops",
)
PRESET_KEYS_OPTIONAL = ("devices", "engine")

NONE_PRESET = "none"
MAX_MANIFEST_BYTES = 256_000
MAX_TEMPLATE_BYTES = 64_000


class RegistryError(frappe.ValidationError):
	pass


@dataclass
class Preset:
	id: str
	version: str
	app: str
	path: str
	manifest: dict
	js: str
	css: str

	@property
	def options_schema(self) -> dict:
		return self.manifest["options_schema"]

	def default_options(self) -> dict:
		return apply_defaults({}, self.options_schema)


@dataclass
class Component:
	id: str
	version: str
	app: str
	path: str
	manifest: dict
	template_source: str
	css: str
	js: str | None
	preview: str | None
	_template: object = field(default=None, repr=False)

	@property
	def capabilities(self) -> tuple:
		return tuple(self.manifest.get("capabilities") or ())

	@property
	def major(self) -> int:
		return semver.major(self.version)

	@property
	def css_class(self) -> str:
		return "stu-c-" + self.id.replace(".", "-")

	@property
	def props_schema(self) -> dict:
		return self.manifest["props_schema"]

	@property
	def style_schema(self) -> dict:
		return self.manifest.get("style_schema") or {"type": "object", "properties": {}}

	@property
	def variant_ids(self) -> list[str]:
		return [v["id"] for v in self.manifest["variants"]]

	@property
	def targets(self) -> dict:
		return (self.manifest.get("animations") or {}).get("targets") or {}

	def role_of(self, prop: str) -> str | None:
		sub = self.props_schema.get("properties", {}).get(prop)
		return sub.get("x-role") if isinstance(sub, dict) else None

	def template(self):
		if self._template is None:
			self._template = compile_template(self.template_source, f"{self.id}/template.html")
		return self._template

	def default_section(self) -> dict:
		d = self.manifest["defaults"]
		return {
			"component": self.id,
			"component_version": self.version,
			"variant": d.get("variant") or self.variant_ids[0],
			"props": apply_defaults(d.get("props") or {}, self.props_schema),
			"style": apply_defaults(d.get("style") or {}, self.style_schema),
			"animation": {},
		}


@dataclass
class Registry:
	components: dict = field(default_factory=dict)  # (id, major) -> Component
	presets: dict = field(default_factory=dict)  # id -> Preset
	problems: list = field(default_factory=list)  # {"kind", "id", "source", "errors"}
	fingerprint: str = ""

	def get(self, component_id: str, major: int | None = None) -> Component | None:
		if major is None:
			return self.latest(component_id)
		return self.components.get((component_id, major))

	def latest(self, component_id: str) -> Component | None:
		majors = [m for (cid, m) in self.components if cid == component_id]
		return self.components[(component_id, max(majors))] if majors else None

	def resolve(self, component_id: str, version: str | None) -> Component | None:
		"""The installed implementation for a section's saved component_version (same major)."""
		if version and semver.is_version(version):
			return self.get(component_id, semver.major(version))
		return self.latest(component_id)

	def list_latest(self) -> list[Component]:
		ids = sorted({cid for (cid, _m) in self.components})
		return [self.latest(cid) for cid in ids]

	def preset(self, preset_id: str) -> Preset | None:
		return self.presets.get(preset_id)


# ---------------------------------------------------------------- sources


def _sources(hook: str, engine_dir: str) -> list[tuple[str, str]]:
	out = [("abenext_studio", frappe.get_app_path("abenext_studio", *engine_dir.split("/")))]
	for app in frappe.get_installed_apps():
		if app == "abenext_studio":
			continue
		for rel in frappe.get_hooks(hook, app_name=app) or []:
			path = _hook_path(app, rel)
			if path:
				out.append((app, path))
	return out


def _hook_path(app: str, rel: str) -> str | None:
	"""Resolve a hook path relative to the app's folder; paths escaping the app are ignored."""
	root = os.path.realpath(os.path.dirname(frappe.get_app_path(app)))
	path = os.path.realpath(os.path.join(root, rel))
	return path if os.path.commonpath([root, path]) == root else None


def _read(path: str, limit: int) -> str | None:
	if not os.path.isfile(path):
		return None
	if os.path.getsize(path) > limit:
		raise ValueError(f"{os.path.basename(path)} is larger than {limit // 1000} KB")
	with open(path, encoding="utf-8") as f:
		return f.read()


def _keys(manifest: dict, required, optional, errors):
	missing = [k for k in required if k not in manifest]
	unknown = [k for k in manifest if k not in required and k not in optional]
	if missing:
		errors.append(f"component.json is missing: {', '.join(missing)}.")
	if unknown:
		errors.append(f"component.json has unknown keys: {', '.join(unknown)}.")


# ---------------------------------------------------------------- presets


def load_preset(app: str, json_path: str) -> tuple[Preset | None, list[str]]:
	errors: list[str] = []
	try:
		manifest = json.loads(_read(json_path, MAX_MANIFEST_BYTES) or "")
	except (ValueError, OSError) as e:
		return None, [f"the preset file isn't valid JSON ({e})."]
	if not isinstance(manifest, dict):
		return None, ["the preset file must contain an object."]
	missing = [k for k in PRESET_KEYS_REQUIRED if k not in manifest]
	unknown = [k for k in manifest if k not in PRESET_KEYS_REQUIRED + PRESET_KEYS_OPTIONAL]
	if missing:
		errors.append(f"missing: {', '.join(missing)}.")
	if unknown:
		errors.append(f"unknown keys: {', '.join(unknown)}.")
	pid = manifest.get("id")
	if not (isinstance(pid, str) and PRESET_ID.match(pid)) or pid == NONE_PRESET:
		errors.append("id must be lowercase words joined by hyphens (and not 'none').")
		return None, errors
	if os.path.basename(json_path) != f"{pid}.json":
		errors.append(f"the file must be named {pid}.json.")
	if not semver.is_version(manifest.get("version")):
		errors.append("version must be like 1.0.0.")
	engine = manifest.get("engine", "*")
	if not _range_ok(engine):
		errors.append(f"engine '{engine}' isn't a version range.")
	elif not semver.satisfies(ENGINE_VERSION, engine):
		errors.append(f"needs engine {engine}, but this is {ENGINE_VERSION}.")
	if manifest.get("category") not in PRESET_CATEGORIES:
		errors.append(f"category must be one of: {', '.join(PRESET_CATEGORIES)}.")
	targets = manifest.get("targets")
	if not (isinstance(targets, list) and targets and set(targets) <= {"element", "group"}):
		errors.append("targets must list 'element' and/or 'group'.")
	if manifest.get("reduced_motion") not in ("final-state", "static"):
		errors.append("reduced_motion must be 'final-state' or 'static'.")
	if not isinstance(manifest.get("loops"), bool):
		errors.append("loops must be true or false.")
	schema = manifest.get("options_schema")
	errors += check_schema(schema, "options_schema")
	if isinstance(schema, dict):
		for key, sub in (schema.get("properties") or {}).items():
			if isinstance(sub, dict) and "default" not in sub:
				errors.append(f"options_schema.properties.{key} needs a default.")
	devices = manifest.get("devices", {})
	if not isinstance(devices, dict) or set(devices) - {"mobile"}:
		errors.append("devices may only contain 'mobile'.")
	else:
		mobile = devices.get("mobile", {})
		if not isinstance(mobile, dict) or set(mobile) - {"duration_factor", "disabled"}:
			errors.append("devices.mobile may contain duration_factor and disabled.")
		elif "duration_factor" in mobile and not (
			isinstance(mobile["duration_factor"], int | float) and 0.25 <= mobile["duration_factor"] <= 1.5
		):
			errors.append("devices.mobile.duration_factor must be between 0.25 and 1.5.")

	folder = os.path.dirname(json_path)
	try:
		js = _read(os.path.join(folder, f"{pid}.js"), 32_000)
		css = _read(os.path.join(folder, f"{pid}.css"), 64_000) or ""
	except ValueError as e:
		return None, [*errors, str(e)]
	if js is None:
		errors.append(f"{pid}.js is missing.")
	else:
		errors += [f"{pid}.js: {e}" for e in check_js(js, must_register=f'StudioMotion.register("{pid}"')]
	scope, label, kf = preset_scope(pid)
	errors += [
		f"{pid}.css: {e}" for e in check_css(css, scope_selector=scope, scope_label=label, keyframe_prefix=kf)
	]
	if errors:
		return None, errors
	return Preset(pid, manifest["version"], app, folder, manifest, js, css), []


def _range_ok(spec) -> bool:
	try:
		semver.check_range(spec)
		return True
	except semver.VersionError:
		return False


# ---------------------------------------------------------------- components


def load_component(app: str, folder: str, presets: dict, icons=None) -> tuple[Component | None, list[str]]:
	errors: list[str] = []
	try:
		raw = _read(os.path.join(folder, "component.json"), MAX_MANIFEST_BYTES)
	except ValueError as e:
		return None, [str(e)]
	if raw is None:
		return None, ["component.json is missing."]
	try:
		manifest = json.loads(raw)
	except ValueError as e:
		return None, [f"component.json isn't valid JSON ({e})."]
	if not isinstance(manifest, dict):
		return None, ["component.json must contain an object."]
	_keys(manifest, COMPONENT_KEYS_REQUIRED, COMPONENT_KEYS_OPTIONAL, errors)

	cid = manifest.get("id")
	if not (isinstance(cid, str) and COMPONENT_ID.match(cid)):
		return None, [*errors, "id must look like category.name, for example hero.split."]
	if os.path.basename(folder) != cid:
		errors.append(f"the folder must be named after the id ({cid}).")
	version = manifest.get("version")
	if not semver.is_version(version):
		errors.append("version must be like 1.0.0.")
	engine = manifest.get("engine")
	if not _range_ok(engine):
		errors.append(f"engine '{engine}' isn't a version range.")
	elif not semver.satisfies(ENGINE_VERSION, engine):
		errors.append(f"needs engine {engine}, but this is {ENGINE_VERSION}.")
	for key in ("name", "description"):
		if not (
			isinstance(manifest.get(key), str) and 0 < len(manifest[key]) <= (60 if key == "name" else 240)
		):
			errors.append(f"{key} must be text ({'up to 60' if key == 'name' else 'up to 240'} characters).")
	if manifest.get("category") not in CATEGORIES:
		errors.append(f"category must be one of: {', '.join(CATEGORIES)}.")
	tags = manifest.get("tags", [])
	if not (
		isinstance(tags, list) and len(tags) <= 12 and all(isinstance(t, str) and SLUG.match(t) for t in tags)
	):
		errors.append("tags must be a list of up to 12 lowercase words.")

	props_schema = manifest.get("props_schema")
	caps = manifest.get("capabilities", [])
	if not (isinstance(caps, list) and all(c in CAPABILITIES for c in caps)):
		errors.append(f"capabilities must be a list of: {', '.join(CAPABILITIES)}.")
	errors += check_schema(props_schema, "props_schema", require_roles=True)
	style_schema = manifest.get("style_schema", {"type": "object", "properties": {}})
	errors += check_schema(style_schema, "style_schema")
	if isinstance(style_schema, dict):
		for key, sub in (style_schema.get("properties") or {}).items():
			if isinstance(sub, dict) and "enum" not in sub and sub.get("type") != "boolean":
				errors.append(
					f"style_schema.properties.{key} must be a choice (enum) or a toggle (boolean); styles use tokens, not free values."
				)
			if isinstance(sub, dict) and sub.get("x-role") not in (None, "design"):
				errors.append(f"style_schema.properties.{key}: styles are always design settings.")

	variants = manifest.get("variants")
	variant_ids = []
	if not (isinstance(variants, list) and 1 <= len(variants) <= 8):
		errors.append("variants must list 1 to 8 layouts.")
	else:
		for i, v in enumerate(variants):
			if not (
				isinstance(v, dict) and SLUG.match(str(v.get("id", ""))) and isinstance(v.get("name"), str)
			):
				errors.append(f"variants[{i}] needs an id (lowercase words) and a name.")
				continue
			if set(v) - {"id", "name", "description"}:
				errors.append(f"variants[{i}] has unknown keys.")
			variant_ids.append(v["id"])
		if len(set(variant_ids)) != len(variant_ids):
			errors.append("variant ids must be unique.")

	responsive = manifest.get("responsive", {})
	if not isinstance(responsive, dict) or set(responsive) - {"mobile_variants", "hideable"}:
		errors.append("responsive may contain mobile_variants and hideable.")
	else:
		mv = responsive.get("mobile_variants", [])
		if not (isinstance(mv, list) and all(m in variant_ids for m in mv)):
			errors.append("responsive.mobile_variants must list variant ids.")
		hide = responsive.get("hideable", {})
		if not (
			isinstance(hide, dict)
			and len(hide) <= 12
			and all(SLUG.match(k.replace("_", "-")) and isinstance(v, str) for k, v in hide.items())
		):
			errors.append("responsive.hideable must map element names to labels.")

	animations = manifest.get("animations", {})
	if not isinstance(animations, dict) or set(animations) - {"targets"}:
		errors.append("animations may only contain targets.")
	else:
		targets = animations.get("targets", {})
		if not isinstance(targets, dict) or len(targets) > 8:
			errors.append("animations.targets must be an object with up to 8 targets.")
			targets = {}
		for name, t in targets.items():
			where = f"animations.targets.{name}"
			if not SLUG.match(name) or not isinstance(t, dict):
				errors.append(f"{where} must be named in lowercase and be an object.")
				continue
			if set(t) - {"label", "kind", "allowed", "default"}:
				errors.append(f"{where} has unknown keys.")
			kind = t.get("kind", "element")
			if kind not in ("element", "group"):
				errors.append(f"{where}.kind must be element or group.")
			allowed = t.get("allowed")
			if not (isinstance(allowed, list) and allowed):
				errors.append(f"{where}.allowed must list presets.")
				continue
			for p in allowed:
				if p == NONE_PRESET:
					continue
				preset = presets.get(p)
				if not preset:
					errors.append(f"{where}: animation preset '{p}' isn't installed.")
				elif kind not in preset.manifest["targets"]:
					errors.append(f"{where}: preset '{p}' can't animate a {kind}.")
			if t.get("default", NONE_PRESET) not in allowed:
				errors.append(f"{where}.default must be one of its allowed presets.")

	a11y = manifest.get("a11y", {})
	if not isinstance(a11y, dict) or set(a11y) - {"landmark", "heading_levels"}:
		errors.append("a11y may contain landmark and heading_levels.")
	elif a11y.get("landmark", "none") not in LANDMARKS:
		errors.append(f"a11y.landmark must be one of: {', '.join(LANDMARKS)}.")

	migrations = manifest.get("migrations", {})
	if not (
		isinstance(migrations, dict)
		and all(
			re.match(r"^\d+->\d+$", k) and isinstance(v, str) and re.match(r"^[a-z_][a-z0-9_.]+$", v)
			for k, v in migrations.items()
		)
	):
		errors.append("migrations must map 'from->to' majors to dotted function paths.")

	requires = manifest.get("requires", {})
	if not (
		isinstance(requires, dict)
		and set(requires) <= {"components"}
		and all(
			isinstance(r, str) and re.match(r"^[a-z0-9.\-]+@[\^~><=0-9. ]+$", r)
			for r in requires.get("components", [])
		)
	):
		errors.append("requires.components must list entries like 'site.header@^1'.")

	defaults = manifest.get("defaults")
	if not isinstance(defaults, dict) or set(defaults) - {"variant", "props", "style"}:
		errors.append("defaults may contain variant, props and style.")
	elif not errors:
		if defaults.get("variant", variant_ids[0]) not in variant_ids:
			errors.append("defaults.variant must be one of the variants.")
		props = apply_defaults(defaults.get("props") or {}, props_schema)
		errors += [f"defaults: {e}" for e in validate(props, props_schema, "props", icons=icons)]
		style = apply_defaults(defaults.get("style") or {}, style_schema)
		errors += [f"defaults: {e}" for e in validate(style, style_schema, "style")]

	try:
		template = _read(os.path.join(folder, "template.html"), MAX_TEMPLATE_BYTES)
		css = _read(os.path.join(folder, "style.css"), 64_000)
		js = _read(os.path.join(folder, "behaviour.js"), 32_000)
	except ValueError as e:
		return None, [*errors, str(e)]
	if template is None:
		errors.append("template.html is missing.")
	else:
		errors += check_template(template, f"{cid}/template.html")
	if css is None:
		errors.append("style.css is missing (it may be empty).")
	else:
		scope, label, kf = component_scope(cid)
		errors += [
			f"style.css: {e}"
			for e in check_css(css, scope_selector=scope, scope_label=label, keyframe_prefix=kf)
		]
	if js is not None:
		errors += [
			f"behaviour.js: {e}" for e in check_js(js, must_register=f'StudioComponents.register("{cid}"')
		]
	preview = os.path.join(folder, "preview.webp")
	if errors:
		return None, errors
	return Component(
		cid,
		version,
		app,
		folder,
		manifest,
		template,
		css or "",
		js,
		preview if os.path.isfile(preview) else None,
	), []


# ---------------------------------------------------------------- build and cache


def _fingerprint(sources) -> str:
	parts = []
	for _app, base in sources:
		if not os.path.isdir(base):
			continue
		for root, _dirs, files in os.walk(base):
			for f in sorted(files):
				p = os.path.join(root, f)
				parts.append(f"{p}:{os.path.getmtime(p)}")
	return str(hash("|".join(sorted(parts))))


def build(component_sources=None, preset_sources=None, icons=None) -> Registry:
	from abenext_studio.engine.icons import icon_names

	icons = icons if icons is not None else icon_names()
	component_sources = (
		component_sources if component_sources is not None else _sources("studio_components", "components")
	)
	preset_sources = (
		preset_sources
		if preset_sources is not None
		else _sources("studio_animation_presets", "motion/presets")
	)
	reg = Registry(fingerprint=_fingerprint(component_sources + preset_sources))

	for app, base in preset_sources:
		if not os.path.isdir(base):
			continue
		for fname in sorted(os.listdir(base)):
			if not fname.endswith(".json"):
				continue
			preset, errs = load_preset(app, os.path.join(base, fname))
			pid = fname[:-5]
			if errs:
				reg.problems.append({"kind": "preset", "id": pid, "source": app, "errors": errs})
			elif preset.id in reg.presets:
				reg.problems.append(
					{
						"kind": "preset",
						"id": pid,
						"source": app,
						"errors": [f"preset '{pid}' is already provided by {reg.presets[pid].app}."],
					}
				)
			else:
				reg.presets[preset.id] = preset

	for app, base in component_sources:
		if not os.path.isdir(base):
			continue
		for name in sorted(os.listdir(base)):
			folder = os.path.join(base, name)
			if not os.path.isdir(folder) or name.startswith((".", "_")):
				continue
			comp, errs = load_component(app, folder, reg.presets, icons)
			if errs:
				reg.problems.append({"kind": "component", "id": name, "source": app, "errors": errs})
				continue
			key = (comp.id, comp.major)
			if key in reg.components:
				reg.problems.append(
					{
						"kind": "component",
						"id": comp.id,
						"source": app,
						"errors": [
							f"{comp.id} major {comp.major} is already provided by {reg.components[key].app}; only one implementation per major version can be installed."
						],
					}
				)
				continue
			reg.components[key] = comp

	# dependency resolution: drop components whose requirements aren't met (repeat until stable)
	changed = True
	while changed:
		changed = False
		for key, comp in list(reg.components.items()):
			missing = []
			for req in comp.manifest.get("requires", {}).get("components", []):
				dep_id, _, spec = req.partition("@")
				ok = any(
					cid == dep_id and semver.satisfies(c.version, spec)
					for (cid, _m), c in reg.components.items()
				)
				if not ok:
					missing.append(req)
			if missing:
				del reg.components[key]
				reg.problems.append(
					{
						"kind": "component",
						"id": comp.id,
						"source": comp.app,
						"errors": [f"needs {', '.join(missing)}, which isn't installed."],
					}
				)
				changed = True
	return reg


_cache: dict = {}


def get_registry() -> Registry:
	"""The registry for this process. Rebuilt after `bench clear-cache`, and on file changes in developer mode."""
	reg = _cache.get("registry")
	if reg is not None and frappe.conf.developer_mode:
		sources = _sources("studio_components", "components") + _sources(
			"studio_animation_presets", "motion/presets"
		)
		if _fingerprint(sources) != reg.fingerprint:
			reg = None
	if reg is None:
		reg = build()
		_cache["registry"] = reg
	return reg


def clear_registry(*args, **kwargs):
	_cache.pop("registry", None)


def validate_role_split():
	"""Sanity helper used by tests: every top-level prop of every component carries a role."""
	reg = get_registry()
	return {
		c.id: [p for p, s in c.props_schema["properties"].items() if s.get("x-role") not in ROLES]
		for c in reg.list_latest()
	}
