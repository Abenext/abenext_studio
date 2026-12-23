"""Texts on a website that are still the template's (R92).

Sample records stop a publication by themselves (engine/publish.py). Texts in page sections can't: "Tell us what you
need" may be exactly right for a business. So they're pointed out before publishing, once each. What the start wizard
wrote where a value was missing ("Add your size") does stop it, since no visitor should read that.
"""

import json
import re

import frappe

MIN_WORDS = 4
_TAG = re.compile(r"<[^>]+>")


def _plain(text: str) -> str:
	return " ".join(_TAG.sub(" ", text).split())


def _texts(value):
	if isinstance(value, dict):
		for v in value.values():
			yield from _texts(v)
	elif isinstance(value, list):
		for v in value:
			yield from _texts(v)
	elif isinstance(value, str):
		yield value


def template_of(website: str) -> dict | None:
	"""The template this website was made from, if it's still installed. Packages with real content don't count."""
	from abenext_studio.engine import packages

	pid = frappe.db.get_value(
		"Studio Template Installation", {"website": website, "status": "Installed"}, "template_id", order_by="creation desc"
	)
	try:
		pkg = packages.load(pid) if pid else None
	except (packages.PackageError, ValueError):
		return None
	return pkg if pkg and pkg["manifest"].get("kind") != "site" else None


def find(snap: dict) -> tuple[list, list]:
	"""(errors, warnings) as (page or None, section or None, message)."""
	pkg = template_of(snap["website"]["name"])
	if not pkg:
		return [], []
	m, errors, warnings, seen = pkg["manifest"], [], [], set()
	sample = m.get("sample") or {}
	theirs = {p for page in pkg["pages"].values() for t in _texts([s.get("props") for s in (page or {}).get("sections") or []]) if len((p := _plain(t)).split()) >= MIN_WORDS}
	unfinished = set((sample.get("placeholders") or {}).values())
	was = pkg["website"].get("company_name")
	if was and was in (snap["website"].get("company_name"), snap["website"].get("website_name")):
		warnings.append((None, None, f"The website still has the template's sample name, “{was}”. Change it in Settings."))
	invented = []
	for claim in sample.get("claims") or []:
		key, section, prop = claim.split(":")
		row = next((s for s in (pkg["pages"].get(key) or {}).get("sections") or [] if s["key"] == section), {})
		invented.append((prop, (row.get("props") or {}).get(prop)))
	for page in snap["pages"]:
		found = []
		for s in page["sections"]:
			if s.get("hidden"):
				continue
			props = s.get("props")
			props = json.loads(props) if isinstance(props, str) else props or {}
			texts = list(_texts(props))
			if any(value and props.get(prop) == value for prop, value in invented):
				warnings.append((page, s, "These figures are the template's examples. Replace them with your own, or remove them."))
			for text in sorted(unfinished.intersection(texts)):
				errors.append((page, s, f"“{text}” is still there. Write your own value, or remove it."))
			for text in map(_plain, texts):
				if text in theirs and text not in seen:
					seen.add(text)
					found.append(text)
		if found:
			first = found[0] if len(found[0]) <= 60 else found[0][:60].rsplit(" ", 1)[0] + "…"
			count = "1 text is" if len(found) == 1 else f"{len(found)} texts are"
			warnings.append((page, None, f"{count} still the {m['name']} template's, such as “{first}”. Check that they're true for your business."))
	return errors, warnings
