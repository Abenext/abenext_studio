import json
import re

import frappe
from frappe import _

from abenext_studio.engine import guard
from abenext_studio.engine.ids import is_section_id, new_section_id
from abenext_studio.engine.revisions import StudioDraftDocument
from abenext_studio.engine.routing import RouteError, check_detail_route, check_route
from abenext_studio.engine.sections import guard_props, validate_page_sections

COMPONENT_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)+$")
ANCHOR = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
MAX_JSON_BYTES = 200_000
PAGE_DESIGN_FIELDS = ("route", "status", "page_type", "content_type")
SECTION_DESIGN_FIELDS = (
	"component",
	"component_version",
	"variant",
	"style",
	"animation",
	"responsive",
	"anchor",
	"visibility",
	"hidden",
	"mode",
)


def _as_obj(value, label, idx):
	if value in (None, ""):
		return {}
	if isinstance(value, str):
		if len(value.encode()) > MAX_JSON_BYTES:
			frappe.throw(_("Section {0}: {1} is too large.").format(idx, label))
		try:
			value = json.loads(value)
		except ValueError:
			frappe.throw(_("Section {0}: {1} must be valid JSON.").format(idx, label))
	if not isinstance(value, dict):
		frappe.throw(_("Section {0}: {1} must be a JSON object.").format(idx, label))
	return value


class StudioPage(StudioDraftDocument):
	def validate(self):
		if not frappe.db.exists("Studio Website", self.website):
			frappe.throw(_("Website {0} doesn't exist.").format(self.website))
		self.page_type = self.page_type or "Standard"
		try:
			if self.page_type == "Collection detail":
				self.route = check_detail_route(self.route)
			else:
				self.content_type = None
				self.route = check_route(self.route)
		except RouteError as e:
			frappe.throw(str(e), title=_("Route not allowed"))
		if self.page_type == "Collection detail":
			self.validate_detail_page()
		self.validate_route_unique()
		self.validate_sections()
		if not self.is_new() and guard.guard_active(self):
			self.guard_design_changes()
		validate_page_sections(self)
		if self.route == "/" and self.status == "Excluded":
			frappe.throw(_("The home page can't be excluded from the website."))

	def validate_detail_page(self):
		if not self.content_type or not frappe.db.get_value(
			"Studio Content Type", self.content_type, "doctype_name"
		):
			frappe.throw(_("Choose the collection this detail page shows."))
		other = frappe.db.get_value(
			"Studio Page",
			{
				"website": self.website,
				"content_type": self.content_type,
				"page_type": "Collection detail",
				"name": ["!=", self.name or ""],
			},
			"title",
		)
		if other:
			frappe.throw(_("The page “{0}” already shows this collection's records.").format(other))
		if frappe.db.get_value("Studio Website", self.website, "home_page") == self.name:
			frappe.throw(_("The home page can't be a collection detail page."))

	def validate_route_unique(self):
		owner = frappe.db.get_value(
			"Studio Route",
			{"website": self.website, "route": self.route},
			["ref_doctype", "ref_name"],
			as_dict=True,
		)
		if owner and not (owner.ref_doctype == self.doctype and owner.ref_name == self.name):
			title = (
				frappe.db.get_value(owner.ref_doctype, owner.ref_name, "title")
				if owner.ref_doctype == "Studio Page"
				else owner.ref_name
			)
			frappe.throw(
				_("The route {0} is already used by {1}.").format(self.route, title or owner.ref_name),
				frappe.DuplicateEntryError,
				title=_("Route already in use"),
			)

	def validate_sections(self):
		seen_ids, seen_anchors = set(), set()
		others = set()
		ids = [s.section_id for s in self.sections if s.section_id]
		if ids:
			others = set(
				frappe.get_all(
					"Studio Page Section",
					filters={
						"section_id": ["in", ids],
						"parent": ["!=", self.name or ""],
						"parenttype": "Studio Page",
					},
					pluck="section_id",
				)
			)
		for s in self.sections:
			if not is_section_id(s.section_id) or s.section_id in seen_ids or s.section_id in others:
				s.section_id = new_section_id()
			seen_ids.add(s.section_id)
			if not COMPONENT_ID.match(s.component or ""):
				frappe.throw(_("Section {0}: the component id must look like hero.split.").format(s.idx))
			if s.anchor:
				s.anchor = s.anchor.strip().lower().lstrip("#")
				if not ANCHOR.match(s.anchor):
					frappe.throw(
						_(
							"Section {0}: anchors use lowercase letters, numbers and hyphens and start with a letter."
						).format(s.idx)
					)
				if s.anchor in seen_anchors:
					frappe.throw(
						_("Section {0}: the anchor #{1} is already used on this page.").format(
							s.idx, s.anchor
						)
					)
				seen_anchors.add(s.anchor)
			for field in ("props", "style", "animation", "responsive"):
				obj = _as_obj(s.get(field), field, s.idx)
				s.set(field, json.dumps(obj, sort_keys=True) if obj else None)

	def guard_design_changes(self):
		changed = guard.changed_fields(self, PAGE_DESIGN_FIELDS)
		if changed:
			guard.refuse(changed, _("the route or publishing status"))
		before = self.get_doc_before_save()
		old = [s.section_id for s in before.sections]
		new = [s.section_id for s in self.sections]
		if old != new:
			guard.refuse(["sections"], _("which sections are on the page, or their order"))
		old_by_id = {s.section_id: s for s in before.sections}
		for s in self.sections:
			prev = old_by_id.get(s.section_id)
			diff = [f for f in SECTION_DESIGN_FIELDS if guard._norm(s.get(f)) != guard._norm(prev.get(f))]
			if diff:
				guard.refuse(diff, _("a section's layout, style or motion"))
		guard_props(self, before)

	def on_update(self):
		self.sync_route()

	def sync_route(self):
		row = frappe.db.get_value(
			"Studio Route", {"ref_doctype": self.doctype, "ref_name": self.name}, "name"
		)
		if row:
			frappe.db.set_value(
				"Studio Route",
				row,
				{
					"route": self.route,
					"website": self.website,
					"kind": "Collection pattern" if self.page_type == "Collection detail" else "Page",
				},
				update_modified=False,
			)
		else:
			frappe.get_doc(
				{
					"doctype": "Studio Route",
					"website": self.website,
					"route": self.route,
					"kind": "Collection pattern" if self.page_type == "Collection detail" else "Page",
					"ref_doctype": self.doctype,
					"ref_name": self.name,
				}
			).insert(ignore_permissions=True)

	def on_trash(self):
		if (
			frappe.db.get_value("Studio Website", self.website, "home_page") == self.name
			and not frappe.flags.studio_deleting_website
		):
			frappe.throw(_("The home page can't be deleted."))
		menus = frappe.get_all(
			"Studio Menu Item",
			filters={"page": self.name, "parenttype": "Studio Menu"},
			pluck="parent",
			distinct=True,
		)
		if menus and not frappe.flags.studio_deleting_website:
			names = [frappe.db.get_value("Studio Menu", m, "menu_name") for m in menus]
			frappe.throw(
				_("This page is linked from these menus: {0}. Remove it from the menus first.").format(
					", ".join(names)
				)
			)
		frappe.db.delete("Studio Route", {"ref_doctype": self.doctype, "ref_name": self.name})
		super().on_trash()
