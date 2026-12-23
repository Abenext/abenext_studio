"""Client review: the draft website through a private link, without a login.

  /studio-review/<token>                  the review screen: the website with comments and approval
  /studio-review/<token>/page/<page>      a draft page, with links to the other pages of the review
  /studio-review/<token>/media/<asset>    a picture used on those pages (signed, see `_sign`)
  /studio-review/<token>/font/<sha256>    a file of the website's own fonts (signed too)

The token is the link's name and a signature made with the site's own secret, so it can be shown again to the team
but not guessed, and a copy of the database alone gives nobody access. A link shows only what the next publication
would contain: included pages and approved records. It stops working when it expires or is turned off. Nothing here
can change the website: a client can write comments and approve, no more.
"""

import hashlib
import hmac
import html
import json
import re
import secrets
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import escape_html, get_datetime, now_datetime
from werkzeug.wrappers import Response

from abenext_studio.engine import publish
from abenext_studio.engine.preview_tokens import _key
from abenext_studio.engine.render import _js_json, _read_engine_file, render_page
from abenext_studio.engine.runtime import _headers, _html, _message, _not_found, font_response, media_response

PREFIX = "studio-review"


def _sign(*parts: str) -> str:
	return hmac.new(_key(), "|".join(("client-review", *parts)).encode(), hashlib.sha256).hexdigest()[:40]


def token_for(name: str) -> str:
	return f"{name}-{_sign(name)}"


def path_for(name: str) -> str:
	return f"/{PREFIX}/{token_for(name)}"


def open_link(token: str | None):
	"""The review link for a token, or None. The caller decides what an expired or closed link shows."""
	name, _sep, signature = (token or "").partition("-")
	if not name or not hmac.compare_digest(signature.encode(), _sign(name).encode()):
		return None
	if not frappe.db.exists("Studio Review Link", name):
		return None
	return frappe.get_doc("Studio Review Link", name)


def is_open(link) -> bool:
	return not link.disabled and get_datetime(link.expires_at) > now_datetime()


# ---------------------------------------------------------------- what is being reviewed


def pages(website: str) -> list[dict]:
	"""Pages a client can open from the list, home page first."""
	home = frappe.db.get_value("Studio Website", website, "home_page")
	rows = frappe.get_all(
		"Studio Page",
		filters={"website": website, "status": "Included", "page_type": ["!=", "Collection detail"]},
		fields=["name", "title", "route"],
		order_by="route asc",
	)
	return sorted(rows, key=lambda p: p.name != home)


def current_revs(website: str) -> dict:
	"""The draft revision of everything the next publication would contain."""
	return publish.capture(website)["captured_revs"]


def digest(revs: dict) -> str:
	return hashlib.sha256(json.dumps(revs, sort_keys=True).encode()).hexdigest()[:24]


def changes_since(approved: dict, now: dict) -> int:
	return sum(1 for k in set(approved) | set(now) if approved.get(k) != now.get(k))


def comments(link: str) -> list[dict]:
	rows = frappe.get_all(
		"Studio Review Comment",
		filters={"review_link": link},
		fields=["name", "author_name", "message", "page", "page_title", "status", "reply", "creation"],
		order_by="creation asc",
	)
	typed = ("author_name", "message", "reply")
	return [{**r, **{f: html.unescape(r[f] or "") for f in typed}, "creation": str(r.creation)[:16]} for r in rows]


# ---------------------------------------------------------------- serving


class StudioReviewRenderer:
	def __init__(self, path=None, http_status_code=None):
		self.path = (path or "").strip("/ ")

	def can_render(self) -> bool:
		return self.path == PREFIX or self.path.startswith(PREFIX + "/")

	def render(self) -> Response:
		parts = self.path.split("/")
		link = open_link(parts[1]) if len(parts) in (2, 4) else None
		if not link:
			return _not_found()
		if not is_open(link):
			return _message(
				410, _("This review link has ended"), _("Ask the person who sent it to you for a new one.")
			)
		if len(parts) == 2:
			return self.screen(link)
		kind, name = parts[2], parts[3]
		if kind == "page":
			return self.page(link, name)
		if kind == "media":
			return self.media(link, name)
		if kind == "font":
			given = str(frappe.form_dict.get("s") or "")
			allowed = hmac.compare_digest(given.encode(), _sign(link.name, "font", name).encode())
			return font_response(name) if allowed else _not_found()
		return _not_found()

	def screen(self, link) -> Response:
		if frappe.session.user == "Guest":  # the team opening its own link doesn't count
			frappe.db.sql(
				"update `tabStudio Review Link` set opened_count = coalesce(opened_count, 0) + 1, last_opened = %s where name = %s",
				(now_datetime(), link.name),
			)
			frappe.db.commit()
		name = frappe.db.get_value("Studio Website", link.website, "website_name")
		base = path_for(link.name)
		revs = current_revs(link.website)
		approved = json.loads(link.approved_revs or "{}")
		data = {
			"token": token_for(link.name),
			"base": base,
			"pages": [{"name": p.name, "title": p.title, "route": p.route} for p in pages(link.website)],
			"digest": digest(revs),
			"comments": comments(link.name),
			"approved": {
				"by": link.approved_by_name,
				"at": str(link.approved_at)[:16],
				"same": digest(approved) == digest(revs),
			}
			if link.approved_at
			else None,
		}
		nonce = secrets.token_urlsafe(18)
		values = {
			"nonce": nonce,
			"name": escape_html(name),
			"until": frappe.utils.format_date(link.expires_at, "d MMMM yyyy"),
			"css": _read_engine_file("runtime", "review.css"),
			"data": _js_json(data),
			"js": _read_engine_file("runtime", "review.js"),
		}
		# in one go, so text written by a client can never be taken for one of these names
		document = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], _read_engine_file("runtime", "review.html"))
		policy = (
			f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; "
			"frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
		)
		return Response(
			document, status=200, mimetype="text/html", headers=_headers({"Content-Security-Policy": policy})
		)

	def page(self, link, name: str) -> Response:
		page = frappe.db.get_value(
			"Studio Page", {"name": name, "website": link.website, "status": "Included"}, ["name", "page_type"], as_dict=True
		)
		if not page:
			return _not_found()
		base = path_for(link.name)
		included = set(
			frappe.get_all("Studio Page", filters={"website": link.website, "status": "Included"}, pluck="name")
		)

		def page_url(target, record):
			if target not in included:
				return None
			return f"{base}/page/{target}" + (f"?record={quote(record)}" if record else "")

		def image_url(asset, width):
			return f"{base}/media/{asset}?w={int(width)}&s={_sign(link.name, asset)}"

		def font_url(sha):
			return f"{base}/font/{sha}?s={_sign(link.name, 'font', sha)}"

		return _html(
			render_page(
				frappe.get_doc("Studio Page", name),
				record=frappe.form_dict.get("record"),
				page_url=page_url,
				image_url=image_url,
				font_url=font_url,
				approved_only=True,
			)
		)

	def media(self, link, asset: str) -> Response:
		given = str(frappe.form_dict.get("s") or "")
		if not hmac.compare_digest(given.encode(), _sign(link.name, asset).encode()):
			return _not_found()
		return media_response(asset) if frappe.db.exists("Studio Asset", asset) else _not_found()
