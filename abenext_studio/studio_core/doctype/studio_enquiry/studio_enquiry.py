# Copyright (c) 2026, Abenext. All rights reserved.

import frappe
from frappe import _
from frappe.model.document import Document

WRITTEN_BY_VISITOR = ("full_name", "email", "company", "phone", "interest", "message", "answers", "page_route")


class StudioEnquiry(Document):
	def validate(self):
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if before and any((self.get(f) or "") != (before.get(f) or "") for f in WRITTEN_BY_VISITOR):
			frappe.throw(_("What a visitor wrote can't be changed. Use the notes instead."))
