"""One login: from the customer's Abenext account straight into the Studio console (R109).

The customer buys a Studio plan on abenext.com and presses "Open Studio console" in their Abenext account. abenext.com
signs a short-lived ticket (HMAC-SHA256 with a secret that only the two servers share, `studio_handoff_secret` in
both site configs) that says who they are and which licence is theirs, and, the first time, carries a fresh
activation code for it. This site checks the ticket and signs them in:

* the account that holds the licence, if there is one (only for the same email address);
* otherwise their account without a licence yet, which takes the code;
* otherwise a new account, named after their company, with the code.

So there is no second password, no second sign-up form and no code to copy. A ticket is good for five minutes and
once only. It never signs anyone in who has Desk roles.
"""

import base64
import hashlib
import hmac
import json
import re
import time
import uuid

import frappe
from frappe import _

from abenext_studio.engine import accounts, signup

MAX_AGE = 300
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HandoffError(frappe.ValidationError):
	pass


def _secret() -> bytes:
	value = frappe.conf.get("studio_handoff_secret") or ""
	if len(value) < 32:
		raise HandoffError(
			_("Opening the console from your Abenext account isn't set up on this server yet.")
		)
	return value.encode()


def sign(payload: dict, secret: str) -> str:
	"""What abenext.com does (tests use it too)."""
	raw = (
		base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
		.decode()
		.rstrip("=")
	)
	return raw + "." + hmac.new(secret.encode(), raw.encode(), hashlib.sha256).hexdigest()


def _seen(key: str) -> bool:
	return bool(frappe.cache.get_value(key))


def _remember(key: str):
	frappe.cache.set_value(key, 1, expires_in_sec=MAX_AGE * 2)


def read(ticket: str) -> dict:
	"""The ticket's contents, if it's genuine, fresh and not used before."""
	raw, _dot, sig = str(ticket or "").partition(".")
	if not raw or not sig:
		raise HandoffError(_("This link isn't valid. Open the console again from your Abenext account."))
	if not hmac.compare_digest(hmac.new(_secret(), raw.encode(), hashlib.sha256).hexdigest(), sig):
		raise HandoffError(_("This link isn't valid. Open the console again from your Abenext account."))
	try:
		data = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
	except ValueError as e:
		raise HandoffError(_("This link isn't valid.")) from e
	if (
		data.get("v") != 1
		or not isinstance(data.get("exp"), int)
		or data["exp"] < time.time()
		or data["exp"] > time.time() + MAX_AGE + 60
	):
		raise HandoffError(_("This link has expired. Open the console again from your Abenext account."))
	key = f"studio:handoff:{hashlib.sha256(str(data.get('nonce')).encode()).hexdigest()}"
	if not data.get("nonce") or _seen(key):
		raise HandoffError(_("This link was used already. Open the console again from your Abenext account."))
	_remember(key)
	email = str(data.get("email") or "").strip().lower()
	if not EMAIL.match(email) or not data.get("licence"):
		raise HandoffError(_("This link isn't valid."))
	data["email"] = email
	return data


def _slug(company: str, email: str) -> str:
	"""A free address for the account's own licence, from the company name."""
	base = (
		re.sub(r"[^a-z0-9]+", "-", (company or email.split("@")[0]).lower()).strip("-")[:32].strip("-")
		or "studio"
	)
	if len(base) < 3:
		base = f"{base}-studio"
	for n in range(0, 100):
		slug = base if n == 0 else f"{base}-{n + 1}"
		try:
			signup.clean_address(slug)
		except signup.SignupError:
			continue
		if not frappe.db.exists(accounts.ACCOUNT, {"slug": slug}) and signup.is_free(slug):
			return slug
	raise HandoffError(_("Couldn't choose an address for your account. Contact us."))


def _new_account(data: dict):
	accounts._role()
	email, person = data["email"], (data.get("name") or data["email"].split("@")[0])[:140]
	company = (data.get("company") or person)[:140]
	user = frappe.db.get_value("User", email, ["name", "user_type"], as_dict=True)
	if not user:
		u = frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": person,
				"user_type": "Website User",
				"send_welcome_email": 0,
			}
		)
		u.flags.no_welcome_mail = True
		u.append("roles", {"role": accounts.ROLE})
		u.insert(ignore_permissions=True)
	else:
		frappe.get_doc("User", user.name).add_roles(accounts.ROLE)
	slug = _slug(company, email)
	account = frappe.get_doc(
		{
			"doctype": accounts.ACCOUNT,
			"account_name": company,
			"slug": slug,
			"user": email,
			"status": "Active",
			"installation_id": str(uuid.uuid4()),
			"licence_domain": accounts.licence_domain(slug),
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()  # nosemgrep: the account must exist whatever the activation does
	signup._tell_owner(
		_("New Studio account from abenext.com: {0}").format(company),
		frappe._dict(business=company, person=person, email=email, address=slug, name=account.name),
	)
	return account


def enter(ticket: str) -> str:
	"""Check the ticket and find or make the account. Returns the login to sign in."""
	if not signup.is_desk() or not accounts.enabled():
		raise HandoffError(_("This isn't the Studio console."))
	data = read(ticket)
	email = data["email"]
	user = frappe.db.get_value("User", email, ["name", "user_type", "enabled"], as_dict=True)
	if user and (
		user.user_type != "Website User" or set(frappe.get_roles(email)) & {"System Manager", "Administrator"}
	):
		raise HandoffError(
			_("This email address has a staff login here. Use a customer email address for Studio.")
		)
	if user and not user.enabled:
		raise HandoffError(_("This login is switched off. Contact us."))
	account = frappe.db.get_value(
		accounts.ACCOUNT, {"licence_id": data["licence"], "status": ["!=", "Closed"]}, "name"
	)
	if account:
		account = frappe.get_doc(accounts.ACCOUNT, account)
		if (account.user or "").lower() != email:
			raise HandoffError(
				_("This licence's Studio account belongs to another login ({0}). Sign in with it.").format(
					account.user
				)
			)
	else:
		account = frappe.db.get_value(accounts.ACCOUNT, {"user": email, "status": ["!=", "Closed"]}, "name")
		account = frappe.get_doc(accounts.ACCOUNT, account) if account else _new_account(data)
		if account.licence_id and account.licence_id != data["licence"]:
			raise HandoffError(_("Your Studio account already has another licence. Contact us to move it."))
		if not account.licence_id:
			if not data.get("code"):
				raise HandoffError(
					_("Open the console again from your Abenext account to connect your licence.")
				)
			try:
				accounts.activate(account, data["code"])
			except accounts.AccountError as e:
				raise HandoffError(str(e)) from e
	return account.user
