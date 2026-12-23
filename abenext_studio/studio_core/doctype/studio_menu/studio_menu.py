import re

import frappe
from frappe import _

from abenext_studio.engine.ids import is_item_id, new_item_id
from abenext_studio.engine.sanitize import is_safe_url
from abenext_studio.engine.revisions import StudioDraftDocument

ANCHOR = re.compile(r"^[a-z][a-z0-9-]{0,62}$")


class StudioMenu(StudioDraftDocument):
	def validate(self):
		if not frappe.db.exists("Studio Website", self.website):
			frappe.throw(_("Website {0} doesn't exist.").format(self.website))
		seen = set()
		for item in self.items:
			if not is_item_id(item.item_id) or item.item_id in seen:
				item.item_id = new_item_id()
			seen.add(item.item_id)
		top_level = {i.item_id for i in self.items if not i.parent_item_id}
		for item in self.items:
			label = _("Item {0}").format(item.idx)
			if item.link_type == "Page":
				if not item.page:
					frappe.throw(_("{0}: choose a page.").format(label))
				if frappe.db.get_value("Studio Page", item.page, "website") != self.website:
					frappe.throw(_("{0}: the page must belong to this website.").format(label))
				item.url = None
				item.anchor = (item.anchor or "").strip().lower().lstrip("#") or None  # a section of that page
				if item.anchor and not ANCHOR.match(item.anchor):
					frappe.throw(_("{0}: enter an anchor such as industries.").format(label))
			elif item.link_type == "Anchor":
				item.anchor = (item.anchor or "").strip().lower().lstrip("#")
				if not ANCHOR.match(item.anchor):
					frappe.throw(_("{0}: enter an anchor such as industries.").format(label))
			elif item.link_type == "Heading":
				# A label without a link: names a menu with sub-items, or a group inside one.
				item.page = item.url = item.anchor = None
			elif item.link_type == "External URL":
				if not is_safe_url(item.url):
					frappe.throw(
						_("{0}: links must be a path on this site (/pricing) or start with https://, http://, mailto: or tel:.").format(label)
					)
				item.url = item.url.strip()
				item.page = None
			if item.parent_item_id:
				if item.parent_item_id == item.item_id or item.parent_item_id not in top_level:
					frappe.throw(
						_(
							"{0}: a sub-item must sit under a top-level item of this menu (one level of nesting)."
						).format(label)
					)
