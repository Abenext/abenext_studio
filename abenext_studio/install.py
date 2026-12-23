import frappe

from abenext_studio.licensing.licence import installation_id
from abenext_studio.permissions import ROLE_DESCRIPTIONS, STUDIO_ADMINISTRATOR, STUDIO_ROLES


def ensure_roles() -> list[str]:
	"""Create the Studio roles if they are missing. Safe to run any number of times."""
	created = []
	for role_name in STUDIO_ROLES:
		if frappe.db.exists("Role", role_name):
			continue
		frappe.get_doc(
			{
				"doctype": "Role",
				"role_name": role_name,
				"desk_access": 1,
				"is_custom": 0,
				"description": ROLE_DESCRIPTIONS.get(role_name),
			}
		).insert(ignore_permissions=True)
		created.append(role_name)
	return created


def ensure_route_index():
	"""One registry row per (website, route), enforced by the database as well as by validation."""
	if not frappe.db.has_index("tabStudio Route", "unique_website_route"):
		frappe.db.add_unique("Studio Route", ["website", "route"], constraint_name="unique_website_route")


def after_install():
	ensure_roles()
	ensure_route_index()
	installation_id()
	# The site Administrator can always open Studio after installation.
	admin = frappe.get_doc("User", "Administrator")
	if STUDIO_ADMINISTRATOR not in [r.role for r in admin.roles]:
		admin.append("roles", {"role": STUDIO_ADMINISTRATOR})
		admin.save(ignore_permissions=True)
	frappe.db.commit()
