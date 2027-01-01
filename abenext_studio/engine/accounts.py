"""Accounts for several websites: software houses and other customers whose plan covers more than one website (R104).

They work on the sign-up desk (engine/signup.py), in the Studio console at /studio-account, never in Desk:

* Signing up gives an account instead of one website, when the desk's settings say so. The account's login is a
  website user with the role "Studio Account Owner" on the desk only.
* The account's Studio licence is activated once, with the code from abenext.com. It is bound to
  `<account>.accounts.<base domain>`, a name that is never a website, so every account has a licence of its own.
* Each new website takes a place on that licence: abenext.com makes an activation code for exactly the website's
  address (api_v2.site_code), the desk gives a spare site that address and hands it over, and the website activates
  the code itself. The plan decides how many websites there may be, and how much storage each one gets.
* Removing a website frees its place: its licence is withdrawn, so Studio there becomes view-only. The site itself
  is never deleted by Studio; its published pages stay online until the server's owner removes it.
* The console never touches another site's database: a separate process does (abenext_studio/signup_site.py).
"""

import json
import secrets
import subprocess
import sys
import time
import uuid

import frappe
from frappe import _
from frappe.utils import cint, now_datetime
from frappe.utils.password import get_decrypted_password, set_encrypted_password
from frappe.utils.synchronization import filelock

from abenext_studio.engine import signup
from abenext_studio.licensing import licence
from abenext_studio.licensing.abenext_licence_check import (
	Installation,
	LicenceCheckError,
	canonical,
	evaluate_entitlement,
	signed_request,
	verify_envelope,
)

ACCOUNT = "Studio Account"
WEBSITE = "Studio Account Website"
ROLE = "Studio Account Owner"
ZONE = "accounts"  # <account>.accounts.<base domain>: the licence's address, never a website
TIMEOUT = 100
CLIENT = 60


class AccountError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- the desk


def enabled() -> bool:
	return signup.is_desk() and bool(cint(signup.settings().get("accounts")))


def licence_domain(slug: str) -> str:
	return f"{slug}.{ZONE}.{signup.settings().base_domain}"


def for_user(user: str | None = None):
	"""The account the signed-in person owns, or an error."""
	user = user or frappe.session.user
	if user in ("Guest", None) or not enabled():
		raise frappe.PermissionError(_("Sign in to open your account."))
	name = frappe.db.get_value(ACCOUNT, {"user": user}, "name")
	if not name:
		raise frappe.PermissionError(_("This login has no Studio account."))
	return frappe.get_doc(ACCOUNT, name)


def require_active(account):
	if account.status != "Active":
		raise AccountError(_("This account is suspended. Contact Abenext."))


def _role():
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 0}).insert(ignore_permissions=True)
	if frappe.db.get_value("Role", ROLE, "home_page") != "studio-account":
		frappe.db.set_value("Role", ROLE, "home_page", "studio-account")  # after setting a password, the console, not /me


# ---------------------------------------------------------------- opening an account (from the sign-up)


def open_from_signup(doc, code: str) -> dict:
	"""Turn a confirmed, approved sign-up into an account. Safe to repeat."""
	name = frappe.db.get_value(ACCOUNT, {"signup": doc.name}, "name")
	account = frappe.get_doc(ACCOUNT, name) if name else None
	if not account:
		_role()
		user = frappe.db.get_value("User", doc.email, ["name", "user_type"], as_dict=True)
		if user and (user.user_type != "Website User" or frappe.db.exists(ACCOUNT, {"user": user.name})):
			raise signup.SignupError(_("This email address already has a login here. Reply to our email and we'll sort it out."))
		if not user:
			u = frappe.get_doc({"doctype": "User", "email": doc.email, "first_name": doc.person, "user_type": "Website User", "send_welcome_email": 0, "time_zone": doc.time_zone})
			u.flags.no_welcome_mail = True
			u.append("roles", {"role": ROLE})
			u.insert(ignore_permissions=True)
		else:
			frappe.get_doc("User", user.name).add_roles(ROLE)
		account = frappe.get_doc(
			{"doctype": ACCOUNT, "account_name": doc.business, "slug": doc.address, "user": doc.email, "signup": doc.name, "status": "Active", "installation_id": str(uuid.uuid4()), "licence_domain": licence_domain(doc.address)}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep: the account must exist whatever the code does
	if code and not account.licence_id:
		try:
			activate(account, code)
		except AccountError as e:
			raise signup.SignupError(str(e)) from e
	if signup.settings().require_code and not account.licence_id:
		raise signup.SignupError(_("Enter your activation code."))
	user = frappe.get_doc("User", account.user)
	if user.last_password_reset_date or user.last_login:
		return {"link": frappe.utils.get_url("/login?redirect-to=/studio-account")}
	return {"link": user._reset_password(send_email=False)}


# ---------------------------------------------------------------- the account's licence


def _post(endpoint: str, raw: bytes, headers: dict) -> tuple[int, dict]:
	"""One call to abenext.com (licensing API v2). Patched in tests."""
	try:
		return licence._request(endpoint, raw, headers)
	except licence.LicenceError as e:
		raise AccountError(str(e)) from e


def _keys(account) -> dict:
	"""abenext.com's public keys: shipped with Studio, plus those it published to this account."""
	return licence._trusted_keys(frappe._dict(trusted_keys=account.get("trusted_keys") or "{}"))


def _remember_keys(account, fetched: dict):
	if fetched:
		try:
			known = json.loads(account.get("trusted_keys") or "{}")
		except ValueError:
			known = {}
		account.db_set("trusted_keys", json.dumps({**known, **fetched}))


def _me(account) -> Installation:
	return Installation(licence.PRODUCT, account.licence_domain, account.installation_id)


def _accept(account, envelope, fetched: dict | None = None) -> dict:
	keys = {**_keys(account), **(fetched or {})}
	if isinstance(envelope, dict) and envelope.get("kid") not in keys:  # abenext.com signs with a newer key
		try:
			published = licence._published_keys(licence._request("keys")[1].get("keys"))
			keys.update(published)
			_remember_keys(account, published)
		except licence.LicenceError:
			pass
	try:
		payload = verify_envelope(envelope if isinstance(envelope, dict) else {}, keys, "entitlement")
	except LicenceCheckError as e:
		raise AccountError(_("The licence received from abenext.com couldn't be verified, so it wasn't used.")) from e
	mine = (licence.PRODUCT, account.licence_domain, account.installation_id, account.installation_id)
	if (payload.get("product"), payload.get("site_domain"), payload.get("installation_id"), payload.get("aud")) != mine:
		raise AccountError(_("The licence received from abenext.com is for someone else, so it wasn't used."))
	return payload


def state(account) -> str:
	"""active, grace or read_only, from the stored signed entitlement. Works offline."""
	try:
		envelope = json.loads(account.entitlement or "null")
	except ValueError:
		envelope = None
	if not envelope or not account.licence_id:
		return "read_only"
	try:
		return evaluate_entitlement(envelope, _keys(account), _me(account)).state
	except Exception:
		return "read_only"


def activate(account, code: str):
	"""Connect the account with its Studio licence, once, with the code from abenext.com."""
	import abenext_studio

	code = (code or "").strip().upper()
	if not licence.CODE.match(code):
		raise AccountError(_("A Studio activation code looks like ABX-STUD-XXXX-XXXX-XXXX."))
	body = {
		"product": licence.PRODUCT,
		"activation_code": code,
		"site_domain": account.licence_domain,
		"installation_id": account.installation_id,
		"app_version": abenext_studio.__version__,
		"frappe_version": frappe.__version__,
		"timestamp": int(time.time()),
		"nonce": secrets.token_urlsafe(18),
	}
	status, reply = _post("activate", canonical(body), {"Content-Type": "application/json"})
	if status != 200 or reply.get("ok") is not True:
		raise AccountError(licence._error_text((reply.get("error") or {}).get("code")))
	fetched = licence._published_keys(reply.get("keys"))
	payload = _accept(account, reply.get("entitlement"), fetched)
	if not reply.get("licence_id") or not reply.get("signing_secret") or payload.get("licence_id") != reply["licence_id"]:
		raise AccountError(_("abenext.com gave an unexpected answer. Ask Abenext for a new activation code."))
	_remember_keys(account, fetched)
	account.db_set({"licence_id": reply["licence_id"], "plan": payload.get("plan"), "entitlement": json.dumps(reply["entitlement"]), "last_synced": now_datetime(), "last_error": None})
	set_encrypted_password(ACCOUNT, account.name, reply["signing_secret"], "signing_secret")
	frappe.db.commit()  # nosemgrep: the code is spent; keep the credentials whatever happens next
	sync(account, quietly=True)


def _signed(account, endpoint: str, **fields) -> dict:
	secret = get_decrypted_password(ACCOUNT, account.name, "signing_secret", raise_exception=False)
	if not account.licence_id or not secret:
		raise AccountError(_("Activate your Studio licence first."))
	body = {"product": licence.PRODUCT, "site_domain": account.licence_domain, "installation_id": account.installation_id, **fields}
	raw, headers = signed_request(body, account.licence_id, secret)
	status, reply = _post(endpoint, raw, headers)
	if status != 200 or reply.get("ok") is not True:
		code = (reply.get("error") or {}).get("code")
		raise AccountError(
			{
				"SITE_LIMIT_REACHED": _("Your plan's number of websites is reached. Remove a website, or ask Abenext for a bigger plan."),
				"LICENCE_READ_ONLY": _("Your Studio licence isn't active. Renew it on abenext.com to add websites."),
			}.get(code)
			or licence._error_text(code)
		)
	return reply


def _counts(account, reply: dict):
	account.db_set(
		{
			"site_limit": cint(reply.get("site_limit")),
			"sites_used": cint(reply.get("sites_used")),
			"storage_mb": cint(reply.get("storage_mb")),
			"last_synced": now_datetime(),
			"last_error": None,
		}
	)


def sync(account, quietly: bool = False):
	"""Ask abenext.com for the licence's state and the plan's numbers."""
	import abenext_studio

	try:
		reply = _signed(account, "entitlement", app_version=abenext_studio.__version__)
		payload = _accept(account, reply.get("entitlement"))
		account.db_set(
			{
				"entitlement": json.dumps(reply["entitlement"]),
				"plan": payload.get("plan"),
				"licence_state": payload.get("state"),
				"grace_until": payload.get("grace_until"),
				"lapse_reason": payload.get("read_only_reason") if payload.get("state") == "read_only" else None,
			}
		)
		_counts(account, _signed(account, "websites"))
	except AccountError as e:
		account.db_set({"last_error": str(e)[:500], "last_synced": now_datetime()})
		if not quietly:
			raise


def daily():
	"""Scheduler: keep every account's state fresh. Never raises."""
	if not enabled():
		return
	for name in frappe.get_all(ACCOUNT, filters={"licence_id": ["is", "set"]}, pluck="name"):
		try:
			sync(frappe.get_doc(ACCOUNT, name), quietly=True)
		except Exception:
			frappe.log_error(title=f"Studio account {name}: daily check failed")


# ---------------------------------------------------------------- websites


def websites(account) -> list[dict]:
	rows = frappe.get_all(
		WEBSITE,
		filters={"account": account.name, "status": ["not in", ["Removed", "Deleted"]]},
		fields=["name", "client", "site", "status", "domain", "made_on", "last_error"],
		order_by="creation",
	)
	for r in rows:
		r["url"] = signup.url(r.site)
	return rows


def describe(account) -> dict:
	"""What the console shows. Never the secret or the signed entitlement."""
	return {
		"account": account.account_name,
		"activated": bool(account.licence_id),
		"state": state(account) if account.licence_id else None,
		"plan": account.plan,
		"site_limit": cint(account.site_limit) or None,
		"sites_used": cint(account.sites_used),
		"storage_mb": cint(account.storage_mb) or None,
		"status": account.status,
		"last_error": account.last_error,
		"base_domain": signup.settings().base_domain,
		"portal": licence.PORTAL,
		"websites": websites(account),
		"grace_until": str(account.grace_until) if account.grace_until else None,
		"paused_on": str(account.paused_on) if account.paused_on else None,
		"delete_on": str(account.delete_on) if account.delete_on else None,
	}


def _clean_client(value) -> str:
	value = " ".join(str(value or "").split())
	if not value or len(value) > CLIENT:
		raise AccountError(_("Enter the client's name, at most {0} characters.").format(CLIENT))
	return value


def new_website(account, client: str, address: str, domain: str | None = None) -> dict:
	"""A website for one of the account's clients, on a spare site, licensed from the account's plan."""
	require_active(account)
	client = _clean_client(client)
	try:
		address = signup.clean_address(address)
	except signup.SignupError as e:
		raise AccountError(str(e)) from e
	if domain:
		from abenext_studio.engine import domains

		try:
			domain = domains.normalise(domain)
		except domains.DomainError as e:
			raise AccountError(str(e)) from e
	if state(account) == "read_only":
		raise AccountError(_("Your Studio licence isn't active. Renew it on abenext.com to add websites."))
	with filelock("studio_signup_create", timeout=TIMEOUT + 20):
		frappe.db.commit()  # nosemgrep: see what the previous holder of the lock saved
		# the address chosen when signing up belongs to the account itself, for its first website
		if not signup.is_free(address, besides=account.signup) or frappe.db.exists(WEBSITE, {"address": address, "status": ["!=", "Deleted"]}):
			raise AccountError(_("This address is taken. Choose another one."))
		if not signup.spares():
			signup._tell_owner(_("No spare sites are left for {0}").format(account.account_name), frappe._dict(business=account.account_name, person=client, email=account.user, address=address, name=account.name))
			raise AccountError(_("A new website can't be created right now. We've been told; please try again in a few minutes. No place of your plan was used."))
		site = signup.site_name(address)
		reply = _signed(account, "site_code", website_domain=site)
		_counts(account, reply)
		row = frappe.get_doc({"doctype": WEBSITE, "account": account.name, "client": client, "address": address, "site": site, "status": "Creating", "domain": domain}).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep: the site folder below must never exist without its record
		free = signup.spares()[0]
		config = {k: v for k, v in signup._config(free).items() if k not in ("studio_spare", "pause_scheduler")}
		config.update({k: frappe.conf[k] for k in ("ssl_certificate", "ssl_certificate_key") if frappe.conf.get(k)})
		config.update({"studio_signup": row.name, "host_name": signup.url(site)})
		if cint(reply.get("storage_mb")):
			config["studio_storage_mb"] = cint(reply["storage_mb"])  # the plan's storage, out of the website's reach
		signup._write_config(free, config)
		import os

		os.rename(os.path.join(signup._sites(), free), os.path.join(signup._sites(), site))
		user = frappe.db.get_value("User", account.user, ["first_name", "time_zone"], as_dict=True)
		order = {"id": row.name, "business": client, "person": user.first_name, "email": account.user, "time_zone": user.time_zone, "code": reply["activation_code"], "needs_code": True, "domain": domain, "login": True}
		result = _site_process(site, "hand_over", order)
		if not result.get("link"):
			row.db_set({"last_error": str(result.get("message") or "")[:500]})
			frappe.db.commit()  # nosemgrep: keep the problem for the owner
			frappe.log_error(title=f"Studio account: {site} couldn't be handed over", message=result.get("message"))
			raise AccountError(_("Something went wrong while creating the website. We've been told; try again in a minute to continue it."))
		row.db_set({"status": "Ready", "made_on": now_datetime(), "last_error": None})
		frappe.db.commit()  # nosemgrep: before the lock is released
	return {"site": site, "url": signup.url(site), "link": result["link"]}


def finish(account, website: str) -> dict:
	"""Continue a website that stopped half-way (the hand-over failed). Uses no new place."""
	require_active(account)
	row = _own(account, website)
	if row.status != "Creating":
		return {"site": row.site}
	reply = _signed(account, "site_code", website_domain=row.site)
	user = frappe.db.get_value("User", account.user, ["first_name", "time_zone"], as_dict=True)
	order = {"id": row.name, "business": row.client, "person": user.first_name, "email": account.user, "time_zone": user.time_zone, "code": reply["activation_code"], "needs_code": True, "domain": row.domain, "login": True}
	result = _site_process(row.site, "hand_over", order)
	if not result.get("link"):
		row.db_set("last_error", str(result.get("message") or "")[:500])
		raise AccountError(_("The website still couldn't be finished. We've been told."))
	row.db_set({"status": "Ready", "made_on": now_datetime(), "last_error": None})
	return {"site": row.site, "link": result["link"]}


def _own(account, website: str):
	row = frappe.db.get_value(WEBSITE, {"name": website, "account": account.name}, "name")
	if not row:
		raise frappe.PermissionError(_("This website isn't in your account."))
	return frappe.get_doc(WEBSITE, row)


def open_website(account, website: str) -> dict:
	"""A link that signs the account's login in on the website, once, within two minutes."""
	require_active(account)
	row = _own(account, website)
	if row.status != "Ready":
		raise AccountError(_("This website isn't ready yet."))
	result = _site_process(row.site, "login", {"id": row.name, "email": account.user})
	if not result.get("link"):
		raise AccountError(_("The website couldn't be opened. Try again, or sign in there with your email address."))
	return {"link": result["link"]}


def remove_website(account, website: str) -> dict:
	"""Free the website's place. Studio there becomes view-only; the site and its published pages stay."""
	require_active(account)
	row = _own(account, website)
	if row.status == "Removed":
		return {"removed": True}
	reply = _signed(account, "release_site", website_domain=row.site)
	_counts(account, reply)
	from abenext_studio.engine import lapse

	row.db_set({"status": "Removed", "removed_on": now_datetime(), "delete_on": lapse.removal_date()})
	signup._tell_owner(_("Website removed from an account: {0}").format(row.site), frappe._dict(business=account.account_name, person=row.client, email=account.user, address=row.address, name=account.name))
	return {"removed": True}


# ---------------------------------------------------------------- the other site, in its own process


def _site_process(site: str, action: str, order: dict) -> dict:
	try:
		done = subprocess.run(
			[sys.executable, "-m", "abenext_studio.signup_site", site, action],
			input=json.dumps(order), capture_output=True, text=True, timeout=TIMEOUT, cwd=signup._sites(),
		)
		return json.loads(done.stdout.strip().split("\n")[-1])
	except subprocess.TimeoutExpired:
		return {"message": "The website took too long to answer."}
	except ValueError:
		return {"message": done.stderr[-2000:] or "The website gave no answer."}
