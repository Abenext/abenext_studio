"""Settings screen API: business details, the website's domain and the limits an administrator sets."""

import frappe
from frappe import _

from abenext_studio.api._util import get_website_name, only_keys, parse
from abenext_studio.api.website import website_payload
from abenext_studio.engine import language, media, retention
from abenext_studio.engine.routing import STATIC_RESERVED
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability
from abenext_studio.studio_core.doctype.studio_settings.studio_settings import LIMITS


@frappe.whitelist(methods=["GET"])
def get_settings() -> dict:
	require_capability("edit_content")
	doc = frappe.get_doc("Studio Website", get_website_name())
	doc.check_permission("read")
	networks = frappe.get_meta("Studio Social Link").get_field("network").options.split("\n")
	return {
		"website": website_payload(doc),
		"networks": [n for n in networks if n],
		"languages": list(language.LANGUAGES),
		"countries": frappe.get_all("Country", pluck="name", order_by="name asc"),
		"site_domain": frappe.local.site,
		"can": {"design": has_capability("design"), "administer": has_capability("administer")},
		"system": _system() if has_capability("administer") else None,
	}


def _system() -> dict:
	doc = frappe.get_single("Studio Settings")
	return {
		"values": {
			**{
				field: limit["default"] if doc.get(field) in (None, "") else int(doc.get(field))
				for field, limit in LIMITS.items()
			},
			"server_addresses": doc.server_addresses or "",
		},
		"limits": LIMITS,
		"media_used": media.used_bytes(),
		"publications": {"last": retention.KEEP_LAST, "days": retention.KEEP_DAYS},
		"reserved": list(STATIC_RESERVED),
	}


@frappe.whitelist(methods=["POST"])
@licensed
def save_system(changes) -> dict:
	"""Change limits and this server's addresses (Studio Administrator)."""
	require_capability("administer")
	changes = only_keys(parse(changes, {}), (*LIMITS, "server_addresses"), _("Settings"))
	doc = frappe.get_doc("Studio Settings")
	for field, value in changes.items():
		doc.set(field, value)
	doc.save()
	return _system()
