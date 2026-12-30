"""Media library pipeline (architecture §16, correction C9).

Upload
    size limit → magic-byte type check (the file name and the browser's claimed type are ignored) → decode
    with Pillow under a decompression-bomb guard → reject animations → apply the EXIF orientation →
    WebP sizes at 480 / 960 / 1600 / 2400 px, never larger than the original. Re-encoding drops EXIF,
    GPS and every other piece of embedded metadata from the sizes.

Storage (nothing here is public)
    original   a private Frappe File attached to the Studio Asset (/private/files/…)
    sizes      sites/<site>/private/files/studio/media/<sha256>.webp, named by their content, written once

Drafts and previews show sizes through /studio-preview/media/<asset>, which needs a Studio login. A
publication copies only the sizes it uses to /files/studio/a/<sha256>.webp (engine/assets.py), so a draft
image is never reachable by visitors, and replacing or deleting an image never changes what an existing
publication shows.

An SVG has no sizes: the drawing is rebuilt from allowed parts (engine/svg.py) and that one file is kept, also as the
original. A business's own fonts are stored next to the pictures (engine/own_fonts.py). Video and documents are not
accepted yet (known issue K23).
"""

import hashlib
import io
import os
import secrets
import warnings

import frappe
from frappe import _
from frappe.utils import cint

from abenext_studio.engine import storage
from abenext_studio.licensing.licence import licensed

WIDTHS = (480, 960, 1600, 2400)
MAX_PIXELS = 40_000_000  # about 7700 x 5200
MAX_SIDE = 12_000
MIN_SIDE = 16
WEBP_QUALITY = 82
DEFAULT_MAX_UPLOAD_MB = 15
HARD_MAX_UPLOAD_MB = 50
DEFAULT_QUOTA_MB = 2048
PREVIEW_PREFIX = "/studio-preview/media/"

TYPES = {
	"image/jpeg": ("JPEG", ".jpg"),
	"image/png": ("PNG", ".png"),
	"image/webp": ("WEBP", ".webp"),
	"image/gif": ("GIF", ".gif"),
	"image/svg+xml": ("SVG", ".svg"),
}
PRIVATE_TYPES = {".webp": "image/webp", ".svg": "image/svg+xml", ".woff2": "font/woff2"}


class MediaError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- limits


def _setting(field, default):
	try:
		value = frappe.db.get_single_value("Studio Settings", field)
	except Exception:
		value = None
	return default if value in (None, "") else int(value)


def max_upload_bytes() -> int:
	mb = _setting("media_max_upload_mb", DEFAULT_MAX_UPLOAD_MB) or DEFAULT_MAX_UPLOAD_MB
	return min(max(mb, 1), HARD_MAX_UPLOAD_MB) * 1024 * 1024


def quota_bytes() -> int:
	"""Studio Settings' storage, never more than the host's limit for this site (`studio_storage_mb` in its
	site_config.json, which an account's plan sets; R104). A website can't raise that one itself."""
	mine = _setting("media_quota_mb", DEFAULT_QUOTA_MB)
	host = cint(frappe.conf.get("studio_storage_mb"))
	if host:
		mine = min(mine, host) if mine else host
	return mine * 1024 * 1024


def used_bytes(exclude: str | None = None) -> int:
	params = {"exclude": exclude or ""}
	originals = frappe.db.sql(
		"select coalesce(sum(bytes), 0) from `tabStudio Asset` where name != %(exclude)s", params
	)[0][0]
	sizes = frappe.db.sql(
		"""select coalesce(sum(bytes), 0) from `tabStudio Asset Derivative`
		where parenttype = 'Studio Asset' and parent != %(exclude)s""",
		params,
	)[0][0]
	return int(originals or 0) + int(sizes or 0)


# ---------------------------------------------------------------- type check and processing


def sniff(data: bytes) -> str:
	"""The real image type from the first bytes, or MediaError. Names and claimed types are never trusted."""
	if data[:3] == b"\xff\xd8\xff":
		return "image/jpeg"
	if data[:8] == b"\x89PNG\r\n\x1a\n":
		return "image/png"
	if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
		return "image/webp"
	if data[:6] in (b"GIF87a", b"GIF89a"):
		return "image/gif"
	if data[:2] == b"\x1f\x8b":
		raise MediaError(_("This file is compressed. Save the drawing as SVG instead of SVGZ."))
	raise MediaError(_("This file isn't a JPEG, PNG, WebP, GIF or SVG image."))


def _process_svg(data: bytes) -> dict:
	from abenext_studio.engine import svg

	try:
		drawing = svg.clean(data)
	except svg.SvgError as e:
		raise MediaError(str(e)) from e
	clean = drawing["data"]
	size = {
		"width": drawing["width"], "height": drawing["height"], "format": "svg", "bytes": len(clean),
		"sha256": hashlib.sha256(clean).hexdigest(), "data": clean,
	}  # fmt: skip
	note = _("It contains text that isn't turned into shapes, so its letters can look different on other devices. In your drawing program, convert the text to outlines and upload it again.")
	return {
		"mime": "image/svg+xml", "width": size["width"], "height": size["height"], "sizes": [size],
		"original": clean, "note": note if drawing["has_text"] else None,
	}  # fmt: skip


def process(data: bytes) -> dict:
	"""Check and decode an image and make its WebP sizes. Returns dimensions, type and sizes (with bytes)."""
	from abenext_studio.engine import svg
	from PIL import Image, ImageOps

	if not data:
		raise MediaError(_("The file is empty."))
	if len(data) > max_upload_bytes():
		raise MediaError(_("The file is larger than {0} MB.").format(max_upload_bytes() // (1024 * 1024)))
	if svg.looks_like(data):
		return _process_svg(data)
	mime = sniff(data)
	expected = TYPES[mime][0]
	old_limit = Image.MAX_IMAGE_PIXELS
	Image.MAX_IMAGE_PIXELS = MAX_PIXELS
	try:
		with warnings.catch_warnings():
			warnings.simplefilter("error", Image.DecompressionBombWarning)
			try:
				with Image.open(io.BytesIO(data)) as probe:
					if probe.format != expected:
						raise MediaError(_("The file's contents don't match an image of its type."))
					probe.verify()
				image = Image.open(io.BytesIO(data))
				image.load()
			except MediaError:
				raise
			except (Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
				raise MediaError(
					_("The image has too many pixels (at most {0} million).").format(MAX_PIXELS // 1_000_000)
				) from e
			except Exception as e:
				raise MediaError(_("The image is damaged or can't be read.")) from e
		if getattr(image, "n_frames", 1) > 1:
			raise MediaError(_("Animated images aren't supported yet. Upload a still image."))
		image = ImageOps.exif_transpose(image)
		width, height = image.size
		if max(width, height) > MAX_SIDE:
			raise MediaError(_("The image is larger than {0} pixels on one side.").format(MAX_SIDE))
		if min(width, height) < MIN_SIDE:
			raise MediaError(_("The image is too small (at least {0} pixels on each side).").format(MIN_SIDE))
		has_alpha = image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info)
		image = image.convert("RGBA" if has_alpha else "RGB")
		targets = sorted({w for w in WIDTHS if w < width} | {min(width, WIDTHS[-1])})
		sizes = []
		for target in targets:
			out = image
			if target != width:
				out = image.resize((target, max(1, round(height * target / width))), Image.LANCZOS)
			buf = io.BytesIO()
			out.save(buf, "WEBP", quality=WEBP_QUALITY, method=4)
			encoded = buf.getvalue()
			sizes.append(
				{
					"width": out.size[0],
					"height": out.size[1],
					"format": "webp",
					"bytes": len(encoded),
					"sha256": hashlib.sha256(encoded).hexdigest(),
					"data": encoded,
				}
			)
		return {"mime": mime, "width": width, "height": height, "sizes": sizes}
	finally:
		Image.MAX_IMAGE_PIXELS = old_limit


# ---------------------------------------------------------------- private storage


def private_dir() -> str:
	return os.path.join(storage.private_root(), "media")


def private_path(sha: str, ext: str | None = None) -> str | None:
	"""Where a private file is, or with `ext` where it goes."""
	if not (isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)):
		return None
	if ext:
		return os.path.join(private_dir(), f"{sha}{ext}")
	paths = [os.path.join(private_dir(), f"{sha}{e}") for e in PRIVATE_TYPES]
	return next((p for p in paths if os.path.isfile(p)), paths[0])


def private_ext(sha: str) -> str:
	return os.path.splitext(private_path(sha) or ".webp")[1]


def remove_file(sha: str) -> bool:
	path = private_path(sha)
	if path and os.path.isfile(path):
		os.remove(path)
		return True
	return False


def store_private(data: bytes, sha: str, ext: str = ".webp") -> str:
	path = private_path(sha, ext)
	os.makedirs(private_dir(), exist_ok=True)
	if not os.path.exists(path):
		tmp = os.path.join(private_dir(), f".tmp-{secrets.token_hex(6)}")
		with open(tmp, "wb") as f:
			f.write(data)
		os.chmod(tmp, 0o600)
		os.replace(tmp, path)
	return path


def read_private(sha: str) -> bytes:
	path = private_path(sha)
	if not path or not os.path.isfile(path):
		raise MediaError(_("An image size is missing from the media store."))
	with open(path, "rb") as f:
		data = f.read()
	if hashlib.sha256(data).hexdigest() != sha:
		raise MediaError(_("An image size in the media store doesn't match its checksum."))
	return data


def remove_unused_sizes(shas) -> int:
	"""Delete private sizes no Studio Asset uses any more (identical images share one file)."""
	removed = 0
	for sha in set(shas):
		if frappe.db.exists("Studio Asset Derivative", {"sha256": sha, "parenttype": "Studio Asset"}):
			continue
		removed += remove_file(sha)
	return removed


# ---------------------------------------------------------------- assets


def _clean_name(filename: str) -> str:
	base = os.path.basename(filename or "image").strip() or "image"
	return "".join(c for c in base if c.isalnum() or c in " ._-()")[:120] or "image"


def _title_from(filename: str) -> str:
	stem = os.path.splitext(_clean_name(filename))[0]
	return (stem.replace("_", " ").replace("-", " ").strip() or "Image")[:140]


def _check_quota(new_bytes: int, exclude: str | None = None):
	quota = quota_bytes()
	if quota and used_bytes(exclude) + new_bytes > quota:
		raise MediaError(
			_(
				"The media library is full ({0} MB limit). Archive and delete unused images, or ask a Studio Administrator to raise the limit."
			).format(quota // (1024 * 1024))
		)


def _attach_original(asset, data: bytes, filename: str, mime: str):
	ext = TYPES[mime][1]
	stem = os.path.splitext(_clean_name(filename))[0] or "image"
	f = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"{stem}{ext}",
			"is_private": 1,
			"content": data,
			"attached_to_doctype": "Studio Asset",
			"attached_to_name": asset.name,
		}
	)
	f.flags.ignore_permissions = True
	f.save()
	return f


def _apply(asset, data: bytes, filename: str, info: dict):
	asset.original_name = _clean_name(filename)
	asset.mime = info["mime"]
	asset.width, asset.height = info["width"], info["height"]
	asset.bytes = len(data)
	asset.sha256 = hashlib.sha256(data).hexdigest()
	asset.set("derivatives", [])
	for size in info["sizes"]:
		store_private(size["data"], size["sha256"], f".{size['format']}")
		asset.append("derivatives", {k: size[k] for k in ("width", "height", "format", "bytes", "sha256")})
	asset.status = "Ready"


@licensed
def create_asset(data: bytes, filename: str, title: str | None = None, alt: str | None = None, website=None):
	info = process(data)
	data = info.get("original") or data
	_check_quota(len(data) + sum(s["bytes"] for s in info["sizes"]))
	asset = frappe.new_doc("Studio Asset")
	asset.title = (title or "").strip()[:140] or _title_from(filename)
	asset.alt = (alt or "").strip()[:250] or None
	asset.website = website
	asset.flags.studio_pipeline = True
	_apply(asset, data, filename, info)
	asset.insert(ignore_permissions=True)
	original = _attach_original(asset, data, filename, info["mime"])
	asset.db_set("file", original.name, update_modified=False)
	asset.flags.studio_note = info.get("note")
	return asset


@licensed
def replace_asset(asset, data: bytes, filename: str):
	"""New image for the same asset: drafts show it at once, publications keep their own copies."""
	info = process(data)
	data = info.get("original") or data
	_check_quota(len(data) + sum(s["bytes"] for s in info["sizes"]), exclude=asset.name)
	old_shas = [d.sha256 for d in asset.derivatives]
	old_file = asset.file
	asset.flags.studio_pipeline = True
	_apply(asset, data, filename, info)
	asset.save(ignore_permissions=True)
	original = _attach_original(asset, data, filename, info["mime"])
	asset.db_set("file", original.name, update_modified=False)
	asset.flags.studio_note = info.get("note")
	if old_file and old_file != original.name and frappe.db.exists("File", old_file):
		frappe.delete_doc("File", old_file, ignore_permissions=True, force=True)
	remove_unused_sizes(old_shas)
	return asset


def preview_url(asset: str, width: int) -> str:
	return f"{PREVIEW_PREFIX}{asset}?w={int(width)}"


def pick(derivatives, width: int | None):
	"""The stored size that best serves `width`: the smallest at least that wide, otherwise the largest."""
	rows = sorted(derivatives, key=lambda d: d["width"] if isinstance(d, dict) else d.width)
	if not rows:
		return None
	if width:
		for d in rows:
			if (d["width"] if isinstance(d, dict) else d.width) >= width:
				return d
	return rows[-1]


# ---------------------------------------------------------------- references


def references(asset: str) -> dict:
	"""Where an asset is used: draft pages, collection records and retained publications."""
	pages = []
	like = f'%"{asset}"%'
	for row in frappe.db.sql(
		"""select distinct s.parent from `tabStudio Page Section` s
		where s.parenttype = 'Studio Page' and s.props like %s""",
		like,
	):
		page = frappe.db.get_value("Studio Page", row[0], ["name", "title", "route"], as_dict=True)
		if page and _page_uses(page.name, asset):
			pages.append(page)
	for b in frappe.get_all("Studio Block", filters={"props": ["like", like]}, fields=["name", "title", "component", "component_version", "props"]):
		if _uses(b, asset):
			pages.append(frappe._dict(name=b.name, title=b.title, route=""))
	for w in frappe.get_all(
		"Studio Website",
		or_filters={"organization_logo": asset, "logo_on_dark": asset, "favicon": asset},
		fields=["name", "website_name"],
	):
		pages.append(frappe._dict(name=w.name, title=f"Branding of {w.website_name}", route=""))
	records = []
	from abenext_studio.engine import content as collections

	for ct in collections.installed():
		seen = set()
		for field in ct["image_fields"]:
			for r in frappe.get_all(ct["doctype"], filters={field: asset}, fields=["name", "title"]):
				seen.add(r.name)
				records.append({"collection": ct["label"], "key": ct["key"], "doctype": ct["doctype"], **r})
		for field in ct.get("list_fields") or []:
			# pictures inside list items (stored as JSON): asset names are random hashes, so a quoted match is exact
			for r in frappe.get_all(ct["doctype"], filters={field: ["like", f'%"{asset}"%']}, fields=["name", "title"]):
				if r.name not in seen:
					seen.add(r.name)
					records.append({"collection": ct["label"], "key": ct["key"], "doctype": ct["doctype"], **r})
	publications = []
	for row in frappe.db.sql(
		"""select distinct p.name, p.seq, p.status from `tabStudio Publication Asset` a
		join `tabStudio Publication` p on p.name = a.publication
		where a.source like %s and p.status != 'Purged' order by p.seq desc""",
		f"asset:{asset}@%",
		as_dict=True,
	):
		publications.append(row)
	return {"pages": pages, "records": records, "publications": publications}


def _page_uses(page: str, asset: str) -> bool:
	return any(
		_uses(s, asset)
		for s in frappe.get_all(
			"Studio Page Section",
			filters={"parent": page, "parenttype": "Studio Page"},
			fields=["component", "component_version", "props"],
		)
	)


def _uses(row, asset: str) -> bool:
	"""Does this section's (or shared block's) settings show the image?"""
	import json

	from abenext_studio.engine import schema as S
	from abenext_studio.engine.registry import get_registry

	comp = get_registry().resolve(row.component, row.component_version)
	if not comp or not row.props:
		return False
	try:
		props = json.loads(row.props)
	except ValueError:
		return False
	return any(
		isinstance(image, dict) and image.get("asset") == asset
		for image in S.collect(props, comp.props_schema, "studio://image")
	)


def asset_payload(asset, with_references: bool = False) -> dict:
	sizes = sorted(asset.derivatives, key=lambda d: d.width)
	thumb = pick(sizes, 480)
	data = {
		"name": asset.name,
		"title": asset.title,
		"status": asset.status,
		"alt": asset.alt or "",
		"caption": asset.caption or "",
		"credit": asset.credit or "",
		"licence_ref": asset.licence_ref or "",
		"is_illustrative": bool(asset.is_illustrative),
		"redistributable": bool(asset.redistributable),
		"focus_x": asset.focus_x if asset.focus_x is not None else 50,
		"focus_y": asset.focus_y if asset.focus_y is not None else 50,
		"width": asset.width,
		"height": asset.height,
		"bytes": asset.bytes,
		"mime": asset.mime,
		"vector": asset.mime == "image/svg+xml",
		"note": asset.flags.studio_note,
		"original_name": asset.original_name,
		"modified": str(asset.modified),
		"thumb": preview_url(asset.name, thumb.width) if thumb else None,
		"sizes": [
			{"width": d.width, "height": d.height, "bytes": d.bytes, "url": preview_url(asset.name, d.width)}
			for d in sizes
		],
		"original": frappe.db.get_value("File", asset.file, "file_url") if asset.file else None,
	}
	if with_references:
		data["references"] = references(asset.name)
	return data
