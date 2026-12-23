"""Who is editing what right now (R91).

Every open editing screen tells the server every few seconds where it is. That lives only in Redis and is forgotten
after TTL seconds, so a closed laptop doesn't block anyone. It's a courtesy: what keeps two people from
overwriting each other is still the revision check of every save (engine/revisions.py).

A place is "page:<name>", "menu:<name>", "branding:<website>" or "record:<collection>:<name>".
"""

import json
import re
import time

import frappe
from frappe.utils import get_fullname

TTL = 40  # seconds; screens report every 5 to 15
MAX_ENTRIES = 300
_TAB = re.compile(r"^[a-z0-9]{8,32}$")
_SPOT = re.compile(r"^[\w\-]{1,40}$")


def _key() -> bytes:
	return frappe.cache.make_key("studio:presence")


def _entries() -> dict:
	"""{field: entry} of everyone still there. Old entries are removed on the way."""
	raw = frappe.cache.execute_command("HGETALL", _key()) or {}
	if isinstance(raw, list):
		raw = dict(zip(raw[::2], raw[1::2], strict=False))
	out, gone, now = {}, [], time.time()
	for field, value in raw.items():
		try:
			entry = json.loads(value)
		except ValueError:
			entry = {}
		if now - (entry.get("at") or 0) > TTL:
			gone.append(field)
		else:
			out[field.decode() if isinstance(field, bytes) else field] = entry
	if gone:
		frappe.cache.execute_command("HDEL", _key(), *gone)
	return out


def resolve(place: str) -> tuple[str, str] | None:
	"""(doctype, name) of a place, or None."""
	kind, _sep, name = (place or "").partition(":")
	doctype = {"page": "Studio Page", "menu": "Studio Menu", "branding": "Studio Website"}.get(kind)
	if kind == "record":
		from abenext_studio.engine import content

		key, _sep, name = name.partition(":")
		doctype = next((c["doctype"] for c in content.installed() if c["key"] == key), None)
	return (doctype, name) if doctype and name and frappe.db.exists(doctype, name) else None


def revision(doctype: str, name: str) -> dict:
	"""The newest saved version of what's being edited, and who saved it."""
	row = frappe.db.get_value(doctype, name, ["draft_rev", "modified_by"], as_dict=True)
	rev, by = int(row.draft_rev or 0), row.modified_by
	out = {"blocks": {}}
	if doctype == "Studio Website":  # Branding saves the website and its theme
		theme = frappe.db.get_value(doctype, name, "theme")
		more = frappe.db.get_value("Studio Theme", theme, ["draft_rev", "modified_by", "modified"], as_dict=True)
		if more:
			rev += int(more.draft_rev or 0)
			if more.modified > frappe.db.get_value(doctype, name, "modified"):
				by = more.modified_by
	if doctype == "Studio Page":
		out["blocks"] = {
			b.name: {"rev": int(b.draft_rev or 0), "by": get_fullname(b.modified_by)}
			for b in frappe.get_all("Studio Block", fields=["name", "draft_rev", "modified_by"])
		}
	return {**out, "rev": rev, "by": get_fullname(by), "by_me": by == frappe.session.user}


def report(place: str, tab: str, spot: str | None = None, block: str | None = None) -> None:
	if not _TAB.match(tab or ""):
		return
	field = f"{frappe.session.user}|{tab}"
	entries = _entries()
	if field not in entries and len(entries) >= MAX_ENTRIES:
		return
	entry = {
		"user": frappe.session.user, "place": place, "at": time.time(),
		"spot": spot if _SPOT.match(spot or "") else None,
		"block": block if _SPOT.match(block or "") else None,
	}  # fmt: skip
	frappe.cache.execute_command("HSET", _key(), field, json.dumps(entry))
	frappe.cache.execute_command("EXPIRE", _key(), TTL * 4)


def leave(tab: str) -> None:
	if _TAB.match(tab or ""):
		frappe.cache.execute_command("HDEL", _key(), f"{frappe.session.user}|{tab}")


def others(place: str, tab: str) -> list[dict]:
	"""People at this place, and people changing a shared header or footer from another page."""
	mine, out = f"{frappe.session.user}|{tab}", []
	for field, e in sorted(_entries().items()):
		if field == mine or (e["place"] != place and not e.get("block")):
			continue
		out.append(
			{
				"name": get_fullname(e["user"]),
				"me": e["user"] == frappe.session.user,
				"here": e["place"] == place,
				"spot": e.get("spot") if e["place"] == place else None,
				"block": e.get("block"),
			}
		)
	return out


def pages() -> dict:
	"""{page: [names]} of people in the visual editor, for the page list."""
	out: dict = {}
	for _field, e in sorted(_entries().items()):
		kind, _sep, name = e["place"].partition(":")
		who = get_fullname(e["user"])
		if kind == "page" and e["user"] != frappe.session.user and who not in out.setdefault(name, []):
			out[name].append(who)
	return {k: v for k, v in out.items() if v}
