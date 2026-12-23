import frappe
from frappe import _

from abenext_studio.licensing.licence import LicensedDocument
from abenext_studio.engine import content as collections


class StudioContentType(LicensedDocument):
	def validate(self):
		self.key = (self.key or "").strip()
		self.label = (self.label or "").strip()
		self.plural_label = (self.plural_label or "").strip() or self.label
		if not self.is_new():
			before = self.get_doc_before_save()
			if before and before.key != self.key:
				frappe.throw(_("A collection's key never changes."))
			if before and before.doctype_name and before.doctype_name != self.doctype_name:
				frappe.throw(_("A collection's records always stay in {0}.").format(before.doctype_name))
			if before:
				self.keep_list_item_fields(before)
		if not self.website:
			self.website = frappe.db.get_value("Studio Website", {}, "name")
		errors = collections.check_definition(self)
		if errors:
			frappe.throw(
				"<br>".join(errors), collections.CollectionError, title=_("This collection can't be saved")
			)

	def keep_list_item_fields(self, before):
		"""A List field's item fields can be added but not removed or retyped (saved items would lose data)."""
		old = {f.fieldname: f for f in before.fields if f.fieldtype == "List"}
		for f in self.fields:
			if f.fieldname not in old:
				continue
			was = {x["fieldname"]: x["fieldtype"] for x in collections.list_schema(old[f.fieldname].options)[0].get("fields", [])}
			now = {x["fieldname"]: x["fieldtype"] for x in collections.list_schema(f.options)[0].get("fields", [])}
			lost = [n for n, t in was.items() if now.get(n) != t]
			if lost:
				frappe.throw(
					_("{0}: list item fields can only be added ({1} can't be removed or retyped).").format(
						f.label, ", ".join(lost)
					),
					collections.CollectionError,
				)

	def on_update(self):
		if collections.sync(self):
			self.db_set("schema_version", (self.schema_version or 0) + 1, update_modified=False)

	def on_trash(self):
		page = frappe.db.get_value("Studio Page", {"content_type": self.name}, "title")
		if page:
			frappe.throw(_("The page “{0}” shows this collection. Delete that page first.").format(page))
		linked = [
			c.label
			for c in frappe.get_all("Studio Content Type", fields=["name", "label"])
			if c.name != self.name
			and frappe.db.exists(
				"Studio Content Field",
				{
					"parent": c.name,
					"parenttype": "Studio Content Type",
					"fieldtype": "Link",
					"options": self.key,
				},
			)
		]
		if linked:
			frappe.throw(
				_("{0} link to this collection. Remove those fields first.").format(", ".join(linked))
			)
		collections.drop(self)
