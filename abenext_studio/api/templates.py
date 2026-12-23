"""Templates API: the template packages installed with Studio and creating a website from one."""

import frappe

from abenext_studio.engine import packages
from abenext_studio.licensing.licence import licensed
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
	installed = {
		i.template_id: i.template_version
		for i in frappe.get_all(
			"Studio Template Installation",
			filters={"status": "Installed", "website": ["is", "set"]},
			fields=["template_id", "template_version", "website"],
			order_by="creation asc",
		)
		if frappe.db.exists("Studio Website", i.get("website"))
	}
	templates = packages.list_packages()
	for t in templates:
		t["installed_version"] = installed.get(t["id"])
	return {
		"templates": templates,
		"has_website": bool(frappe.db.get_value("Studio Website", {}, "name")),
		"can_install": has_capability("administer"),
		"developer_mode": bool(frappe.conf.developer_mode),
		"installations": [
			dict(i, finished_at=str(i.finished_at) if i.finished_at else None) for i in installs
		],
	}


@frappe.whitelist(methods=["POST"])
@licensed
def create_website_from_template(template: str, idempotency_key: str | None = None) -> dict:
	"""Create this site's Studio website from a template package, as drafts (Studio Administrator)."""
	return packages.create_website(template, idempotency_key=idempotency_key)


@frappe.whitelist(methods=["GET"])
def get_template(template: str) -> dict:
	"""One template: compatibility report, where its pages will go on this site, and its installations."""
	require_capability("open_studio")
	if template not in packages.package_dirs():
		frappe.throw(frappe._("There is no template {0}.").format(template), frappe.DoesNotExistError)
	info = packages.summary(packages.load(template))
	info["installations"] = [
		dict(i, finished_at=str(i.finished_at) if i.finished_at else None)
		for i in frappe.get_all(
			"Studio Template Installation",
			filters={"template_id": template},
			fields=["name", "template_version", "status", "website", "error", "finished_at", "installed_by"],
			order_by="creation desc",
			limit=10,
		)
	]
	return info
