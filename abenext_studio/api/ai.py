"""Writing help (engine/ai.py). It answers with suggestions; drafts only change when a person saves them."""

import functools

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from abenext_studio.api._util import get_website_name, only_keys, parse
from abenext_studio.engine import ai, content
from abenext_studio.engine.registry import get_registry
from abenext_studio.licensing.licence import licensed
from abenext_studio.permissions import has_capability, require_capability

FIELDS = ("enabled", "provider", "model", "api_key", "facts", "tone", "daily_limit")


def explained(fn):
	"""Send the reason along with a refusal, so the screen can show it."""

	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		try:
			return fn(*args, **kwargs)
		except ai.AiError as e:
			frappe.throw(str(e), ai.AiError)

	return wrapper


@frappe.whitelist(methods=["GET"])
def get_state() -> dict:
	"""For everyone who writes: whether it's ready. For administrators: the settings, never the key itself."""
	require_capability("edit_content")
	c = ai.config()
	out = {"ready": c["ready"], "provider": c["provider"], "language": frappe.db.get_value("Studio Website", {}, "language") or "English", "can_set": has_capability("manage_integrations")}
	if out["can_set"]:
		out["settings"] = {k: c[k] for k in ("enabled", "provider", "model", "managed", "has_key", "facts", "tone", "daily_limit")}
		out["usage"] = ai.usage()
		out["choices"] = {"providers": ai.PROVIDERS, "tones": ai.TONES, "max_facts": ai.MAX_FACTS}
	return out


@frappe.whitelist(methods=["POST"])
@licensed
def save_settings(changes) -> dict:
	require_capability("manage_integrations")
	changes = only_keys(parse(changes, {}), FIELDS, _("Writing help"))
	doc = frappe.get_doc(ai.SETTINGS)
	if ai.config()["managed"]:
		changes = {k: v for k, v in changes.items() if k in ("enabled", "facts", "tone")}
	before = doc.provider or ai.GEMINI
	key = str(changes.pop("api_key", "") or "").strip()
	doc.update(changes)
	if doc.provider not in ai.PROVIDERS or doc.tone not in ai.TONES:
		frappe.throw(_("Choose one of the options."))
	doc.model = (doc.model or "").strip()
	if doc.model and not ai.MODEL_NAME.match(doc.model):
		frappe.throw(_("Write the model's name as the service does, for example {0}.").format(ai.PROVIDERS[doc.provider]))
	if len(doc.facts or "") > ai.MAX_FACTS:
		frappe.throw(_("Keep the description of the business under {0} characters.").format(ai.MAX_FACTS))
	if not 1 <= frappe.utils.cint(doc.daily_limit) <= 5000:
		frappe.throw(_("Requests per day: from 1 to 5,000."))
	if key:
		if len(key) > 300 or not key.isascii() or any(ch.isspace() for ch in key):
			frappe.throw(_("This doesn't look like an API key."))
		doc.api_key = key
	elif doc.provider != before:
		doc.api_key = None  # one service's key must not be sent to another
	doc.save(ignore_permissions=True)
	return get_state()


@frappe.whitelist(methods=["POST"])
@licensed
@explained
def test() -> dict:
	require_capability("manage_integrations")
	return ai.test()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
@licensed
@explained
def suggest_section(component: str, component_version: str, props, task: str, notes: str | None = None, page: str | None = None) -> dict:
	"""For the section as it is in the editor right now, saved or not."""
	require_capability("edit_content")
	comp = get_registry().resolve(component, component_version)
	if not comp:
		frappe.throw(_("This component isn't installed."))
	props = parse(props, {})
	if not isinstance(props, dict):
		frappe.throw(_("Changes must be an object."))
	title = frappe.db.get_value("Studio Page", {"name": page, "website": get_website_name()}, "title") if page else None
	about = _("Section “{0}”").format(comp.manifest["name"]) + (f", {_('page')} “{title}”" if title else "")
	return ai.suggest("Section", ai.section_fields(comp, props), task, notes, about=about)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
@licensed
@explained
def suggest_search(page: str, task: str, notes: str | None = None, seo_title: str | None = None, seo_description: str | None = None) -> dict:
	"""How a page appears in search results, from the page's own texts."""
	require_capability("edit_content")
	doc = frappe.get_doc("Studio Page", {"name": page, "website": get_website_name()})
	return ai.suggest("Search result", ai.search_fields(seo_title, seo_description), task, notes, about=doc.title, source=page_texts(doc))


def page_texts(doc) -> str:
	registry, out = get_registry(), []
	for s in doc.sections:
		comp = None if s.hidden or s.get("block") else registry.resolve(s.component, s.component_version)
		if comp:
			out += [frappe.utils.strip_html(f["text"]) for f in ai.section_fields(comp, parse(s.props, {}) or {}) if f["text"]]
	return "\n".join(out)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
@licensed
@explained
def suggest_record(key: str, values, task: str, notes: str | None = None) -> dict:
	require_capability("edit_content")
	ct = content.get(key)
	if not ct:
		frappe.throw(_("This collection doesn't exist."))
	values = parse(values, {})
	if not isinstance(values, dict):
		frappe.throw(_("Changes must be an object."))
	about = f"{ct['label']} “{str(values.get('title') or '')[:140]}”"
	return ai.suggest(ct["label"], ai.record_fields(ct, values), task, notes, about=about)
