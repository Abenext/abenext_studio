import json

import frappe
from frappe import _

from abenext_studio.engine import blocks, guard
from abenext_studio.engine.registry import get_registry
from abenext_studio.engine.revisions import StudioDraftDocument
from abenext_studio.engine.sections import check_settings, page_names

DESIGN_FIELDS = ("title", "area", "component", "component_version", "variant", "style", "animation", "responsive")


class StudioBlock(StudioDraftDocument):
	def validate(self):
		if not frappe.db.exists("Studio Website", self.website):
			frappe.throw(_("Website {0} doesn't exist.").format(self.website))
		other = frappe.db.get_value(
			"Studio Block", {"website": self.website, "area": self.area, "name": ["!=", self.name or ""]}
		)
		if other:
			frappe.throw(_("This website already has a shared {0}.").format(self.area.lower()), frappe.DuplicateEntryError)
		comp = get_registry().resolve(self.component, self.component_version)
		if not comp:
			frappe.throw(_("The component {0} isn't installed.").format(self.component))
		if blocks.area_of(comp) != self.area:
			frappe.throw(_("{0} can't be used as a {1}.").format(comp.manifest["name"], self.area.lower()))
		if not self.is_new() and guard.guard_active(self):
			self.guard_design_changes(comp)
		self.component_version = comp.version
		self.variant = self.variant or comp.manifest["defaults"].get("variant") or comp.variant_ids[0]
		clean, errors = check_settings(
			comp, {k: self.get(k) for k in blocks.BLOCK_FIELDS}, page_names(self.website)
		)
		if errors:
			problems = [
				{"section_id": self.name, "idx": 1, "label": self.title, "path": p, "message": m}
				for p, _sep, m in (e.partition(": ") for e in errors)
			]
			frappe.local.response["studio_errors"] = problems
			frappe.throw(
				"<br>".join(frappe.utils.escape_html(f"{self.title}: {e}") for e in errors[:8]),
				title=_("Some settings aren't valid"),
			)
		for key, value in clean.items():
			self.set(key, json.dumps(value, sort_keys=True) if value else None)

	def guard_design_changes(self, comp):
		changed = guard.changed_fields(self, DESIGN_FIELDS)
		if changed:
			guard.refuse(changed, _("the layout, style or motion of the shared {0}").format(self.area.lower()))
		before = self.get_doc_before_save()
		old, new = (json.loads(d.props or "{}") for d in (before, self))
		design = sorted(
			k
			for k in set(old) | set(new)
			if guard._norm(old.get(k)) != guard._norm(new.get(k)) and comp.role_of(k) != "content"
		)
		if design:
			guard.refuse([f"props.{k}" for k in design], _("design settings of the shared {0}").format(self.area.lower()))

	def on_trash(self):
		pages = blocks.pages_using(self.name)
		if pages and not frappe.flags.studio_deleting_website:
			frappe.throw(
				_("The shared {0} is used on {1} pages. Give those pages their own first.").format(
					self.area.lower(), len(pages)
				)
			)
		super().on_trash()
