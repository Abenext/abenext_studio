"""Section validation against the component registry (architecture §7.3, §7.4).

Runs in the Studio Page controller, so every route (Studio, Desk, REST, code) gets the same rules:

* new sections, and sections switched to another component, must use an installed component;
* a section whose component has since been removed stays in the draft as "unavailable" and is left
  untouched (publication is blocked for that page in Milestone 1.4);
* props, style, animation and phone settings are validated against the component's schemas; empty
  props on a new section are filled from the component defaults; rich text is sanitised on save;
* links to pages must point at pages of the same website.

Problems are raised together, each with its section and field path, and are also returned to the
Studio shell in ``studio_errors`` so it can point at the exact field.
"""

import json

import frappe
from frappe import _

from abenext_studio.engine import blocks
from abenext_studio.engine import schema as S
from abenext_studio.engine.icons import icon_names
from abenext_studio.engine.registry import NONE_PRESET, Component, get_registry
from abenext_studio.engine.sanitize import sanitize_rich_text


class SectionValidationError(frappe.ValidationError):
	pass


def _obj(value) -> dict:
	if value in (None, ""):
		return {}
	if isinstance(value, dict):
		return value
	try:
		v = json.loads(value)
	except ValueError:
		return {}
	return v if isinstance(v, dict) else {}


def _dump(obj: dict) -> str | None:
	return json.dumps(obj, sort_keys=True) if obj else None


def check_animation(comp: Component, animation: dict) -> list[str]:
	reg = get_registry()
	errors = []
	for target, conf in animation.items():
		where = f"animation.{target}"
		spec = comp.targets.get(target)
		if not spec:
			errors.append(f"{where}: this component has no animation target called '{target}'.")
			continue
		if not isinstance(conf, dict) or set(conf) - {"preset", "options"}:
			errors.append(f"{where}: must contain a preset and its options.")
			continue
		preset_id = conf.get("preset")
		if preset_id not in spec["allowed"]:
			errors.append(f"{where}.preset: choose one of {', '.join(spec['allowed'])}.")
			continue
		if preset_id == NONE_PRESET:
			if conf.get("options"):
				errors.append(f"{where}.options: 'none' takes no options.")
			continue
		preset = reg.preset(preset_id)
		if not preset:
			errors.append(f"{where}.preset: '{preset_id}' isn't installed.")
			continue
		errors += S.validate(conf.get("options") or {}, preset.options_schema, f"{where}.options")
	return errors


def check_responsive(comp: Component, responsive: dict) -> list[str]:
	errors = []
	allowed = comp.manifest.get("responsive") or {}
	unknown = set(responsive) - {"mobile_variant", "hide_on_mobile"}
	if unknown:
		errors.append(f"responsive: unknown settings {', '.join(sorted(unknown))}.")
	mv = responsive.get("mobile_variant")
	if mv and mv not in allowed.get("mobile_variants", []):
		errors.append(f"responsive.mobile_variant: '{mv}' can't be used on phones for this component.")
	hide = responsive.get("hide_on_mobile", [])
	if not isinstance(hide, list) or any(h not in allowed.get("hideable", {}) for h in hide):
		names = ", ".join(allowed.get("hideable", {})) or "nothing"
		errors.append(f"responsive.hide_on_mobile: this component can hide {names}.")
	return errors


def page_names(website: str, own: str | None = None) -> set:
	names = set(frappe.get_all("Studio Page", filters={"website": website}, pluck="name"))
	return names | ({own} if own else set())


def check_settings(comp: Component, values: dict, pages: set, icons=None) -> tuple[dict, list[str]]:
	"""Check one section's layout and settings. Returns the cleaned settings and 'path: problem' strings."""
	errors = []
	if values.get("variant") not in comp.variant_ids:
		errors.append(f"variant: choose one of {', '.join(comp.variant_ids)}.")
	try:
		props = S.transform(_obj(values.get("props")), comp.props_schema, "studio://rich-text", sanitize_rich_text)
	except Exception:  # a value of the wrong shape: the check below says which
		props = _obj(values.get("props"))
	errors += S.validate(props, comp.props_schema, "props", icons=icons or icon_names())
	for target in S.collect(props, comp.props_schema, "studio://link"):
		if isinstance(target, dict) and target.get("type") == "page" and target.get("page") not in pages:
			errors.append(
				f"props: a link points to the page '{target.get('page')}', which isn't part of this website."
			)
	style = _obj(values.get("style"))
	errors += S.validate(style, comp.style_schema, "style")
	animation = _obj(values.get("animation"))
	errors += check_animation(comp, animation)
	responsive = _obj(values.get("responsive"))
	errors += check_responsive(comp, responsive)
	return {"props": props, "style": style, "animation": animation, "responsive": responsive}, errors


def validate_page_sections(page) -> None:
	"""Validate and normalise page.sections in place; raise SectionValidationError with every problem."""
	reg = get_registry()
	icons = icon_names()
	before = page.get_doc_before_save() if not page.is_new() else None
	before_by_id = {s.section_id: s for s in before.sections} if before else {}
	pages = page_names(page.website, page.name)
	shared = blocks.load(page.website) if any(s.get("block") for s in page.sections) else {}
	problems: list[dict] = []

	for s in page.sections:
		label = s.label or s.component or _("Section")
		prev = before_by_id.get(s.section_id)
		if s.get("block"):
			block = shared.get(s.get("block"))
			if not block:
				problems.append(
					{"section_id": s.section_id, "idx": s.idx, "label": label, "path": "block", "message": "the shared header or footer doesn't exist any more."}
				)
				continue
			s.mode = "Block reference"
			s.component, s.component_version = block["component"], block["component_version"]
			s.variant = s.props = s.style = s.animation = s.responsive = None
			continue
		s.mode = "Inline"
		comp = reg.resolve(s.component, s.component_version)
		if not comp:
			if prev is None or prev.component != s.component:
				problems.append(
					{
						"section_id": s.section_id,
						"idx": s.idx,
						"label": label,
						"path": "component",
						"message": f"the component {s.component} isn't installed.",
					}
				)
			continue

		is_new_use = prev is None or prev.component != s.component
		s.component_version = comp.version
		if not s.variant:
			s.variant = comp.manifest["defaults"].get("variant") or comp.variant_ids[0]
		values = {k: s.get(k) for k in ("variant", "props", "style", "animation", "responsive")}
		if is_new_use:
			for key in ("props", "style"):
				if not _obj(values[key]):
					values[key] = comp.default_section()[key]
		clean, errors = check_settings(comp, values, pages, icons)

		for e in errors:
			path, _sep, message = e.partition(": ")
			problems.append(
				{"section_id": s.section_id, "idx": s.idx, "label": label, "path": path, "message": message}
			)
		s.props, s.style, s.animation, s.responsive = (
			_dump(clean["props"]),
			_dump(clean["style"]),
			_dump(clean["animation"]),
			_dump(clean["responsive"]),
		)

	if problems:
		frappe.local.response["studio_errors"] = problems
		lines = [f"Section {p['idx']} ({p['label']}): {p['path']}: {p['message']}" for p in problems[:8]]
		if len(problems) > 8:
			lines.append(_("…and {0} more.").format(len(problems) - 8))
		frappe.throw(
			"<br>".join(frappe.utils.escape_html(x) for x in lines),
			SectionValidationError,
			title=_("Some section settings aren't valid"),
		)


def guard_props(page, before) -> None:
	"""Content Editors may change only props whose x-role is content (field-level, §7.4)."""
	from abenext_studio.engine import guard

	reg = get_registry()
	old_by_id = {s.section_id: s for s in before.sections}
	for s in page.sections:
		prev = old_by_id.get(s.section_id)
		if not prev or s.get("block"):
			continue
		old, new = _obj(prev.props), _obj(s.props)
		changed = sorted(k for k in set(old) | set(new) if guard._norm(old.get(k)) != guard._norm(new.get(k)))
		if not changed:
			continue
		comp = reg.resolve(s.component, s.component_version)
		if not comp:
			guard.refuse([f"props ({s.component})"], _("an unavailable component's settings"))
		design = [k for k in changed if comp.role_of(k) != "content"]
		if design:
			guard.refuse(
				[f"props.{k}" for k in design],
				_("design settings of the {0} section").format(comp.manifest["name"]),
			)
