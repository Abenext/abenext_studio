"""Client review API. The first half is for the team, in Studio; the second for a client with a review link and no
login (each call checks the link again, and visitors can only add comments and approve)."""

import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_days, get_fullname, now_datetime

from abenext_studio.api._util import get_website_name
from abenext_studio.engine import review
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

DAYS = (3, 7, 14, 30, 90)
MAX_LABEL, MAX_NAME, MAX_MESSAGE = 80, 80, 2000
MAX_COMMENTS = 300  # per link


def open_count() -> int:
	if not frappe.db.table_exists("Studio Review Comment"):  # code updated, `upgrade.run` not run yet
		return 0
	return frappe.db.count("Studio Review Comment", {"status": "Open"})


# ---------------------------------------------------------------- the team


def _link_payload(row, now_revs: dict, share: bool) -> dict:
	approved = json.loads(row.approved_revs or "{}")
	return {
		"name": row.name,
		"label": row.label,
		"url": frappe.utils.get_url(review.path_for(row.name)) if share and review.is_open(row) else None,
		"open": review.is_open(row),
		"disabled": bool(row.disabled),
		"expires_at": str(row.expires_at),
		"created_by_name": get_fullname(row.owner),
		"opened_count": row.opened_count or 0,
		"last_opened": str(row.last_opened) if row.last_opened else None,
		"approved_by_name": row.approved_by_name,
		"approved_at": str(row.approved_at) if row.approved_at else None,
		"changes_since": review.changes_since(approved, now_revs) if row.approved_at else None,
		"comments": review.comments(row.name),
	}


@frappe.whitelist(methods=["GET"])
def list_reviews() -> dict:
	require_capability("manage_reviews")
	website = get_website_name(required=False)
	share = has_capability("share_drafts")
	out = {"links": [], "days": DAYS, "can_share": share, "pages": 0, "open": open_count()}
	if not website:
		return out
	rows = frappe.get_all(
		"Studio Review Link", filters={"website": website}, fields=["*"], order_by="creation desc", limit=50
	)
	revs = review.current_revs(website) if any(r.approved_at for r in rows) else {}
	return {**out, "pages": len(review.pages(website)), "links": [_link_payload(r, revs, share) for r in rows]}


def _expiry(days) -> object:
	if int(days) not in DAYS:
		frappe.throw(_("Choose one of: {0} days.").format(", ".join(map(str, DAYS))))
	return add_days(now_datetime(), int(days))


@frappe.whitelist(methods=["POST"])
@licensed
def create_link(label: str, days: int = 14) -> dict:
	require_capability("share_drafts")
	label = (label or "").strip()
	if not label or len(label) > MAX_LABEL:
		frappe.throw(_("Say who the link is for, in at most {0} characters.").format(MAX_LABEL))
	website = get_website_name()
	if not review.pages(website):
		frappe.throw(_("Include at least one page in the website first. Clients see only those pages."))
	frappe.get_doc(
		{"doctype": "Studio Review Link", "label": label, "website": website, "expires_at": _expiry(days)}
	).insert(ignore_permissions=True)
	return list_reviews()


def _own_link(name: str):
	if frappe.db.get_value("Studio Review Link", name, "website") != get_website_name():
		raise frappe.DoesNotExistError(_("That review link no longer exists."))
	return frappe.get_doc("Studio Review Link", name)


@frappe.whitelist(methods=["POST"])
@licensed
def extend_link(name: str, days: int = 14) -> dict:
	"""Make the same link work for this many days from now, also when it had ended."""
	require_capability("share_drafts")
	link = _own_link(name)
	link.expires_at, link.disabled = _expiry(days), 0
	link.save(ignore_permissions=True)
	return list_reviews()


@frappe.whitelist(methods=["POST"])
def turn_off_link(name: str) -> dict:
	require_capability("share_drafts")
	link = _own_link(name)
	link.disabled = 1
	link.save(ignore_permissions=True)
	return list_reviews()


@frappe.whitelist(methods=["POST"])
def answer_comment(name: str, status: str | None = None, reply: str | None = None) -> dict:
	"""Mark a comment done (or open again), or write a reply the client sees."""
	require_capability("manage_reviews")
	if not frappe.db.exists("Studio Review Comment", name):
		raise frappe.DoesNotExistError(_("That comment no longer exists."))
	doc = frappe.get_doc("Studio Review Comment", name)
	doc.check_permission("write")
	_own_link(doc.review_link)
	if status is not None:
		if status not in ("Open", "Done"):
			frappe.throw(_("Choose Open or Done."))
		doc.status = status
	if reply is not None:
		reply = reply.strip()
		if len(reply) > MAX_MESSAGE:
			frappe.throw(_("A reply can have at most {0} characters.").format(MAX_MESSAGE))
		doc.reply = reply or None
	doc.save()
	return list_reviews()


# ---------------------------------------------------------------- the client


def _client_link(token: str):
	link = review.open_link(token)
	if not link or not review.is_open(link):
		frappe.throw(_("This review link has ended. Ask for a new one."), frappe.PermissionError)
	return link


def _text(value, limit: int, missing: str, too_long: str) -> str:
	value = (value or "").strip()
	if not value:
		frappe.throw(missing)
	if len(value) > limit:
		frappe.throw(too_long.format(limit))
	return value


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
def add_comment(token: str, name: str, message: str, page: str | None = None) -> dict:
	link = _client_link(token)
	name = _text(name, MAX_NAME, _("Enter your name."), _("Use at most {0} characters for your name."))
	message = _text(message, MAX_MESSAGE, _("Write a comment first."), _("A comment can have at most {0} characters."))
	if frappe.db.count("Studio Review Comment", {"review_link": link.name}) >= MAX_COMMENTS:
		frappe.throw(_("This link has reached its limit of comments. Please contact the person who sent it."))
	shown = next((p for p in review.pages(link.website) if p.name == page), None)
	frappe.get_doc(
		{
			"doctype": "Studio Review Comment",
			"review_link": link.name,
			"author_name": name,
			"message": message,
			"page": shown.name if shown else None,
			"page_title": shown.title if shown else None,
			"status": "Open",
		}
	).insert(ignore_permissions=True)
	_tell(link, _("{0} commented on the draft website").format(name), message)
	return {"comments": review.comments(link.name)}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def approve(token: str, name: str, digest: str) -> dict:
	"""Record that the client approves the drafts exactly as they saw them."""
	link = _client_link(token)
	name = _text(name, MAX_NAME, _("Enter your name."), _("Use at most {0} characters for your name."))
	revs = review.current_revs(link.website)
	if digest != review.digest(revs):
		frappe.throw(_("The website changed since you opened it. Load the page again, have a look and then approve."))
	link.approved_by_name, link.approved_at, link.approved_revs = name, now_datetime(), json.dumps(revs)
	link.save(ignore_permissions=True)
	_tell(link, _("{0} approved the draft website").format(name), _("You can publish it now."))
	return {"approved": {"by": name, "at": str(link.approved_at)[:16], "same": True}}


def _tell(link, subject: str, text: str) -> None:
	"""Email the person who made the link. Never fails the client's own action."""
	email = frappe.db.get_value("User", {"name": link.owner, "enabled": 1}, "email")
	if not email or link.owner == "Administrator":
		return
	try:
		frappe.sendmail(
			recipients=[email],
			subject=subject[:140],
			message="<p style='white-space:pre-line'>{0}</p><p><a href='{1}'>{2}</a></p>".format(
				frappe.utils.escape_html(text), frappe.utils.get_url("/studio/reviews"), _("Open Client review")
			),
			reference_doctype="Studio Review Link",
			reference_name=link.name,
			add_unsubscribe_link=0,
			delayed=True,
		)
	except Exception:
		frappe.log_error(title="Studio client review: email failed")
