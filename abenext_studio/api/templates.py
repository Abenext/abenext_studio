"""Templates API: the template packages installed with Studio and creating a website from one."""

import frappe

from abenext_studio.engine import packages
from abenext_studio.permissions import has_capability, require_capability


@frappe.whitelist(methods=["GET"])
def list_templates() -> dict:
	require_capability("open_studio")
	installs = frappe.get_all(
		"Studio Template Installation",
		fields=["name", "template_id", "template_version", "status", "website", "error", "finished_at"],
		order_by="creation desc",
		limit=20,
	)
	return {
		"templates": packages.list_packages(),
		"has_website": bool(frappe.db.get_value("Studio Website", {}, "name")),
		"can_install": has_capability("administer"),
		"developer_mode": bool(frappe.conf.developer_mode),
		"installations": [
			dict(i, finished_at=str(i.finished_at) if i.finished_at else None) for i in installs
		],
	}


@frappe.whitelist(methods=["POST"])
def create_website_from_template(template: str, idempotency_key: str | None = None) -> dict:
	"""Create this site's Studio website from a template package, as drafts (Studio Administrator)."""
	return packages.create_website(template, idempotency_key=idempotency_key)
