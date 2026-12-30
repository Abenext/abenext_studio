"""Customers create their own website: the "desk", the one site of a bench where people sign up (R96).

A website is a Frappe site of its own. Making one takes minutes and the database's root password, which a web
process must never have. So the server's owner prepares empty spare sites in advance (`abenext_studio.signup.prepare`),
and a sign-up only moves one of them to the customer's address and hands it over, which takes seconds.

* A site is a desk only if the server's owner wrote `studio_signup_desk` in its site_config.json. Nobody can turn
  that on from inside a site, so a customer's own site never becomes one.
* Nothing exists for a person until they opened the link in their email. Only a hash of the link's token is kept.
* Money and trials stay on abenext.com: the customer brings an activation code, made for exactly this address. It is
  passed on to the new site and never stored here.
* The desk never writes in another site's database itself: a separate process does (abenext_studio/signup_site.py).
"""

import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import zoneinfo
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, cint, now_datetime, validate_email_address
from frappe.utils.synchronization import filelock

from abenext_studio.engine import mail
from abenext_studio.licensing.licence import CODE, PORTAL

DOCTYPE = "Studio Sign-up"
SETTINGS = "Studio Sign-up Settings"
ADDRESS = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$")
# Names people would mistake for the company's own, or that mail and certificates use.
RESERVED = frozenset(
	"abenext admin administrator api app assets autoconfig autodiscover billing blog cdn dashboard desk dns email erp "
	"ftp help host hostmaster imap localhost login mail mx new ns ns1 ns2 payment payments pop portal postmaster root "
	"secure security server signup smtp spare spares ssl staging start static status studio support test vpn webmail www".split()
)
HOLDS = ("Waiting for approval", "Approved", "Creating", "Ready")  # these keep an address
LIMITS = {"business": 60, "person": 80, "email": 140}
MAILS_PER_ADDRESS = 3  # confirmation emails to one address in a day
LINK_DAYS = 30
FIRST_LOGIN_DAYS = 7
TIMEOUT = 100


class SignupError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- the desk


def is_desk() -> bool:
	return bool(cint(frappe.conf.get("studio_signup_desk")))


def require_desk():
	if not is_desk():
		raise frappe.DoesNotExistError(_("Page not found"))


def settings():
	return frappe.get_cached_doc(SETTINGS)


def problems(s=None) -> list[str]:
	"""Why nobody can sign up here yet, in the owner's words."""
	s = s or settings()
	if not is_desk():
		return [_("This site isn't set up for sign-ups. The server's owner does that in its site_config.json.")]
	out = []
	if not s.enabled:
		out.append(_("“Accept new customers” is off."))
	if not s.base_domain:
		out.append(_("Enter the domain under which websites get their address."))
	if not s.privacy_url:
		out.append(_("Enter the address of your privacy policy."))
	if not mail.can_send():
		out.append(_("This site can't send email. Set up an outgoing email account."))
	return out


def require_open():
	require_desk()
	if problems():
		raise SignupError(_("New websites can't be created at the moment. Please try again later."))


# ---------------------------------------------------------------- sites on this bench


def _sites() -> str:
	return os.path.abspath(os.path.join(frappe.get_site_path(), ".."))


def _config(site: str) -> dict:
	try:
		with open(os.path.join(_sites(), site, "site_config.json"), encoding="utf-8") as f:
			return json.load(f)
	except (OSError, ValueError):
		return {}


def _write_config(site: str, config: dict):
	path = os.path.join(_sites(), site, "site_config.json")
	mode = os.stat(path).st_mode & 0o777
	temp = f"{path}.{secrets.token_hex(4)}"
	with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "w", encoding="utf-8") as f:
		json.dump(config, f, indent=1, sort_keys=True)
	os.replace(temp, path)


def spares() -> list[str]:
	"""Finished, unused sites, oldest first."""
	base = _sites()
	names = [n for n in os.listdir(base) if n.startswith("spare-") and _config(n).get("studio_spare") == "ready"]
	return sorted(names, key=lambda n: (os.stat(os.path.join(base, n)).st_ctime, n))


def site_name(address: str) -> str:
	return f"{address}.{settings().base_domain}"


def url(site: str) -> str:
	"""The site's address, with the desk's own scheme and port."""
	here = urlsplit(frappe.utils.get_url())
	return f"{here.scheme}://{site}{f':{here.port}' if here.port else ''}"


# ---------------------------------------------------------------- the address


def clean_address(value) -> str:
	address = str(value or "").strip().lower()
	if not ADDRESS.match(address) or "--" in address:
		raise SignupError(_("Use 3 to 40 letters, numbers and single hyphens, for example my-shop."))
	if address in RESERVED:
		raise SignupError(_("This address can't be used. Choose another one."))
	return address


def is_free(address: str, besides: str | None = None) -> bool:
	held = {"address": address, "status": ["in", HOLDS]}
	if besides:
		held["name"] = ["!=", besides]
	if frappe.db.table_exists("Studio Account Website") and frappe.db.exists("Studio Account Website", {"address": address, "status": ["!=", "Removed"]}):
		return False
	return not os.path.lexists(os.path.join(_sites(), site_name(address))) and not frappe.db.exists(DOCTYPE, held)


# ---------------------------------------------------------------- signing up


def _hash(token: str) -> str:
	return hashlib.sha256(token.encode()).hexdigest()


def _line(value, field: str, message: str) -> str:
	value = " ".join(str(value or "").split())
	if not value or len(value) > LIMITS[field]:
		raise SignupError(message)
	return value


def request(business, person, email, address, time_zone=None):
	"""Keep a request and send the link that confirms it. Says nothing about whether the person is known here."""
	require_open()
	business = _line(business, "business", _("Enter the name of your business, at most {0} characters.").format(LIMITS["business"]))
	person = _line(person, "person", _("Enter your name."))
	email = _line(email, "email", _("Enter your email address.")).lower()
	if not validate_email_address(email) or "," in email:
		raise SignupError(_("Enter a valid email address."))
	address = clean_address(address)
	if not is_free(address):
		raise SignupError(_("This address is taken. Choose another one."))
	yesterday = add_to_date(now_datetime(), hours=-24)
	if frappe.db.count(DOCTYPE, {"creation": [">", yesterday]}) >= 5 * cint(settings().daily_limit):
		raise SignupError(_("Too many people are signing up right now. Please try again tomorrow."))
	if frappe.db.count(DOCTYPE, {"email": email, "creation": [">", yesterday]}) >= MAILS_PER_ADDRESS:
		return  # the inbox already has several links; another one would only help someone who annoys its owner
	if frappe.db.count(DOCTYPE, {"email": email, "status": ["in", HOLDS]}) >= cint(settings().per_person):
		_mail(
			email,
			_("You already have a website with us"),
			[_("Someone, probably you, asked for a new website with this email address. It already has one, or a request for one."), _("If you need another, reply to this email. If it wasn't you, you can ignore this.")],
		)
		return
	doc = frappe.get_doc(
		{"doctype": DOCTYPE, "business": business, "person": person, "email": email, "address": address, "time_zone": _zone(time_zone), "status": "Unconfirmed"}
	)
	link = _new_link(doc)
	doc.insert(ignore_permissions=True)
	_mail(
		email,
		_("Confirm your email address"),
		[_("Hello {0},").format(person), _("you're one step away from your new website for {0}. Open this link to confirm that this is your email address:").format(business)],
		(_("Confirm and continue"), link),
		_("If you didn't ask for a website, ignore this email. Nothing is created, and your details are deleted after a week."),
	)


def _zone(value) -> str | None:
	return value if isinstance(value, str) and value in zoneinfo.available_timezones() else None


def _new_link(doc) -> str:
	token = secrets.token_urlsafe(32)
	doc.token_hash = _hash(token)
	return frappe.utils.get_url(f"/studio-signup/{token}")


def by_token(token):
	require_desk()
	name = frappe.db.get_value(DOCTYPE, {"token_hash": _hash(str(token or ""))}, "name") if token else None
	doc = frappe.get_doc(DOCTYPE, name) if name else None
	if not doc or doc.modified < add_days(now_datetime(), -LINK_DAYS):
		raise SignupError(_("This link has expired or isn't complete. Open it from the newest email, or sign up again."))
	return doc


def describe(doc) -> dict:
	"""What the person may see of their own request."""
	s = settings()
	site = doc.site or site_name(doc.address)
	return {
		"status": doc.status,
		"business": doc.business,
		"address": doc.address,
		"base_domain": s.base_domain,
		"site": site,
		"url": url(site) if doc.status == "Ready" else None,
		"needs_code": bool(s.require_code) and doc.status in ("Approved", "Creating"),
		"portal": PORTAL,
		"accounts": bool(s.get("accounts")),
	}


def confirm(token, address):
	"""The person has the email, so the request counts and the address is kept for them."""
	require_open()
	address = clean_address(address)
	with filelock("studio_signup", timeout=30):
		frappe.db.commit()  # nosemgrep: see what the previous holder of the lock saved
		doc = by_token(token)
		if doc.status != "Unconfirmed":
			return doc
		if not is_free(address, doc.name):
			raise SignupError(_("This address is taken. Choose another one."))
		if frappe.db.count(DOCTYPE, {"email": doc.email, "status": ["in", HOLDS]}) >= cint(settings().per_person):
			raise SignupError(_("There is already a website or a request with this email address."))
		wait = bool(settings().approve_first)
		doc.update({"address": address, "confirmed_on": now_datetime(), "status": "Waiting for approval" if wait else "Approved"})
		doc.save(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep: before the lock is released
	if wait:
		_tell_owner(_("New website request: {0}").format(doc.business), doc)
	return doc


def approve(doc):
	link = _new_link(doc)
	doc.status = "Approved"
	doc.save(ignore_permissions=True)
	_mail(
		doc.email,
		_("Your website is approved"),
		[_("Hello {0},").format(doc.person), _("your website {0} can now be created. Open this link to finish:").format(site_name(doc.address))],
		(_("Create my website"), link),
		_("The link works for {0} days.").format(LINK_DAYS),
	)


def decline(doc):
	doc.update({"status": "Declined", "token_hash": None})
	doc.save(ignore_permissions=True)
	_mail(doc.email, _("Your website request"), [_("Hello {0},").format(doc.person), _("we can't create a website for you at the moment. If you think this is a mistake, reply to this email.")])


# ---------------------------------------------------------------- creating the website


def create(token, code=None) -> dict:
	"""Hand a spare site over. Safe to repeat: the second call finds the site the first one made."""
	require_open()
	code = str(code or "").strip().upper()
	with filelock("studio_signup_create", timeout=TIMEOUT + 20):
		frappe.db.commit()  # nosemgrep: see what the previous holder of the lock saved
		doc = by_token(token)
		if doc.status not in ("Approved", "Creating", "Ready"):
			raise SignupError(_("Your website can't be created yet."))
		if doc.status == "Ready" and doc.made_on < add_days(now_datetime(), -FIRST_LOGIN_DAYS):
			if settings().get("accounts"):
				return {"link": frappe.utils.get_url("/login?redirect-to=/studio-account")}
			return {"link": f"{url(doc.site)}/login"}
		if code and not CODE.match(code):
			raise SignupError(_("An activation code looks like ABX-STUD-XXXX-XXXX-XXXX."))
		if settings().get("accounts"):  # several websites: an account, and websites from its console (R104)
			from abenext_studio.engine import accounts

			result = accounts.open_from_signup(doc, code)
			first = doc.status != "Ready"
			doc.update({"status": "Ready", "made_on": doc.made_on or now_datetime(), "site": accounts.licence_domain(doc.address), "last_error": None})
			doc.save(ignore_permissions=True)
			frappe.db.commit()  # nosemgrep: before the lock is released
			if first:
				_welcome_account(doc)
			return result
		if settings().require_code and not code and doc.status == "Approved":
			raise SignupError(_("Enter your activation code."))
		site = _take_site(doc)
		result = _hand_over(site, doc, code)
		first = bool(result.get("link")) and doc.status != "Ready"
		if result.get("link"):
			doc.update({"status": "Ready", "made_on": doc.made_on or now_datetime(), "last_error": None})
		else:
			doc.last_error = str(result.get("message") or "")[:500]
		doc.save(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep: before the lock is released
	if not result.get("link"):
		if not result.get("expected"):
			frappe.log_error(title=f"Studio sign-up: {site} couldn't be finished", message=result.get("message"))
			frappe.db.commit()  # nosemgrep: the log must stay although the request fails
			raise SignupError(_("Something went wrong while creating your website. Please try again in a minute."))
		raise SignupError(result["message"])
	if first:
		_welcome(doc, site)
	return {"link": result["link"]}


def _take_site(doc) -> str:
	"""Move a spare site to the customer's address, unless an earlier attempt already did."""
	site = doc.site or site_name(doc.address)
	path = os.path.join(_sites(), site)
	if os.path.lexists(path):
		if _config(site).get("studio_signup") != doc.name:
			raise SignupError(_("This address was taken in the meantime. Please reply to our email."))
		return site
	today = add_to_date(now_datetime(), hours=-24)
	if frappe.db.count(DOCTYPE, {"made_on": [">", today]}) >= cint(settings().daily_limit):
		raise SignupError(_("No more websites can be created today. Your link still works tomorrow."))
	free = spares()
	if not free:
		_tell_owner(_("No spare sites are left for {0}").format(doc.business), doc)
		raise SignupError(_("Your website can't be created right now. We've been told, and your link stays valid. Your activation code wasn't used."))
	config = {k: v for k, v in _config(free[0]).items() if k not in ("studio_spare", "pause_scheduler")}
	# the desk's certificate covers every name under the domain; `bench setup nginx` reads it from each site
	config.update({k: frappe.conf[k] for k in ("ssl_certificate", "ssl_certificate_key") if frappe.conf.get(k)})
	config.update({"studio_signup": doc.name, "host_name": url(site)})
	doc.update({"status": "Creating", "site": site})
	doc.save(ignore_permissions=True)
	frappe.db.commit()  # nosemgrep: the folder below must never exist without its request
	_write_config(free[0], config)  # from here on it isn't a spare any more, whatever happens next
	os.rename(os.path.join(_sites(), free[0]), path)
	return site


def _hand_over(site: str, doc, code: str) -> dict:
	"""Run signup_site.py for the new site, in a process of its own. The code travels through a pipe, not the command."""
	order = {"id": doc.name, "business": doc.business, "person": doc.person, "email": doc.email, "time_zone": doc.time_zone, "code": code, "needs_code": bool(settings().require_code)}
	try:
		done = subprocess.run(
			[sys.executable, "-m", "abenext_studio.signup_site", site],
			input=json.dumps(order), capture_output=True, text=True, timeout=TIMEOUT, cwd=_sites(),
		)
		return json.loads(done.stdout.strip().split("\n")[-1])
	except subprocess.TimeoutExpired:
		return {"message": "The hand-over took too long."}
	except ValueError:
		return {"message": done.stderr[-2000:] or "The hand-over gave no answer."}


# ---------------------------------------------------------------- emails


def _mail(*args, **kwargs):
	try:
		mail.send(*args, **kwargs)
	except mail.MailError as e:
		raise SignupError(str(e)) from e


def _quietly(*args, **kwargs):
	"""For emails that nothing depends on."""
	try:
		_mail(*args, **kwargs)
	except SignupError:
		frappe.clear_last_message()


def _tell_owner(subject: str, doc):
	if settings().notify:
		_quietly(settings().notify, subject, [f"{doc.business}, {doc.person} ({doc.email})", site_name(doc.address)], (_("Open the request"), frappe.utils.get_url(f"/app/studio-sign-up/{doc.name}")))


def _welcome(doc, site: str):
	_quietly(
		doc.email,
		_("Your website is ready to build"),
		[_("Hello {0},").format(doc.person), _("your website {0} exists now. Visitors see nothing until you publish it. Log in here with your email address:").format(site)],
		(_("Open Studio"), f"{url(site)}/studio"),
	)
	_tell_owner(_("New website: {0}").format(doc.business), doc)


def _welcome_account(doc):
	_quietly(
		doc.email,
		_("Your Studio account is ready"),
		[_("Hello {0},").format(doc.person), _("your account for {0} is ready. Create websites for your clients in the Studio console:").format(doc.business)],
		(_("Open the Studio console"), frappe.utils.get_url("/studio-account")),
	)
	_tell_owner(_("New Studio account: {0}").format(doc.business), doc)


# ---------------------------------------------------------------- clean-up


def purge():
	"""Daily: forget people who never confirmed, were declined, or didn't come back. Websites are never touched."""
	if not is_desk():
		return
	for statuses, days in ((("Unconfirmed",), 7), (("Declined", "Approved"), LINK_DAYS)):
		for name in frappe.get_all(DOCTYPE, filters={"status": ["in", statuses], "modified": ["<", add_days(now_datetime(), -days)]}, pluck="name"):
			frappe.delete_doc(DOCTYPE, name, ignore_permissions=True, force=True, delete_permanently=True)
