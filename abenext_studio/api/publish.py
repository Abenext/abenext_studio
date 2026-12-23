"""Publish & domains API: status, pre-publish check, publish, rollback, pin, preview links, serving mode."""

import json

import frappe
from frappe import _
from frappe.utils import get_fullname

from abenext_studio.api._util import get_website_name
from abenext_studio.engine import preview_tokens, publish_queue
from abenext_studio.engine import publish as engine
from abenext_studio.engine.public_runtime import live_info
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

ROUTING_OPTIONS = ("Off", "Studio pages", "Studio pages and home page")
PUB_FIELDS = [
	"name", "seq", "status", "note", "published_by", "started_at", "finished_at", "went_live_at", "route_count",
	"size_bytes", "pinned", "error", "base_publication", "validation_report",
]  # fmt: skip


def _summary(row) -> dict:
	report = json.loads(row.validation_report) if row.get("validation_report") else None
	return {
		"name": row.name,
		"seq": row.seq,
		"status": row.status,
		"note": row.note,
		"published_by": row.published_by,
		"published_by_name": get_fullname(row.published_by) if row.published_by else None,
		"started_at": str(row.started_at) if row.started_at else None,
		"went_live_at": str(row.went_live_at) if row.went_live_at else None,
		"route_count": row.route_count or 0,
		"size_bytes": row.size_bytes or 0,
		"pinned": bool(row.pinned),
		"error": row.error,
		"errors": len(report["errors"]) if report else None,
		"warnings": len(report["warnings"]) if report else None,
		"can_rollback": row.status == "Superseded",
	}


def _pending_changes(website: str) -> list[dict]:
	"""Drafts saved since they were last published (or never published)."""
	changes = []
	for doctype, label, filters in (
		("Studio Page", "title", {"website": website, "status": "Included"}),
		("Studio Theme", "theme_name", {"website": website}),
		("Studio Menu", "menu_name", {"website": website}),
		("Studio Block", "title", {"website": website}),
	):
		for r in frappe.get_all(
			doctype, filters=filters, fields=["name", label, "draft_rev", "published_rev"]
		):
			if (r.draft_rev or 0) != (r.published_rev or 0):
				changes.append({"doctype": doctype, "name": r.name, "label": r.get(label)})
	w = frappe.db.get_value(
		"Studio Website",
		website,
		["draft_rev", "published_rev", "website_name", "live_publication"],
		as_dict=True,
	)
	revs = {}
	if w.live_publication:
		# pages in the live publication that are no longer included would disappear on the next publish
		revs = json.loads(
			frappe.db.get_value("Studio Publication", w.live_publication, "captured_revs") or "{}"
		)
		included = set(
			frappe.get_all("Studio Page", filters={"website": website, "status": "Included"}, pluck="name")
		)
		for key in revs:
			doctype, _sep, name = key.partition(":")
			if doctype == "Studio Page" and name not in included:
				title = frappe.db.get_value("Studio Page", name, "title") or name
				changes.append(
					{"doctype": doctype, "name": name, "label": _("{0} (will be removed)").format(title)}
				)
	if (w.draft_rev or 0) != (w.published_rev or 0):
		changes.append({"doctype": "Studio Website", "name": website, "label": _("Website details")})
	changes += _pending_redirects(website, revs)
	changes += _pending_erp(w.live_publication)
	changes += _pending_content(website, revs if w.live_publication else {})
	return changes


def _pending_erp(live: str | None) -> list[dict]:
	"""What the website may show from ERPNext, compared with what the live publication may show."""
	from abenext_studio.engine import content, erp_products

	ct = content.get(erp_products.KEY)
	if not live or not ct:
		return []
	now = erp_products.definition(frappe.get_all(ct["doctype"], filters={"studio_status": "Approved"}, pluck="name"))
	try:
		was = engine.read_manifest(frappe.get_doc("Studio Publication", live)).get("erp")
	except Exception:
		return []
	if now == was:
		return []
	return [{"doctype": erp_products.SETTINGS, "name": erp_products.SETTINGS, "label": _("Prices and stock from ERPNext")}]


def _pending_redirects(website: str, live_revs: dict) -> list[dict]:
	"""Redirects that differ from the live publication, compared with what it captured (so also after a rollback)."""
	from abenext_studio.engine.redirects import active_rows

	changes, active = [], set()
	for r in active_rows(website):
		key = f"Studio Redirect:{r.name}"
		active.add(key)
		if live_revs.get(key) != (r.draft_rev or 0):
			changes.append(
				{"doctype": "Studio Redirect", "name": r.name, "label": _("Redirect from {0}").format(r.from_path)}
			)
	for key in live_revs:
		if key.startswith("Studio Redirect:") and key not in active:
			name = key.partition(":")[2]
			source = frappe.db.get_value("Studio Redirect", name, "from_path")
			label = _("Redirect from {0} (will be removed)").format(source) if source else _("A deleted redirect (will be removed)")
			changes.append({"doctype": "Studio Redirect", "name": name, "label": label})
	return changes


def _pending_content(website: str, live_revs: dict) -> list[dict]:
	"""Collection records and media library images that differ from the live publication."""
	from abenext_studio.engine import content as collections

	changes = []
	for ct in collections.installed():
		for r in frappe.get_all(
			ct["doctype"],
			filters={"studio_status": "Approved"},
			fields=["name", "title", "draft_rev", "published_rev"],
		):
			if (r.draft_rev or 0) != (r.published_rev or 0):
				changes.append(
					{"doctype": ct["doctype"], "name": r.name, "label": f"{ct['label']}: {r.title}"}
				)
	for key, rev in live_revs.items():
		doctype, _sep, name = key.partition(":")
		if collections.is_known_doctype(doctype):
			row = frappe.db.get_value(doctype, name, ["title", "studio_status"], as_dict=True)
			if not row or row.studio_status != "Approved":
				label = (row.title if row else name) + " " + _("(will be removed)")
				changes.append({"doctype": doctype, "name": name, "label": label})
		elif doctype == "Studio Asset":
			row = frappe.db.get_value("Studio Asset", name, ["title", "draft_rev"], as_dict=True)
			if row and (row.draft_rev or 0) != rev:
				changes.append({"doctype": doctype, "name": name, "label": _("Image: {0}").format(row.title)})
	return changes


@frappe.whitelist(methods=["GET"])
def get_status() -> dict:
	require_capability("open_studio")
	website = get_website_name()
	publish_queue.settle(website)
	w = frappe.db.get_value(
		"Studio Website",
		website,
		["live_publication", "live_seq", "public_routing", "website_name", "primary_domain"],
		as_dict=True,
	)
	pubs = frappe.get_all(
		"Studio Publication", filters={"website": website}, fields=PUB_FIELDS, order_by="seq desc", limit=30
	)
	live = next((p for p in pubs if p.name == w.live_publication), None)
	if w.live_publication and not live:
		live = frappe.db.get_value("Studio Publication", w.live_publication, PUB_FIELDS, as_dict=True)
	info = live_info()
	routes = sorted((info.get("routes") or {}).keys()) if not info.get("none") else []
	logs = frappe.get_all(
		"Studio Publish Log",
		filters={"website": website},
		fields=["action", "result", "publication", "user", "message", "creation"],
		order_by="creation desc",
		limit=10,
	)
	return {
		"website": website,
		"website_name": w.website_name,
		"live": _summary(live) if live else None,
		"running": _running(website),
		"routing": w.public_routing or "Studio pages",
		"domain": (w.primary_domain or frappe.local.site).strip().lower(),
		"routing_options": ROUTING_OPTIONS,
		"public_routes": routes,
		"pending": _pending_changes(website),
		"publications": [_summary(p) for p in pubs],
		"log": [
			{**entry, "creation": str(entry.creation), "user_name": get_fullname(entry.user)}
			for entry in logs
		],
		"can_publish": has_capability("publish"),
		"can_administer": has_capability("administer"),
		"analytics": _analytics_state(website, live),
		"robots": _robots_state(website, info),
	}


def _robots_state(website: str, info: dict) -> dict:
	"""Whether the website has its own robots.txt text, whether it's live, and whether another app answers instead."""
	from abenext_studio.engine import seo

	text = frappe.db.get_value("Studio Website", website, "robots_txt") or ""
	return {
		"custom": bool(text),
		"live_custom": bool(info.get("robots_txt")),
		"is_live": text == (info.get("robots_txt") or ""),
		"other_app": seo.other_owner("robots.txt"),
	}


def _analytics_state(website: str, live) -> dict:
	"""Draft analytics setting and what the live publication actually sends (C6, R46)."""
	from abenext_studio.engine import analytics

	doc = frappe.get_doc("Studio Website", website)
	state = analytics.describe(analytics.settings_of(doc))
	state["live_provider"] = None
	state["live_unasked"] = False
	if live:
		try:
			manifest = engine.read_manifest(frappe.get_doc("Studio Publication", live.name))
			state["live_provider"] = manifest.get("analytics", analytics.NONE)
			# Published before the cookie banner existed: that publication loads the provider for everyone.
			state["live_unasked"] = state["live_provider"] in analytics.NEEDS_CONSENT and not manifest.get(
				"analytics_consent"
			)
		except Exception:
			state["live_provider"] = None
	return state


@frappe.whitelist(methods=["POST"])
def check() -> dict:
	"""Run the pre-publish checks on the current drafts without publishing anything."""
	require_capability("open_studio")
	return engine.validate_snapshot(engine.capture(get_website_name()))


def _readable(fn, *args, **kwargs):
	"""Run an engine call and make sure a refusal reaches the shell as a plain message."""
	try:
		return fn(*args, **kwargs)
	except (engine.PublishValidationError, engine.PublishError, engine.PublicationIntegrityError) as e:
		if not frappe.message_log:
			frappe.throw(str(e), type(e), title=_("Not published"))
		raise


def _running(website: str) -> dict | None:
	"""The publication being made right now, for the progress bar."""
	row = frappe.get_all(
		"Studio Publication",
		filters={"website": website, "status": ["in", publish_queue.RUNNING]},
		fields=["name", "seq", "status", "published_by"],
		order_by="seq desc",
		limit=1,
	)
	if not row:
		return None
	return {**row[0], "by": get_fullname(row[0].published_by), **publish_queue.progress(row[0].name)}


@frappe.whitelist(methods=["GET"])
def get_progress(publication: str) -> dict:
	"""How far a publication is, and once it's finished what came of it."""
	require_capability("open_studio")
	website = get_website_name()
	publish_queue.settle(website)
	row = frappe.db.get_value("Studio Publication", {"name": publication, "website": website}, PUB_FIELDS, as_dict=True)
	if not row:
		raise frappe.DoesNotExistError
	out = _summary(row)
	if row.status in publish_queue.RUNNING:
		return {**out, "running": True, **publish_queue.progress(publication)}
	report = json.loads(row.validation_report) if row.status == "Failed" and row.validation_report else None
	return {**out, "running": row.status == "Ready", "report": report if report and not report["ok"] else None}


@frappe.whitelist(methods=["POST"])
def stop(publication: str) -> dict:
	"""Stop a publication that hasn't gone live yet."""
	require_capability("publish")
	publish_queue.stop(get_website_name(), publication)
	return get_progress(publication)


@frappe.whitelist(methods=["POST"])
@licensed
def publish(note: str | None = None) -> dict:
	"""Publish the drafts. A large website comes back with the status "Queued"; follow it with get_progress."""
	require_capability("publish")
	name = _readable(publish_queue.publish, get_website_name(), note=(note or "").strip() or None)
	row = frappe.db.get_value("Studio Publication", name, PUB_FIELDS, as_dict=True)
	return _summary(row)


@frappe.whitelist(methods=["POST"])
@licensed
def rollback(publication: str, base_live: str | None = None) -> dict:
	require_capability("publish")
	name = _readable(engine.rollback, get_website_name(), publication, base_live or None)
	return _summary(frappe.db.get_value("Studio Publication", name, PUB_FIELDS, as_dict=True))


@frappe.whitelist(methods=["POST"])
@licensed
def set_pinned(publication: str, pinned: int | bool) -> dict:
	require_capability("publish")
	if frappe.db.get_value("Studio Publication", publication, "website") != get_website_name():
		raise frappe.DoesNotExistError
	engine.set_pinned(publication, bool(int(pinned)))
	frappe.db.commit()
	return _summary(frappe.db.get_value("Studio Publication", publication, PUB_FIELDS, as_dict=True))


@frappe.whitelist(methods=["GET"])
def publication_preview_link(publication: str, route: str = "/") -> dict:
	require_capability("open_studio")
	seq = frappe.db.get_value("Studio Publication", publication, "seq")
	if not seq:
		raise frappe.DoesNotExistError
	token = preview_tokens.make(f"publication:{seq}", None)
	from urllib.parse import quote

	return {
		"url": f"/studio-preview/pub/{seq}?route={quote(route)}&t={token}",
		"expires_in": preview_tokens.ttl_seconds(),
	}


@frappe.whitelist(methods=["POST"])
def set_public_routing(value: str) -> dict:
	"""Choose what the published website serves (Studio Administrator)."""
	require_capability("administer")
	if value not in ROUTING_OPTIONS:
		frappe.throw(_("Choose one of: {0}.").format(", ".join(ROUTING_OPTIONS)))
	website = get_website_name()
	frappe.db.set_value("Studio Website", website, "public_routing", value, update_modified=False)
	engine.invalidate_live_cache()
	return {"routing": value}
