import frappe
from frappe import _
from frappe.model.document import Document

WRITTEN_BY_CLIENT = ("author_name", "message", "page", "page_title", "review_link")


class StudioReviewComment(Document):
	def validate(self):
		before = None if self.is_new() else self.get_doc_before_save()
		if before and any((self.get(f) or "") != (before.get(f) or "") for f in WRITTEN_BY_CLIENT):
			frappe.throw(_("What a client wrote can't be changed. Reply to it instead."))
