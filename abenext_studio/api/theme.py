"""Theme API: read tokens and contrast report, save with compare-and-swap."""

import json

import frappe

from abenext_studio.api._util import get_readable, get_website_name, parse
from abenext_studio.engine.revisions import cas_save
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import require_capability


def theme_payload(doc) -> dict:
	return {
		"name": doc.name,
		"theme_name": doc.theme_name,
		"tokens": json.loads(doc.tokens),
		"contrast_ok": bool(doc.contrast_ok),
		"contrast_report": json.loads(doc.contrast_report or "{}"),
		"fonts": [
			{"role": f.role, "family": f.family, "weights": f.weights, "licence_ref": f.licence_ref}
			for f in doc.fonts
		],
		"draft_rev": doc.draft_rev,
	}


@frappe.whitelist(methods=["GET"])
def get_theme() -> dict:
	require_capability("open_studio")
	website = get_website_name()
	theme = frappe.db.get_value("Studio Website", website, "theme")
	return theme_payload(get_readable("Studio Theme", theme))


@frappe.whitelist(methods=["POST"])
@licensed
def save_theme(base_rev: int | None, tokens=None, theme_name: str | None = None) -> dict:
	require_capability("design")
	website = get_website_name()
	theme = frappe.db.get_value("Studio Website", website, "theme")
	tokens = parse(tokens)

	def apply(doc):
		if tokens is not None:
			doc.tokens = json.dumps(tokens)
		if theme_name:
			doc.theme_name = theme_name

	return theme_payload(cas_save("Studio Theme", theme, base_rev, apply))
