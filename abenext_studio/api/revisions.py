"""Revision history API: what has versions, how a version differs from the draft, and putting one back."""

import json

import frappe
from frappe import _

from abenext_studio.api._util import get_readable, get_website_name
from abenext_studio.engine import history, preview_tokens
from abenext_studio.engine.revisions import create_revision, snapshot
from abenext_studio.licensing.licence import is_read_only, licensed
from abenext_studio.permissions import has_capability, require_capability


def _document(doctype: str, name: str):
	"""A versioned draft of this website that the user may read."""
	if not history.is_versioned(doctype) or not frappe.db.exists(doctype, name):
		raise frappe.DoesNotExistError(_("That item no longer exists."))
	return get_readable(doctype, name)


def _revision(name: str):
	if not frappe.db.exists("Studio Revision", name):
		raise frappe.DoesNotExistError(_("That version no longer exists."))
	rev = frappe.get_doc("Studio Revision", name)
	return rev, _document(rev.ref_doctype, rev.ref_name)


def _can_restore(doc) -> bool:
	"""Designers restore anything; people who edit content restore content records, as they edit them."""
	needed = "design" if doc.doctype in history.TYPES else "edit_content"
	return not is_read_only() and has_capability(needed) and bool(doc.has_permission("write"))


@frappe.whitelist(methods=["GET"])
def list_documents() -> list[dict]:
	"""Pages, menus, design, business details and content records, with how many versions each has."""
	require_capability("edit_content")
	website = get_website_name(required=False)
	return history.documents(website) if website else []


@frappe.whitelist(methods=["GET"])
def list_versions(doctype: str, name: str) -> dict:
	require_capability("edit_content")
	doc = _document(doctype, name)
	return {
		"doctype": doctype,
		"name": name,
		"draft_rev": doc.draft_rev,
		"can_restore": _can_restore(doc),
		"can_preview": doctype == "Studio Page",
		"versions": history.versions(get_website_name(), doctype, name),
	}


@frappe.whitelist(methods=["GET"])
def compare(revision: str) -> dict:
	"""What putting this version back would change in the draft."""
	require_capability("edit_content")
	rev, doc = _revision(revision)
	return {**history.compare(doc.doctype, json.loads(rev.data or "{}"), snapshot(doc)), "draft_rev": doc.draft_rev}


@frappe.whitelist(methods=["GET"])
def preview_link(revision: str) -> dict:
	require_capability("edit_content")
	rev, doc = _revision(revision)
	if doc.doctype != "Studio Page":
		frappe.throw(_("Only versions of pages can be previewed."))
	token = preview_tokens.make("version", rev.name)
	return {"url": f"/studio-preview/version/{rev.name}?t={token}", "expires_in": preview_tokens.ttl_seconds()}


@frappe.whitelist(methods=["POST"])
@licensed
def save_version(doctype: str, name: str) -> dict:
	"""Keep the draft as it is now as a version."""
	require_capability("edit_content")
	doc = _document(doctype, name)
	doc.check_permission("write")
	return {"revision": create_revision(doc, "Manual")}


@frappe.whitelist(methods=["POST"])
@licensed
def restore(revision: str, base_rev: int | None) -> dict:
	"""Put a version back into the draft. The live website changes only with the next publication."""
	rev, doc = _revision(revision)
	require_capability("design" if doc.doctype in history.TYPES else "edit_content")
	doc, left_out = history.restore(rev, base_rev)
	return {"draft_rev": doc.draft_rev, "left_out": left_out}
