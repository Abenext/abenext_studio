"""Signed, expiring preview links (architecture §15.5).

A token is HMAC-SHA256 over {site, website, user, scope, page, exp} with a key derived from the site's
encryption key. It is valid only for the user it was issued to (the request must carry that user's
session too), only for its scope ("draft" or "publication:<seq>") and page, and only until it expires
(Studio Settings → preview link lifetime, 15 minutes by default). Permission is re-checked on every request.
"""

import base64
import hashlib
import hmac
import json
import time

import frappe
from frappe.utils.password import get_encryption_key

DEFAULT_TTL_MINUTES = 15


class PreviewTokenInvalid(Exception):
	pass


class PreviewTokenExpired(Exception):
	pass


def _key() -> bytes:
	return hashlib.sha256(("abenext-studio-preview|" + get_encryption_key()).encode()).digest()


def _b64(data: bytes) -> str:
	return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
	return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def ttl_seconds() -> int:
	minutes = (
		frappe.db.get_single_value("Studio Settings", "preview_token_ttl_minutes") or DEFAULT_TTL_MINUTES
	)
	return max(1, min(int(minutes), 24 * 60)) * 60


def make(
	scope: str,
	page: str | None = None,
	*,
	user: str | None = None,
	ttl: int | None = None,
	website: str | None = None,
) -> str:
	payload = {
		"s": frappe.local.site,
		"w": website or frappe.db.get_value("Studio Website", {}, "name"),
		"u": user or frappe.session.user,
		"sc": scope,
		"p": page,
		"e": int(time.time()) + (ttl if ttl is not None else ttl_seconds()),
	}
	body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
	sig = _b64(hmac.new(_key(), body.encode(), hashlib.sha256).digest())
	return f"{body}.{sig}"


def verify(token: str | None, scope: str, page: str | None = None) -> dict:
	"""Return the payload, or raise PreviewTokenInvalid / PreviewTokenExpired."""
	if not token or token.count(".") != 1 or len(token) > 1024:
		raise PreviewTokenInvalid
	body, sig = token.split(".")
	expected = _b64(hmac.new(_key(), body.encode(), hashlib.sha256).digest())
	if not hmac.compare_digest(sig, expected):
		raise PreviewTokenInvalid
	try:
		payload = json.loads(_unb64(body))
	except ValueError:
		raise PreviewTokenInvalid from None
	if (
		payload.get("s") != frappe.local.site
		or payload.get("u") != frappe.session.user
		or payload.get("sc") != scope
		or payload.get("p") != page
	):
		raise PreviewTokenInvalid
	if int(payload.get("e", 0)) < time.time():
		raise PreviewTokenExpired
	return payload
