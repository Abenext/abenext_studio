"""The site's Studio licence: activation, refresh and the one guard every change goes through (R44, R66).

* What Studio may do is decided offline from the last signed entitlement (Ed25519), by the contract's own checks.
  abenext.com is asked every six hours; when it can't be reached, the stored entitlement keeps working for the
  seven days it's signed for.
* Read-only stops the work of building a website: editing, publishing, rolling back, templates and uploads.
  Published pages, redirects, the sitemap and enquiry forms never look at the licence, so an expired licence can't
  take a customer's website down. Viewing, previews and the licence page keep working.
* Nothing outside Studio's own records is ever checked or blocked.
"""

import functools
import json
import re
import uuid
from urllib.parse import urlsplit

import frappe
import requests
from frappe import _
from frappe.model.document import Document
from frappe.utils.password import get_decrypted_password, set_encrypted_password

from abenext_studio.licensing.abenext_licence_check import (
	Installation,
	canonical,
	evaluate_entitlement,
	signed_request,
	verify_envelope,
	LicenceCheckError,
	LicenceState,
)

PRODUCT = "abenext_studio"
DOCTYPE = "Studio Licence"
SERVER = "https://abenext.com/api/method/abenext_server.api_v2."
PORTAL = "https://abenext.com/portal"
TIMEOUT = 12
RETRY_AFTER = 15 * 60  # seconds between automatic attempts
CODE = re.compile(r"^ABX-STUD-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$")
DOMAIN = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$")

# Public keys of abenext.com shipped with this release (key id -> base64). Keys published later are fetched from
# abenext.com over HTTPS when an entitlement names one that isn't known here.
SHIPPED_KEYS: dict[str, str] = {
	"prod-20261212-190608": "37+gkoxKJgH6XUE7Qe5Zidbm+kfUG8GRvGbNhzn26b0=",
}


class LicenceReadOnly(frappe.ValidationError):
	"""Studio is view-only until the licence is active again."""

	http_status_code = 402


class LicenceError(frappe.ValidationError):
	"""Activation or a refresh didn't succeed. The message says what to do."""


# ---------------------------------------------------------------- stored values


def _stored() -> frappe._dict:
	return frappe._dict(frappe.db.get_singles_dict(DOCTYPE) or {})


def _store(values: dict):
	for field, value in values.items():
		frappe.db.set_single_value(DOCTYPE, field, value, update_modified=False)
	forget()


def forget():
	"""Drop the state remembered for this request."""
	frappe.local.studio_licence_state = None


def installation_id() -> str:
	"""This installation's own id, created once."""
	current = _stored().installation_id
	if not current:
		current = str(uuid.uuid4())
		_store({"installation_id": current})
	return current


def _host(value: str | None) -> str:
	value = (value or "").strip().lower().rstrip(".")
	if "://" in value:
		value = urlsplit(value).hostname or ""
	value = value.split("/")[0].split(":")[0]
	try:
		return value.encode("idna").decode() if value else ""
	except UnicodeError:
		return value


def site_domains() -> list[str]:
	"""Every name this Frappe site answers to; its public address first."""
	conf = frappe.local.conf
	names = [conf.get("host_name"), frappe.local.site]
	for d in conf.get("domains") or []:
		names.append(d.get("domain") if isinstance(d, dict) else d)
	return list(dict.fromkeys(h for h in map(_host, names) if h))


def _trusted_keys(stored=None) -> dict[str, str]:
	stored = stored or _stored()
	try:
		fetched = json.loads(stored.trusted_keys or "{}")
	except ValueError:
		fetched = {}
	keys = {**fetched, **SHIPPED_KEYS}
	return {kid: key for kid, key in keys.items() if not kid.startswith("test-")}


def _published_keys(rows) -> dict[str, str]:
	return {
		k["kid"]: k["public_key"]
		for k in rows or []
		if isinstance(k, dict) and k.get("kid") and k.get("public_key") and k.get("alg") == "Ed25519"
	}


# ---------------------------------------------------------------- state and guard


def state() -> LicenceState:
	"""What Studio may do now. Works offline and never raises."""
	known = getattr(frappe.local, "studio_licence_state", None)
	if known is None:
		known = frappe.local.studio_licence_state = _evaluate(_stored())
	return known


def _evaluate(stored) -> LicenceState:
	envelope = _load(stored.entitlement)
	if envelope and stored.site_domain not in site_domains():
		return LicenceState("read_only", "site_changed", False, False, 0)
	me = Installation(PRODUCT, stored.site_domain or "", stored.installation_id or "")
	try:
		return evaluate_entitlement(
			envelope, _trusted_keys(stored), me, last_seen_issued_at=int(stored.last_issued_at or 0)
		)
	except Exception:  # a stored value that isn't an entitlement at all
		return LicenceState("read_only", "invalid_entitlement", True, False, 0)


def _load(text) -> dict | None:
	try:
		value = json.loads(text or "null")
	except ValueError:
		return None
	return value if isinstance(value, dict) else None


def is_read_only() -> bool:
	return state().state == "read_only"


def reason_text(reason: str | None) -> str:
	return {
		"no_entitlement": _("Studio isn't activated on this site yet."),
		"expired": _("The Abenext Studio licence has expired."),
		"paused": _("The Abenext Studio licence is paused."),
		"suspended": _("The Abenext Studio licence is suspended."),
		"revoked": _("The Abenext Studio licence has been withdrawn."),
		"entitlement_stale": _("Studio hasn't been able to check its licence with abenext.com for 7 days."),
		"clock_invalid": _("This server's clock is wrong, so the licence can't be checked."),
		"site_changed": _("This licence belongs to another site address."),
	}.get(reason or "", _("The Abenext Studio licence on this site isn't valid."))


def require_active():
	"""Refuse a change while Studio is read-only."""
	s = state()
	if s.state != "read_only":
		return
	frappe.throw(
		reason_text(s.reason)
		+ " "
		+ _("You can still view everything, and your published website stays online. Editing and publishing need an active licence."),
		LicenceReadOnly,
		title=_("Studio is view-only"),
	)


def licensed(fn):
	"""For functions that change something: checks the licence before anything else happens."""

	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		require_active()
		return fn(*args, **kwargs)

	return wrapper


def _guard_applies() -> bool:
	flags = frappe.flags
	return not (flags.in_install or flags.in_uninstall or flags.in_migrate or flags.in_patch)


GUARDED_EVENTS = ("before_insert", "before_validate", "on_trash")


class LicensedDocument(Document):
	"""Base of Studio's editable records. The check runs before the record's own code: deleting a website, for
	example, removes published files from disk, which a later refusal couldn't bring back."""

	def run_method(self, method, *args, **kwargs):
		if method in GUARDED_EVENTS and _guard_applies():
			require_active()
		return super().run_method(method, *args, **kwargs)


def guard_record(doc):
	"""The same check for generated collection records, which have no code of their own."""
	if _guard_applies():
		require_active()


# ---------------------------------------------------------------- talking to abenext.com


def _request(endpoint: str, raw: bytes | None = None, headers: dict | None = None) -> tuple[int, dict]:
	"""One call to the licensing server. Raises LicenceError when it can't be reached or doesn't make sense."""
	try:
		response = requests.request(
			"GET" if raw is None else "POST",
			_server() + endpoint,
			data=raw,
			headers=headers,
			timeout=TIMEOUT,
			allow_redirects=False,
		)
		body = response.json()
	except (requests.RequestException, ValueError) as e:
		raise LicenceError(_("abenext.com couldn't be reached. Check the internet connection of this server and try again.")) from e
	message = body.get("message") if isinstance(body, dict) else None
	if not isinstance(message, dict):
		raise LicenceError(_("abenext.com gave an unexpected answer. Try again later."))
	return response.status_code, message


def _server() -> str:
	"""abenext.com. A development site may name a local licensing server instead, for end-to-end checks
	(`studio_licence_server` in its config); every other site ignores it."""
	local = frappe.conf.get("studio_licence_server")
	if local and frappe.conf.get("developer_mode") and frappe.conf.get("allow_tests"):
		return str(local).rstrip(".") + "."
	return SERVER


def _error_text(code: str | None) -> str:
	return {
		"ACTIVATION_CODE_INVALID": _("This activation code isn't valid. Codes work once, for 24 hours, and only for the site they were made for. Ask Abenext for a new one."),
		"SITE_MISMATCH": _("This site already has a Studio licence, or the licence belongs to another site. Contact Abenext."),
		"INSTALLATION_MISMATCH": _("This licence belongs to another installation. Ask Abenext for a new activation code."),
		"UNKNOWN_LICENCE": _("abenext.com doesn't know this licence. Ask Abenext for a new activation code."),
		"BAD_SIGNATURE": _("abenext.com couldn't confirm this site's identity. Ask Abenext for a new activation code."),
		"STALE_TIMESTAMP": _("This server's clock is wrong. Correct the time and try again."),
		"RATE_LIMITED": _("Too many attempts. Wait a minute and try again."),
	}.get(code or "", _("abenext.com couldn't process the request. Try again later."))


def _accept(envelope, stored, keys: dict[str, str]) -> dict:
	"""Check a received entitlement completely before anything stored is replaced. Returns its payload."""
	try:
		payload = verify_envelope(envelope if isinstance(envelope, dict) else {}, keys, "entitlement")
	except LicenceCheckError as e:
		raise LicenceError(_("The licence received from abenext.com couldn't be verified, so it wasn't used.")) from e
	mine = (PRODUCT, stored.site_domain, stored.installation_id, stored.installation_id)
	if (payload.get("product"), payload.get("site_domain"), payload.get("installation_id"), payload.get("aud")) != mine:
		raise LicenceError(_("The licence received from abenext.com is for another site, so it wasn't used."))
	return payload


def _save_entitlement(envelope: dict, payload: dict, extra: dict | None = None):
	last = int(_stored().last_issued_at or 0)
	if int(payload["issued_at"]) < last and not (extra or {}).get("licence_id"):
		return  # an older answer that arrived late never replaces a newer one
	_store(
		{
			**(extra or {}),
			"entitlement": json.dumps(envelope),
			"last_issued_at": int(payload["issued_at"]),
			"last_checked": frappe.utils.now(),
			"last_error": None,
		}
	)


def activate(code: str) -> None:
	"""Connect this site with a single-use activation code."""
	code = (code or "").strip().upper()
	if not CODE.match(code):
		raise LicenceError(_("A Studio activation code looks like ABX-STUD-XXXX-XXXX-XXXX."))
	domain = next(iter(site_domains()), "")
	if not DOMAIN.match(domain):
		raise LicenceError(_("{0} isn't a full site address. Set the site's host_name first.").format(domain or "?"))
	import secrets
	import time

	import abenext_studio

	body = {
		"product": PRODUCT,
		"activation_code": code,
		"site_domain": domain,
		"installation_id": installation_id(),
		"app_version": abenext_studio.__version__,
		"frappe_version": frappe.__version__,
		"timestamp": int(time.time()),
		"nonce": secrets.token_urlsafe(18),
	}
	frappe.db.commit()  # the id must survive even if the answer is lost
	try:
		status, reply = _request("activate", canonical(body), {"Content-Type": "application/json"})
	except LicenceError as e:  # the code may have been used although the answer never arrived
		raise LicenceError(f"{e} " + _("If the code doesn't work the next time, ask Abenext for a new one.")) from e
	if status != 200 or reply.get("ok") is not True:
		raise LicenceError(_error_text((reply.get("error") or {}).get("code")))
	stored = frappe._dict(site_domain=domain, installation_id=body["installation_id"])
	fetched = _published_keys(reply.get("keys"))
	keys = _trusted_keys(frappe._dict(trusted_keys=json.dumps(fetched)))
	payload = _accept(reply.get("entitlement"), stored, keys)
	licence_id, secret = reply.get("licence_id"), reply.get("signing_secret")
	if not licence_id or not secret or payload.get("licence_id") != licence_id:
		raise LicenceError(_("abenext.com gave an unexpected answer. Ask Abenext for a new activation code."))
	set_encrypted_password(DOCTYPE, DOCTYPE, secret, "signing_secret")
	_save_entitlement(
		reply["entitlement"],
		payload,
		{"licence_id": licence_id, "site_domain": domain, "trusted_keys": json.dumps(fetched)},
	)
	frappe.db.commit()  # the code is spent: keep the credentials whatever happens next


def refresh() -> None:
	"""Fetch a new entitlement. A failure changes nothing about what Studio may do."""
	stored = _stored()
	secret = get_decrypted_password(DOCTYPE, DOCTYPE, "signing_secret", raise_exception=False)
	if not stored.licence_id or not secret:
		raise LicenceError(reason_text("no_entitlement"))
	import abenext_studio

	body = {
		"product": PRODUCT,
		"site_domain": stored.site_domain,
		"installation_id": stored.installation_id,
		"app_version": abenext_studio.__version__,
	}
	raw, headers = signed_request(body, stored.licence_id, secret)
	try:
		status, reply = _request("entitlement", raw, headers)
		envelope = reply.get("entitlement")
		if not isinstance(envelope, dict):
			raise LicenceError(_error_text((reply.get("error") or {}).get("code")))
		keys, extra = _trusted_keys(stored), {}
		if envelope.get("kid") not in keys:  # abenext.com signs with a new key
			fetched = _published_keys(_request("keys")[1].get("keys"))
			keys, extra = _trusted_keys(frappe._dict(trusted_keys=json.dumps(fetched))), {"trusted_keys": json.dumps(fetched)}
		_save_entitlement(envelope, _accept(envelope, stored, keys), extra)
	except LicenceError as e:
		_store({"last_error": str(e)[:500], "last_checked": frappe.utils.now()})
		raise


def refresh_if_due() -> bool:
	"""Refresh when six hours have passed, at most once per quarter of an hour. Never raises."""
	stored = _stored()
	if not stored.licence_id:
		return False
	if not state().needs_refresh:
		return False
	key = frappe.cache.make_key("studio:licence:attempt")
	if not frappe.cache.set(key, b"1", nx=True, ex=RETRY_AFTER):
		return False
	try:
		refresh()
		return True
	except LicenceError:
		return False
	except Exception:
		frappe.log_error(title="Studio: licence refresh failed")
		return False


def scheduled_refresh():
	"""Scheduler entry point (hourly)."""
	refresh_if_due()


# ---------------------------------------------------------------- for the screens


def describe(details: bool = False) -> dict:
	"""The licence in the form the shell shows. Never contains the secret or the signed entitlement."""
	s, stored = state(), _stored()
	payload = (_load(stored.entitlement) or {}).get("payload") or {}
	known = bool(payload) and s.reason not in ("no_entitlement", "invalid_entitlement")
	out = {
		"state": s.state,
		"reason": s.reason,
		"message": reason_text(s.reason) if s.state == "read_only" else None,
		"activated": bool(stored.licence_id),
		"needs_refresh": bool(stored.licence_id) and s.needs_refresh,
		"paid_through": payload.get("paid_through") if known else None,
		"grace_until": payload.get("grace_until") if known else None,
	}
	if details:
		out.update(
			{
				"licence_id": stored.licence_id or None,
				"plan": payload.get("plan") if known else None,
				"site_domain": stored.site_domain if stored.licence_id else next(iter(site_domains()), None),
				"last_checked": stored.last_checked or None,
				"last_error": stored.last_error or None,
				"portal": PORTAL,
			}
		)
	return out
