"""Media library API (architecture §16): upload, list, describe, replace, archive, restore, delete.

Uploads go through engine/media.py, so every image is type-checked by its content, decoded safely,
resized to private WebP sizes (an SVG is rebuilt instead) and never public until a publication uses it.
"""

import frappe
from frappe import _

from abenext_studio.api._util import get_website_name, parse
from abenext_studio.engine import media
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

META_FIELDS = (
	"title", "alt", "caption", "credit", "licence_ref", "is_illustrative", "redistributable", "focus_x", "focus_y",
)  # fmt: skip
MAX_FILES = 10


def _uploads():
	files = frappe.request.files.getlist("file") if getattr(frappe, "request", None) else []
	if not files:
		frappe.throw(_("Choose an image to upload."))
	if len(files) > MAX_FILES:
		frappe.throw(_("Upload at most {0} images at a time.").format(MAX_FILES))
	limit = media.max_upload_bytes()
	out = []
	for f in files:
		data = f.stream.read(limit + 1)
		out.append((f.filename or "image", data))
	return out


def _payload(asset, refs=False):
	data = media.asset_payload(asset, with_references=refs)
	data["can_organise"] = has_capability("organise_media")
	return data


@frappe.whitelist(methods=["GET"])
def list_assets(status: str = "active", search: str | None = None) -> dict:
	require_capability("open_studio")
	filters = {}
	if status == "archived":
		filters["status"] = "Archived"
	elif status != "all":
		filters["status"] = ["!=", "Archived"]
	or_filters = None
	if search:
		term = f"%{search.strip()[:80]}%"
		or_filters = [["title", "like", term], ["alt", "like", term], ["original_name", "like", term]]
	names = frappe.get_all(
		"Studio Asset",
		filters=filters,
		or_filters=or_filters,
		pluck="name",
		order_by="creation desc",
		limit=500,
	)
	assets = [_payload(frappe.get_doc("Studio Asset", n)) for n in names]
	return {
		"assets": assets,
		"used_bytes": media.used_bytes(),
		"quota_bytes": media.quota_bytes(),
		"max_upload_bytes": media.max_upload_bytes(),
		"can_upload": has_capability("manage_media"),
		"can_organise": has_capability("organise_media"),
		"archived_count": frappe.db.count("Studio Asset", {"status": "Archived"}),
	}


@frappe.whitelist(methods=["GET"])
def get_asset(name: str) -> dict:
	require_capability("open_studio")
	asset = frappe.get_doc("Studio Asset", name)
	asset.check_permission("read")
	return _payload(asset, refs=True)


@frappe.whitelist(methods=["POST"])
@licensed
def upload() -> dict:
	"""Upload one or more images (multipart field "file"). Each file succeeds or fails on its own."""
	require_capability("manage_media")
	website = get_website_name(required=False)
	created, failed = [], []
	for filename, data in _uploads():
		frappe.db.savepoint("studio_upload")
		try:
			asset = media.create_asset(data, filename, website=website)
			created.append(_payload(asset))
		except frappe.ValidationError as e:
			frappe.db.rollback(save_point="studio_upload")
			frappe.clear_last_message()
			failed.append({"file": filename[:120], "message": str(e)})
	frappe.message_log = []
	return {"created": created, "failed": failed}


@frappe.whitelist(methods=["POST"])
@licensed
def update_asset(name: str, changes) -> dict:
	require_capability("manage_media")
	changes = parse(changes, {})
	unknown = [k for k in changes if k not in META_FIELDS]
	if unknown:
		frappe.throw(_("These can't be changed here: {0}.").format(", ".join(unknown)))
	asset = frappe.get_doc("Studio Asset", name)
	asset.check_permission("write")
	for key, value in changes.items():
		asset.set(key, value)
	asset.save()
	return _payload(asset, refs=True)


@frappe.whitelist(methods=["POST"])
@licensed
def replace_asset(name: str) -> dict:
	require_capability("organise_media")
	asset = frappe.get_doc("Studio Asset", name)
	asset.check_permission("write")
	files = _uploads()
	if len(files) != 1:
		frappe.throw(_("Choose one image to replace this one with."))
	note = media.replace_asset(asset, files[0][1], files[0][0]).flags.studio_note
	return {**_payload(frappe.get_doc("Studio Asset", name), refs=True), "note": note}


def _set_status(name: str, status: str) -> dict:
	require_capability("organise_media")
	asset = frappe.get_doc("Studio Asset", name)
	asset.check_permission("write")
	asset.status = status
	asset.flags.studio_status_change = True
	asset.save()
	return _payload(asset, refs=True)


@frappe.whitelist(methods=["POST"])
@licensed
def archive_asset(name: str) -> dict:
	"""Hide an image from pickers. Pages that still use it can't be published until it is replaced."""
	return _set_status(name, "Archived")


@frappe.whitelist(methods=["POST"])
@licensed
def restore_asset(name: str) -> dict:
	return _set_status(name, "Ready")


@frappe.whitelist(methods=["POST"])
@licensed
def delete_asset(name: str) -> dict:
	require_capability("organise_media")
	asset = frappe.get_doc("Studio Asset", name)
	asset.check_permission("delete")
	frappe.delete_doc("Studio Asset", name)
	return {"deleted": name}


@frappe.whitelist(methods=["GET"])
def asset_references(name: str) -> dict:
	require_capability("open_studio")
	frappe.get_doc("Studio Asset", name).check_permission("read")
	return media.references(name)
