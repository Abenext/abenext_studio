"""Entry page for the authenticated Studio app at /studio and every /studio/* route."""

import json
import os
from urllib.parse import quote

import frappe

from abenext_studio.api.shell import build_boot
from abenext_studio.permissions import has_capability

no_cache = 1

_MANIFEST = os.path.join(
	os.path.dirname(os.path.dirname(__file__)), "public", "studio", ".vite", "manifest.json"
)
_ENTRY = "src/main.js"


def get_shell_assets() -> dict:
	"""Hashed JS and CSS file names written by the Vite build (frontend/)."""
	try:
		with open(_MANIFEST) as f:
			manifest = json.load(f)
	except (OSError, ValueError):
		return {"js": None, "css": []}
	entry = manifest.get(_ENTRY) or {}
	base = "/assets/abenext_studio/studio/"
	return {
		"js": base + entry["file"] if entry.get("file") else None,
		"css": [base + c for c in entry.get("css", [])],
	}


def get_context(context):
	try:
		path = frappe.request.path or "/studio"
	except (RuntimeError, AttributeError):
		path = "/studio"
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=" + quote(path)
		raise frappe.Redirect
	if not has_capability("open_studio"):
		raise frappe.PermissionError(
			frappe._(
				"Abenext Studio is only available to users with a Studio role. Ask your Studio Administrator for access."
			)
		)

	context.no_cache = 1
	context.boot = build_boot()
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.assets = get_shell_assets()
	return context
