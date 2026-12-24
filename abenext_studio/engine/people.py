"""Who works in Studio (R98): invite people, choose their Studio roles, take their access away.

A Studio administrator often isn't the site's System Manager, and the site often runs the business's ERPNext too.
So these rules keep this from becoming a way to more rights, or to somebody else's account:

* Only the six Studio roles are ever given or taken. All other roles of a person stay as they are.
* On a site with other apps, making a new login or turning a customer's login into one with Desk needs a System Manager.
* A System Manager's access is changed by System Managers only, and nobody changes their own.
* Studio switches off only logins it made itself, and only if they have no other roles.
* An invitation link works only for a login that Studio made, that nobody ever used, and that has no other roles.
  A person who already has a login gets no link that could change their password.
"""

import hashlib
import secrets

import frappe
from frappe import _
from frappe.sessions import clear_sessions
from frappe.utils import add_days, cint, get_fullname, now_datetime, validate_email_address

from abenext_studio.engine import mail
from abenext_studio.permissions import STUDIO_ADMINISTRATOR, STUDIO_ROLES

PERSON = "Studio Person"
SYSTEM_MANAGER = "System Manager"
OWN_APPS = {"frappe", "abenext_studio"}
AUTOMATIC = {"All", "Guest", "Desk User"}
STANDARD = ("Administrator", "Guest")
LINK_DAYS = 7


class PeopleError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- facts


def is_system_manager(user: str | None = None) -> bool:
	return SYSTEM_MANAGER in frappe.get_roles(user or frappe.session.user)


def has_other_apps() -> bool:
	return bool(set(frappe.get_installed_apps()) - OWN_APPS)


def may_create_logins() -> bool:
	return is_system_manager() or not has_other_apps()


def _held(doc) -> set[str]:
	return {r.role for r in doc.roles}


def _others(doc) -> set[str]:
	return _held(doc) - set(STUDIO_ROLES) - AUTOMATIC


def _made_here(user: str) -> str | None:
	return frappe.db.get_value(PERSON, {"user": user}, "name")


def _unused(doc) -> bool:
	return not (doc.last_login or doc.last_active or doc.last_password_reset_date)


def _why_locked(doc) -> str | None:
	"""Why the signed-in person can't change this one."""
	if doc.name == frappe.session.user:
		return _("You can't change your own access. Ask another administrator.")
	if SYSTEM_MANAGER in _held(doc) and not is_system_manager():
		return _("A System Manager's access is changed in Desk by a System Manager.")
	if doc.role_profile_name:
		return _("This person's roles come from the role profile “{0}”. Change it in Desk.").format(doc.role_profile_name)
	if doc.user_type not in ("System User", "Website User"):
		return _("This person has the user type “{0}”. Change it in Desk.").format(doc.user_type)
	return None


def listing() -> list[dict]:
	"""People with a Studio role. Other users of the site aren't shown."""
	names = frappe.get_all("Has Role", filters={"parenttype": "User", "role": ["in", STUDIO_ROLES], "parent": ["not in", STANDARD]}, pluck="parent", distinct=True)
	out = []
	for name in names:
		doc = frappe.get_doc("User", name)
		if not doc.enabled:
			continue
		waiting = bool(_made_here(name)) and _unused(doc)
		out.append(
			{
				"user": name,
				"name": doc.full_name or name,
				"image": doc.user_image,
				"roles": [r for r in STUDIO_ROLES if r in _held(doc)],
				"waiting": waiting,
				"invited_on": str(frappe.db.get_value(PERSON, {"user": name}, "invited_on")) if waiting else None,
				"last_active": str(doc.last_active) if doc.last_active else None,
				"you": name == frappe.session.user,
				"locked": _why_locked(doc),
				"keeps_login": not _made_here(name) or bool(_others(doc)),
			}
		)
	return sorted(out, key=lambda p: (not p["you"], p["name"].lower()))


# ---------------------------------------------------------------- changes


def _roles(roles) -> list[str]:
	if not isinstance(roles, list) or not roles or any(r not in STUDIO_ROLES for r in roles):
		raise PeopleError(_("Choose at least one role."))
	return [r for r in STUDIO_ROLES if r in roles]


def _get(user: str):
	if user in STANDARD or not frappe.db.exists("User", user):
		raise PeopleError(_("This person doesn't have access to Studio."))
	return frappe.get_doc("User", user, for_update=True)


def _changeable(user: str):
	doc = _get(user)
	if not _held(doc) & set(STUDIO_ROLES):
		raise PeopleError(_("This person doesn't have access to Studio."))
	if reason := _why_locked(doc):
		raise PeopleError(reason)
	return doc


def _set_studio_roles(doc, roles: list[str]):
	doc.set("roles", [r for r in doc.roles if r.role not in STUDIO_ROLES])
	for role in roles:
		doc.append("roles", {"role": role})


def invite(email: str, name: str, roles) -> dict:
	"""Give someone access. `link` is only there when this site can't send email and the login is new."""
	roles = _roles(roles)
	email = str(email or "").strip().lower()
	name = " ".join(str(name or "").split())
	if not validate_email_address(email) or "," in email or len(email) > 140:
		raise PeopleError(_("Enter a valid email address."))
	if existing := frappe.db.get_value("User", {"email": email}, "name"):
		return _add_existing(_get(existing), roles)
	if not may_create_logins():
		raise PeopleError(_("Nobody on this site has this email address. A System Manager must create the login first, because this site is used for more than the website."))
	if not name or len(name) > 80:
		raise PeopleError(_("Enter the person's name."))
	doc = frappe.get_doc({"doctype": "User", "email": email, "first_name": name, "send_welcome_email": 0})
	doc.flags.no_welcome_mail = True
	_set_studio_roles(doc, roles)
	doc.insert(ignore_permissions=True)
	return _send_link(doc)


def _add_existing(doc, roles) -> dict:
	if _held(doc) & set(STUDIO_ROLES) and doc.enabled:
		raise PeopleError(_("{0} already has access. Change the roles in the list.").format(doc.full_name))
	if reason := _why_locked(doc):
		raise PeopleError(reason)
	ours = _made_here(doc.name) and not _others(doc)
	if not doc.enabled and not ours:
		raise PeopleError(_("This person's login is switched off. A System Manager can switch it on in Desk."))
	if doc.user_type != "System User" and not ours and not may_create_logins():
		raise PeopleError(_("This is a customer's login. A System Manager must give it access first."))
	doc.enabled = 1
	_set_studio_roles(doc, roles)
	doc.save(ignore_permissions=True)
	if ours and _unused(doc):
		return _send_link(doc)
	try:
		mail.send(
			doc.name,
			_("You can now work on {0}").format(_website()),
			[_("Hello {0},").format(doc.full_name), _("{0} gave you access to the website in Abenext Studio. Log in as usual.").format(get_fullname(frappe.session.user))],
			(_("Open Studio"), frappe.utils.get_url("/studio")),
		)
	except mail.MailError:
		return {"added": doc.full_name, "told": False}  # they have access; only the message is missing
	return {"added": doc.full_name, "told": True}


def set_roles(user: str, roles):
	roles = _roles(roles)
	doc = _changeable(user)
	_set_studio_roles(doc, roles)
	doc.save(ignore_permissions=True)


def remove(user: str):
	"""Take the Studio roles away, and the login too if Studio made it and it's for nothing else."""
	doc = _changeable(user)
	person = _made_here(doc.name)
	_set_studio_roles(doc, [])
	if person:
		frappe.db.set_value(PERSON, person, "token_hash", None)
		if not _others(doc):
			doc.enabled = 0
	doc.save(ignore_permissions=True)
	clear_sessions(doc.name, force=True)


# ---------------------------------------------------------------- the link


def _hash(token: str) -> str:
	return hashlib.sha256(token.encode()).hexdigest()


def _website() -> str:
	return frappe.db.get_value("Studio Website", {}, "website_name") or frappe.local.site


def _send_link(doc) -> dict:
	token = secrets.token_urlsafe(32)
	name = _made_here(doc.name)
	person = frappe.get_doc(PERSON, name) if name else frappe.get_doc({"doctype": PERSON, "user": doc.name})
	person.update({"invited_by": frappe.session.user, "invited_on": now_datetime(), "token_hash": _hash(token)})
	person.save(ignore_permissions=True)
	link = frappe.utils.get_url(f"/studio-invite/{token}")
	if not mail.can_send():
		return {"added": doc.full_name, "link": link}
	mail.send(
		doc.name,
		_("Work on the website of {0}").format(_website()),
		[_("Hello {0},").format(doc.full_name), _("{0} invited you to work on the website in Abenext Studio. Open this link and choose a password:").format(get_fullname(frappe.session.user))],
		(_("Accept the invitation"), link),
		_("The link works for {0} days. If you don't expect this, ignore this email.").format(LINK_DAYS),
	)
	return {"added": doc.full_name, "told": True}


def resend(user: str) -> dict:
	doc = _changeable(user)
	if not _made_here(doc.name) or _others(doc) or not _unused(doc) or not doc.enabled:
		raise PeopleError(_("{0} already has a login and doesn't need an invitation.").format(doc.full_name))
	return _send_link(doc)


def by_token(token):
	"""The login an invitation is for, as long as nobody has used it."""
	row = frappe.db.get_value(PERSON, {"token_hash": _hash(str(token))}, ["user", "invited_on"], as_dict=True) if token else None
	doc = frappe.get_doc("User", row.user) if row and frappe.db.exists("User", row.user) else None
	if not doc or row.invited_on < add_days(now_datetime(), -LINK_DAYS) or not doc.enabled or not _unused(doc) or _others(doc) or not _held(doc) & set(STUDIO_ROLES):
		raise PeopleError(_("This invitation has expired or was already used. If you have a password, log in. If not, ask for a new invitation."))
	return doc


def accept(token) -> str:
	"""Where the person chooses a password. The path only: it's this site."""
	doc = by_token(token)
	link = doc._reset_password(send_email=False)
	frappe.cache.hset("redirect_after_login", doc.name, "/studio")
	return link[link.index("/update-password") :]
