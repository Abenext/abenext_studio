"""The Branding screen: logo, icon, colours, fonts and shape. Drafts, like everything else, until published."""

import json

import frappe
from frappe import _

from abenext_studio.api._util import get_website_name, only_keys, parse
from abenext_studio.api.theme import theme_payload
from abenext_studio.engine import brand, fonts, language, media, own_fonts, palette
from abenext_studio.engine.revisions import cas_save
from abenext_studio.engine.theme import _HEX
from abenext_studio.licensing import licence
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

IDENTITY_FIELDS = ("website_name", "company_name", "tagline", "organization_logo", "logo_on_dark", "favicon")
IMAGE_FIELDS = ("organization_logo", "logo_on_dark", "favicon")
MAX_FONT_FILES = 10


def _fonts() -> dict:
	own = [
		{
			"id": f["id"], "name": f["name"], "arabic": bool(f["scripts"]), "in_use": own_fonts.in_use(f["name"]),
			"files": [{k: face[k] for k in ("weight", "style", "bytes", "original_name")} for face in f["faces"]],
		}
		for f in own_fonts.catalogue()
	]  # fmt: skip
	return {"fonts": fonts.library(), "font_faces": fonts.all_faces(), "own_fonts": own}


@frappe.whitelist(methods=["GET"])
def get_branding() -> dict:
	require_capability("open_studio")
	website = frappe.get_doc("Studio Website", get_website_name())
	website.check_permission("read")
	lang = language.of(website)
	theme = theme_payload(frappe.get_doc("Studio Theme", website.theme))
	images = {}
	for field in IMAGE_FIELDS:
		name = website.get(field)
		if name and frappe.db.exists("Studio Asset", name):
			images[name] = media.asset_payload(frappe.get_doc("Studio Asset", name))
	return {
		"identity": {f: website.get(f) or None for f in IDENTITY_FIELDS},
		"website": website.name,
		"website_rev": website.draft_rev,
		"home_page": website.home_page,
		"images": images,
		"theme": {k: theme[k] for k in ("theme_name", "tokens", "draft_rev")},
		"check": brand.check(theme["tokens"]),
		**_fonts(),
		"language": {"name": lang.name, "code": lang.code, "script": lang.script, "font": lang.font},
		"presets": brand.presets(),
		"can": {k: has_capability(k) and not licence.is_read_only() for k in ("edit_content", "design")},
	}


@frappe.whitelist(methods=["POST"])
def check_tokens(tokens) -> dict:
	"""Preview CSS, contrast report and suggestions for unsaved tokens. Saves nothing."""
	require_capability("open_studio")
	return brand.check(parse(tokens, {}))


@frappe.whitelist(methods=["GET"])
def make_palette(brand_color: str, ink: str | None = None) -> dict:
	"""A complete, readable set of colours from the main colour and, if given, the text colour."""
	require_capability("open_studio")
	for value in (brand_color, ink):
		if value and not _HEX.match(value):
			frappe.throw(_("Enter a colour like #1d4ed8."))
	colors = palette.derive(brand_color, ink or None)
	return {"colors": colors, "adjusted": colors["brand"] != palette._hex(palette._rgb(brand_color))}


@frappe.whitelist(methods=["POST"])
@licensed
def save_branding(website_rev: int | None = None, identity=None, theme_rev: int | None = None, tokens=None) -> dict:
	"""Save what changed. Both parts are saved, or neither: a conflict in one undoes the other."""
	require_capability("edit_content")
	name = get_website_name()
	identity, tokens = parse(identity), parse(tokens)
	if identity:
		only_keys(identity, IDENTITY_FIELDS, _("Branding"))
		cas_save("Studio Website", name, website_rev, lambda doc: doc.update(identity))
	if tokens:
		require_capability("design")
		theme = frappe.db.get_value("Studio Website", name, "theme")
		cas_save("Studio Theme", theme, theme_rev, lambda doc: doc.set("tokens", json.dumps(tokens)))
	return get_branding()


@frappe.whitelist(methods=["POST"])
@licensed
def upload_fonts(confirmed: int | str = 0) -> dict:
	"""Add font files (multipart field "file"). Each file succeeds or fails on its own."""
	require_capability("design")
	if not frappe.utils.cint(confirmed):
		frappe.throw(_("Confirm that your licence allows these fonts on this website."))
	files = frappe.request.files.getlist("file") if getattr(frappe, "request", None) else []
	if not files:
		frappe.throw(_("Choose a font file."))
	if len(files) > MAX_FONT_FILES:
		frappe.throw(_("Add at most {0} files at a time.").format(MAX_FONT_FILES))
	added, failed = [], []
	for f in files:
		frappe.db.savepoint("studio_font")
		try:
			name = own_fonts.add(f.stream.read(own_fonts.MAX_BYTES + 1), f.filename or "font")
			if name not in added:
				added.append(name)
		except frappe.ValidationError as e:
			frappe.db.rollback(save_point="studio_font")
			frappe.clear_last_message()
			failed.append({"file": (f.filename or "")[:120], "message": str(e)})
	frappe.message_log = []
	return {**_fonts(), "added": added, "failed": failed}


@frappe.whitelist(methods=["POST"])
@licensed
def delete_font(name: str) -> dict:
	require_capability("design")
	frappe.get_doc("Studio Font", name).check_permission("delete")
	frappe.delete_doc("Studio Font", name)
	return _fonts()
