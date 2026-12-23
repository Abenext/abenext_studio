"""The start wizard: a template plus someone's answers becomes a draft website (R85).

The answers live in a Studio Onboarding Session until the website exists; a site has one active session, so the
wizard can be closed and continued. `personalise` applies the answers to the template in memory. The live preview
and the installation both use its result, so what someone sees is what they get. Nothing is published.
"""

import copy
import json
import re

import frappe
from frappe import _
from frappe.utils import add_days, now_datetime, validate_email_address, validate_phone_number
from frappe.utils.synchronization import filelock

from abenext_studio.engine import content as collections
from abenext_studio.engine import fonts, language, packages, palette
from abenext_studio.engine.theme import _HEX

DOCTYPE = "Studio Onboarding Session"
PREVIEW = "/studio-preview/start/draft"
STEPS = ("template", "business", "look", "parts", "review")
KEEP_DAYS = 30
SHORT_NAME = 18
# Longest answers, chosen so that they fit where templates show them.
LIMITS = {"name": 60, "tagline": 100, "description": 240, "email": 140, "phone": 30, "whatsapp": 30, "address": 200, "country": 140}


class StartError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- answers


def _text(value, field: str) -> str:
	value = " ".join(str(value or "").split())
	if len(value) > LIMITS[field]:
		raise StartError(_("Use at most {0} characters: “{1}…”").format(LIMITS[field], value[:30]))
	return value


def _business(d: dict) -> dict:
	out = {f: _text(d.get(f), f) for f in LIMITS}
	if out["email"] and not validate_email_address(out["email"]):
		raise StartError(_("{0} isn't an email address.").format(out["email"]))
	for f in ("phone", "whatsapp"):
		if out[f] and not validate_phone_number(out[f]):
			raise StartError(_("{0} isn't a phone number.").format(out[f]))
	if out["country"] and not frappe.db.exists("Country", out["country"]):
		raise StartError(_("Choose a country from the list."))
	out["language"] = d.get("language") or language.DEFAULT
	if out["language"] not in language.LANGUAGES:
		raise StartError(_("Choose a language from the list."))
	return out


def _template(d: dict) -> dict:
	tid = d.get("id") or None
	if tid and not usable(tid):
		raise StartError(_("This template can't be used on this site."))
	return {"id": tid}


def _look(d: dict) -> dict:
	out = {k: d.get(k) or None for k in ("brand", "heading", "body", "logo", "logo_on_dark")}
	if out["brand"] and not _HEX.match(str(out["brand"])):
		raise StartError(_("Enter a colour like #1d4ed8."))
	stacks = {f["stack"] for f in fonts.library()}
	if any(out[k] and out[k] not in stacks for k in ("heading", "body")):
		raise StartError(_("Choose a font from the list."))
	for k in ("logo", "logo_on_dark"):
		if out[k] and frappe.db.get_value("Studio Asset", str(out[k]), "status") != "Ready":
			raise StartError(_("Choose the logo again: the picture isn't available."))
	return out


def _parts(d: dict) -> dict:
	off = d.get("off") or []
	if not isinstance(off, list) or not all(isinstance(k, str) and packages.KEY.match(k) for k in off):
		raise StartError(_("Choose the parts from the list."))
	return {"off": sorted(set(off))}


CLEAN = {"business": _business, "template": _template, "look": _look, "parts": _parts}


def usable(template: str) -> bool:
	if template not in packages.package_dirs():
		return False
	pkg = packages.load(template)
	return pkg["manifest"].get("kind", "template") == "template" and packages.summary(pkg)["installable"]


def unanswered(data: dict) -> list[dict]:
	"""What still has to be filled in before the website can be created."""
	out = []
	if not (data.get("template") or {}).get("id"):
		out.append({"step": "template", "message": _("Choose a template.")})
	business = data.get("business") or {}
	if not business.get("name"):
		out.append({"step": "business", "message": _("Enter the name of the business.")})
	if not business.get("email"):
		out.append({"step": "business", "message": _("Enter the email address visitors can write to.")})
	return out


# ---------------------------------------------------------------- the session


def active():
	name = frappe.db.get_value(DOCTYPE, {"active_key": "active"}, "name")
	return frappe.get_doc(DOCTYPE, name) if name else None


def answers(session) -> dict:
	return json.loads(session.data or "{}") if session else {}


def save(base_rev: int, step: str | None, data: dict | None, go_to: str | None):
	"""Store one step's answers. `base_rev` 0 starts a new session; an outdated one is refused."""
	if go_to and go_to not in STEPS or step and step not in CLEAN:
		raise StartError(_("There is no such step."))
	if frappe.db.get_value("Studio Website", {}, "name"):
		raise StartError(_("This site already has a Studio website."))
	with filelock("studio_start", timeout=30):
		frappe.db.commit()  # nosemgrep: see what the previous holder of the lock saved
		session = active()
		if not session:
			session = frappe.get_doc({"doctype": DOCTYPE, "active_key": "active", "data": "{}", "draft_rev": 0})
		if int(base_rev or 0) != (session.draft_rev or 0):
			error = StartError(_("Someone changed these answers in another window. Load them again to continue."))
			error.http_status_code = 409
			raise error
		stored = answers(session)
		if step:
			stored[step] = CLEAN[step](data or {})
		session.data = json.dumps(stored, sort_keys=True)
		session.draft_rev = (session.draft_rev or 0) + 1
		if go_to:
			session.current_step = go_to
		session.save(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep: before the lock is released
	return session


def start_over():
	"""Forget the answers, and the pictures uploaded for them."""
	with filelock("studio_start", timeout=30):
		session = active()
		if session:
			_close(session, "Abandoned")
			frappe.db.commit()  # nosemgrep: before the lock is released


def _close(session, status: str, website: str | None = None):
	look = answers(session).get("look") or {}
	session.update({"status": status, "active_key": None, "website": website, "data": "{}"})
	session.save(ignore_permissions=True)
	for asset in filter(None, (look.get("logo"), look.get("logo_on_dark"))):
		if not frappe.db.exists("Studio Asset", asset):
			continue
		if website:
			frappe.db.set_value("Studio Asset", asset, "website", website, update_modified=False)
		elif not frappe.db.get_value("Studio Asset", asset, "website"):
			frappe.delete_doc("Studio Asset", asset, ignore_permissions=True, force=True, delete_permanently=True)


def create() -> dict:
	"""Create the draft website. Safe to repeat: a second call returns the website the first one made."""
	with filelock("studio_start", timeout=120):
		frappe.db.commit()  # nosemgrep: see what the previous holder of the lock saved
		session = active()
		if not session:
			website = frappe.db.get_value("Studio Website", {}, "name")
			if website and frappe.db.exists(DOCTYPE, {"website": website, "status": "Completed"}):
				return _made(website, False)
			raise StartError(_("There are no answers to create a website from."))
		data = answers(session)
		problems = unanswered(data)
		if problems:
			raise StartError(" ".join(p["message"] for p in problems))
		if not usable(data["template"]["id"]):
			raise StartError(_("This template can't be used on this site."))
		pkg = personalise(packages.load(data["template"]["id"]), data)
		try:
			result = packages.create_from(pkg, f"start:{session.name}")
		except Exception as e:
			frappe.db.rollback()
			session.reload()
			session.update({"status": "Failed", "last_error": str(e)[:500], "attempts": (session.attempts or 0) + 1})
			session.save(ignore_permissions=True)
			frappe.db.commit()  # nosemgrep: the failure must be kept although the request fails
			raise
		_close(session, "Completed", result["website"])
		frappe.db.commit()  # nosemgrep: before the lock is released
		return _made(result["website"], result["created"])


def _made(website: str, created: bool) -> dict:
	row = frappe.db.get_value("Studio Website", website, ["website_name", "home_page"], as_dict=True)
	return {"website": website, "created": created, **row}


def purge():
	"""Daily: forget setups nobody touched for a month."""
	old = add_days(now_datetime(), -KEEP_DAYS)
	for name in frappe.get_all(DOCTYPE, filters={"modified": ["<", old]}, pluck="name"):
		session = frappe.get_doc(DOCTYPE, name)
		if session.active_key:
			_close(session, "Abandoned")
		frappe.delete_doc(DOCTYPE, name, ignore_permissions=True, force=True, delete_permanently=True)


# ---------------------------------------------------------------- applying the answers


def current_package() -> dict | None:
	data = answers(active())
	tid = (data.get("template") or {}).get("id")
	if not tid or tid not in packages.package_dirs():
		return None
	return personalise(packages.load(tid), data)


def tokens(pkg: dict, look: dict) -> dict:
	"""The template's theme with the chosen colour and fonts."""
	theme = copy.deepcopy(pkg["theme"])
	if look.get("brand"):
		theme["colors"] = palette.derive(look["brand"], packages.theme_tokens(pkg)["colors"]["ink"])
	families = {role: look[role] for role in ("heading", "body") if look.get(role)}
	if families:
		theme.setdefault("type", {}).setdefault("families", {}).update(families)
	return theme


def personalise(pkg: dict, data: dict) -> dict:
	"""A copy of the package with the business, look and chosen parts of `data` in it."""
	pkg = {**pkg, **{k: copy.deepcopy(pkg[k]) for k in ("manifest", "website", "menus", "pages", "content")}}
	look = data.get("look") or {}
	pkg["theme"] = tokens(pkg, look)
	_leave_out(pkg, set((data.get("parts") or {}).get("off") or []))
	business = data.get("business") or {}
	if business.get("name"):
		_put_business(pkg, business)
	images = {"organization_logo": look.get("logo"), "logo_on_dark": look.get("logo_on_dark")}
	pkg["details"] = {
		**{k: v for k, v in images.items() if v and frappe.db.exists("Studio Asset", v)},
		**{k: business[k] for k in ("country", "language") if business.get(k)},
	}
	return pkg


def _short(name: str) -> str:
	"""The name, or as many of its words as fit in a small label."""
	if len(name) <= SHORT_NAME:
		return name
	return name[: SHORT_NAME + 1].rsplit(" ", 1)[0][:SHORT_NAME].rstrip(" &,.-–")


def _put_business(pkg: dict, b: dict):
	was = pkg["website"]
	sample = pkg["manifest"].get("sample") or {}
	pkg["website"] = {
		"website_name": b["name"],
		"company_name": b["name"],
		"tagline": b.get("tagline") or "",
		"contact_email": b.get("email") or "",
		"contact_phone": b.get("phone") or "",
		"whatsapp": b.get("whatsapp") or "",
		"address": b.get("address") or "",
		"social_links": [],
	}
	for claim in sample.pop("claims", []):  # invented figures would read as this business's own
		page, section, prop = claim.split(":")
		for s in (pkg["pages"].get(page) or {}).get("sections") or []:
			if s["key"] == section:
				s["props"].pop(prop, None)
	for page in pkg["pages"].values():
		if was.get("tagline") and was["tagline"] in (page.get("seo_title") or ""):
			page["seo_title"] = f"{b['name']} · {b['tagline']}" if b.get("tagline") else None
	if b.get("description"):
		pkg["pages"]["home"]["seo_description"] = b["description"]
	names = {was.get("website_name"): b["name"], was.get("company_name"): b["name"], sample.get("short_name"): _short(b["name"])}
	names = {k: v for k, v in names.items() if k}
	placeholders = sample.get("placeholders") or {}
	pattern = re.compile("|".join(re.escape(k) for k in sorted(names, key=len, reverse=True))) if names else None

	def put(value):
		if isinstance(value, dict):
			return {k: put(v) for k, v in value.items()}
		if isinstance(value, list):
			return [put(v) for v in value]
		if not isinstance(value, str):
			return value
		if b.get("description") and value == sample.get("description"):
			return b["description"]
		if value in placeholders:
			return placeholders[value]
		if not pattern:
			return value
		rich = "</" in value  # the package's own HTML: the name must stay text in it
		return pattern.sub(lambda m: frappe.utils.escape_html(names[m.group()]) if rich else names[m.group()], value)

	pkg["pages"], pkg["content"] = put(pkg["pages"]), put(pkg["content"])


def _leave_out(pkg: dict, off: set):
	"""Remove the parts someone doesn't want, with every menu item and button that led to them."""
	m = pkg["manifest"]
	gone_pages, gone_sections, gone_types = set(), set(), set()
	for part in m.get("parts") or []:
		if part["key"] in off:
			gone_pages |= set(part.get("pages") or [])
			gone_sections |= set(part.get("sections") or [])
			gone_types |= set(part.get("content_types") or [])
	if not (gone_pages or gone_sections or gone_types):
		return
	gone_anchors = {}
	for key, page in pkg["pages"].items():
		gone_anchors[key] = {s["anchor"] for s in page["sections"] if f"{key}:{s['key']}" in gone_sections and s.get("anchor")}
		page["sections"] = [s for s in page["sections"] if f"{key}:{s['key']}" not in gone_sections]
	pkg["pages"] = {k: p for k, p in pkg["pages"].items() if k not in gone_pages}
	m["pages"] = list(pkg["pages"])
	m["requires"]["content_types"] = [t for t in m["requires"].get("content_types") or [] if t not in gone_types]
	pkg["content"] = {k: v for k, v in pkg["content"].items() if k not in gone_types}
	m["parts"] = [p for p in m["parts"] if p["key"] not in off]

	def dead(target, here: str) -> bool:
		if not isinstance(target, dict):
			return False
		page = str(target.get("page") or "")[1:] or here
		return page in gone_pages or target.get("anchor") in gone_anchors.get(page, ())

	def prune(value, here):
		if isinstance(value, list):
			return [prune(v, here) for v in value if not (isinstance(v, dict) and dead(v.get("target"), here))]
		if not isinstance(value, dict):
			return value
		out = {}
		for k, v in value.items():
			if isinstance(v, dict) and (dead(v.get("target"), here) or (v.get("type") in ("page", "anchor") and dead(v, here))):
				continue
			out[k] = prune(v, here)
		return out

	for key, page in pkg["pages"].items():
		for s in page["sections"]:
			s["props"] = prune(s.get("props") or {}, key)

	def items(rows):
		out = []
		for it in rows:
			had = bool(it.get("children"))
			if had:
				it = {**it, "children": items(it["children"])}
			if dead(it, "home") or (had and not it["children"]):
				continue
			out.append(it)
		return out

	pkg["menus"] = {location: items(rows) for location, rows in pkg["menus"].items()}
	_unlink_records(pkg, gone_types)


def _unlink_records(pkg: dict, gone_types: set):
	standard = collections.standard_definitions()
	for key, records in pkg["content"].items():
		definition = standard.get(key) or collections.get(key) or {"fields": []}
		links = [f["fieldname"] for f in definition["fields"] if f["fieldtype"] == "Link" and f.get("options") in gone_types]
		for r in records:
			for f in links:
				(r.get("values") or {}).pop(f, None)
