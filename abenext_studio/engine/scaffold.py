"""Starting records for a new Studio website: theme, home page and menus.

Customers never start from a blank canvas in the finished product: the onboarding wizard (Phase 3) creates the
website from a template. Until templates exist, this scaffold gives every website a valid, neutral starting point.
"""

import json

import frappe
from frappe import _

from abenext_studio.engine.theme import default_tokens


def _insert(doc: dict):
	d = frappe.get_doc(doc)
	d.flags.ignore_studio_guard = True
	d.insert(ignore_permissions=True)
	return d


def scaffold_website(website) -> dict:
	theme = _insert(
		{
			"doctype": "Studio Theme",
			"website": website.name,
			"theme_name": _("{0} theme").format(website.website_name),
			"tokens": json.dumps(default_tokens()),
		}
	)
	home = _insert(
		{
			"doctype": "Studio Page",
			"website": website.name,
			"title": _("Home"),
			"route": "/",
			"status": "Included",
		}
	)
	header = _insert(
		{
			"doctype": "Studio Menu",
			"website": website.name,
			"menu_name": _("Main menu"),
			"location": "Header",
			"items": [{"label": _("Home"), "link_type": "Page", "page": home.name}],
		}
	)
	footer = _insert(
		{
			"doctype": "Studio Menu",
			"website": website.name,
			"menu_name": _("Footer menu"),
			"location": "Footer",
		}
	)
	# Link the starting records without counting it as an edit of the website.
	frappe.db.set_value(
		"Studio Website", website.name, {"theme": theme.name, "home_page": home.name}, update_modified=False
	)
	website.theme, website.home_page = theme.name, home.name
	return {"theme": theme.name, "home_page": home.name, "menus": [header.name, footer.name]}
