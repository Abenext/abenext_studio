"""The Branding screen: logo, icon, colours, fonts and shape. Drafts, like everything else, until published."""

import json

import frappe
from frappe import _

from abenext_studio.api._util import get_website_name, only_keys, parse
from abenext_studio.api.theme import theme_payload
from abenext_studio.engine import brand, fonts, language, media, palette
from abenext_studio.engine.revisions import cas_save
from abenext_studio.engine.theme import _HEX
from abenext_studio.licensing import licence
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

IDENTITY_FIELDS = ("website_name", "company_name", "tagline", "organization_logo", "logo_on_dark", "favicon")
IMAGE_FIELDS = ("organization_logo", "logo_on_dark", "favicon")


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
		"website_rev": website.draft_rev,
		"home_page": website.home_page,
		"images": images,
		"theme": {k: theme[k] for k in ("theme_name", "tokens", "draft_rev")},
		"check": brand.check(theme["tokens"]),
		"fonts": fonts.library(),
		"font_faces": fonts.all_faces(),
		"language": {"name": lang.name, "script": lang.script, "font": lang.font},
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
