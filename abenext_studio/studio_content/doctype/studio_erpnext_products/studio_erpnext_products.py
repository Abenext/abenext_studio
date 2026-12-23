import frappe
from frappe import _

from abenext_studio.licensing.licence import LicensedDocument


class StudioERPNextProducts(LicensedDocument):
	def validate(self):
		if not self.enabled:
			return
		if not frappe.db.exists("DocType", "Item Price"):
			frappe.throw(_("ERPNext isn't installed on this site."))
		if self.show_price:
			row = frappe.db.get_value("Price List", self.price_list, ["enabled", "selling"], as_dict=True) if self.price_list else None
			if not row or not row.enabled or not row.selling:
				frappe.throw(_("Choose a price list that is enabled and used for selling."))
		if self.show_stock:
			if not self.company or not frappe.db.exists("Company", self.company):
				frappe.throw(_("Choose the company whose stock counts."))
			if self.warehouse and frappe.db.get_value("Warehouse", self.warehouse, "company") != self.company:
				frappe.throw(_("Choose a warehouse of {0}.").format(self.company))
