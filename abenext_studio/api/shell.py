"""Studio shell API: the boot payload the /studio app starts from."""

import frappe
from frappe.utils import get_fullname

import abenext_studio
from abenext_studio.api import enquiries, reviews
from abenext_studio.engine import customers
from abenext_studio.licensing import licence
from abenext_studio.permissions import get_capabilities, get_studio_roles, require_capability


def _initials(name: str) -> str:
	parts = [p for p in (name or "").replace(".", " ").split() if p]
	if not parts:
		return "?"
	if len(parts) == 1:
		return parts[0][:2].upper()
	return (parts[0][0] + parts[-1][0]).upper()


def _website_summary() -> dict:
	row = frappe.db.get_value("Studio Website", {}, ["name", "website_name", "status"], as_dict=True)
	if not row:
		return {"exists": False, "data_model_available": True}
	return {
		"exists": True,
		"data_model_available": True,
		"name": row.name,
		"website_name": row.website_name,
		"status": row.status,
	}


def build_boot() -> dict:
	"""Everything the shell needs on first paint. Only facts the server knows; nothing invented."""
	user = frappe.session.user
	full_name = get_fullname(user)
	installed = frappe.get_installed_apps()
	capabilities = get_capabilities(user)
	return {
		"user": {
			"name": user,
			"full_name": full_name,
			"initials": _initials(full_name),
			"image": frappe.db.get_value("User", user, "user_image") or None,
		},
		"roles": get_studio_roles(user),
		"capabilities": capabilities,
		"enquiries_new": enquiries.new_count() if capabilities["manage_enquiries"] else 0,
		"environment": {
			"studio_version": abenext_studio.__version__,
			"frappe_version": frappe.__version__,
			"erpnext_installed": "erpnext" in installed,
			"developer_mode": bool(frappe.conf.developer_mode),
			"site": frappe.local.site,
			"time_zone": frappe.utils.get_system_timezone(),
		},
		"reviews_open": reviews.open_count() if capabilities["manage_reviews"] else 0,
		"website": _website_summary(),
		"licence": licence.describe(),
		"customers": customers.is_available(user),
	}


@frappe.whitelist(methods=["GET"])
def get_boot() -> dict:
	require_capability("open_studio")
	return build_boot()


def has_app_permission() -> bool:
	"""Used by the Frappe apps screen: show the Studio tile only to people who can open it."""
	if frappe.session.user == "Guest":
		return False
	return get_capabilities()["open_studio"]
