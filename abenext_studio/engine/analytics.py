"""Optional website analytics (C6, R46). Default: none.

Only providers listed here can be used, and only with values that pass these checks, so a setting can never
inject markup or open the page to other hosts. The tags and the security policy sources they need are written
into the publication, so a rollback brings back the analytics that publication had. Previews never track:
they use the plain policy, which blocks the provider's scripts.

Google Analytics sets cookies, so a page never loads it by itself: the page carries a consent banner, and
runtime/consent.js loads it only after the visitor accepts (R84).
"""

import re
from html import escape, unescape
from urllib.parse import urlsplit

from frappe import _

from abenext_studio.engine import language

NONE = "None"
PLAUSIBLE = "Plausible"
GA4 = "Google Analytics 4"
PROVIDERS = (NONE, PLAUSIBLE, GA4)
PLAUSIBLE_DEFAULT_HOST = "https://plausible.io"
# Providers that set cookies: nothing of theirs loads before the visitor accepts.
NEEDS_CONSENT = (GA4,)
CONSENT_TEXT_MAX = 300
CONSENT_TEXT = "We'd like to use Google Analytics cookies to see how this website is used. They are only set if you accept."

_DOMAIN = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_GA_ID = re.compile(r"^G-[A-Z0-9]{4,16}$")
_GA_SOURCES = {
	"script-src": ["https://www.googletagmanager.com"],
	"connect-src": [
		"https://*.google-analytics.com",
		"https://*.analytics.google.com",
		"https://*.googletagmanager.com",
	],
	"img-src": ["https://*.google-analytics.com", "https://*.googletagmanager.com"],
}


def settings_of(website) -> dict:
	"""The analytics settings of a Studio Website (doc or dict), normalised."""
	get = website.get
	return {
		"provider": get("analytics_provider") or NONE,
		"domain": (get("analytics_domain") or "").strip().lower(),
		"host": (get("analytics_host") or "").strip().rstrip("/"),
		"id": (get("analytics_id") or "").strip().upper(),
		"consent_text": " ".join(unescape(get("consent_text") or "").split()),
		"consent_page": get("consent_page") or None,
	}


def needs_consent(settings: dict) -> bool:
	return settings["provider"] in NEEDS_CONSENT


def _host_origin(host: str) -> str | None:
	if not host:
		return PLAUSIBLE_DEFAULT_HOST
	parts = urlsplit(host)
	if parts.scheme != "https" or not parts.hostname or parts.path not in ("", "/") or parts.query or parts.fragment:
		return None
	if parts.username or parts.password or not _DOMAIN.match(parts.hostname):
		return None
	return f"https://{parts.hostname}" + (f":{parts.port}" if parts.port else "")


def validate(settings: dict) -> list[str]:
	"""Plain-language problems; empty when the settings can be published."""
	p = settings["provider"]
	if p not in PROVIDERS:
		return [_("Choose an analytics provider: {0}.").format(", ".join(PROVIDERS))]
	errors = []
	if p == PLAUSIBLE:
		if not _DOMAIN.match(settings["domain"]):
			errors.append(_("Enter the website's domain as it is set up in Plausible, for example example.com."))
		if _host_origin(settings["host"]) is None:
			errors.append(_("The Plausible address must be an https address with no path, for example https://plausible.io."))
	elif p == GA4 and not _GA_ID.match(settings["id"]):
		errors.append(_("Enter the Google Analytics 4 measurement ID, which looks like G-XXXXXXXXXX."))
	if needs_consent(settings) and len(settings.get("consent_text") or "") > CONSENT_TEXT_MAX:
		errors.append(_("The cookie banner's text can have at most {0} characters.").format(CONSENT_TEXT_MAX))
	return errors


def head_tags(settings: dict) -> tuple[str, list[str], dict]:
	"""(HTML for <head>, extra inline-script hashes, extra policy sources by directive) for valid settings."""
	if settings["provider"] == NONE or validate(settings):
		return "", [], {}
	if settings["provider"] == PLAUSIBLE:
		origin = _host_origin(settings["host"])
		tag = f'<script defer data-domain="{settings["domain"]}" src="{origin}/js/script.js"></script>'
		return tag, [], {"script-src": [origin], "connect-src": [origin]}
	# No tag: runtime/consent.js adds Google's script once the visitor accepts. The policy only allows it.
	return "", [], {k: list(v) for k, v in _GA_SOURCES.items()}


def consent_html(settings: dict, policy: dict | None = None, lang=None) -> tuple[str, str]:
	"""(banner, "Cookie choices" line) for a page, or empty strings when the provider needs no consent.

	Both are hidden until runtime/consent.js runs. `policy` is the published page the banner links to."""
	if not needs_consent(settings) or validate(settings):
		return "", ""
	link = f' <a href="{escape(policy["route"])}">{escape(policy["title"])}</a>' if policy else ""
	w = lambda text: escape((lang or language.ENGLISH).word(text))  # noqa: E731
	text = escape(settings["consent_text"]) if settings.get("consent_text") else w(CONSENT_TEXT)
	banner = (
		f'<section class="stu-consent" data-stu-consent="{escape(settings["id"])}" aria-label="{w("Cookies")}" hidden>'
		f'<p>{text}{link}</p><div class="stu-consent__buttons">'
		f'<button type="button" class="stu-btn stu-btn--secondary" data-stu-choice="no">{w("Decline")}</button>'
		f'<button type="button" class="stu-btn stu-btn--secondary" data-stu-choice="yes">{w("Accept")}</button></div></section>'
	)
	again = f'<div class="stu-consent-again" data-stu-consent-again hidden><button type="button">{w("Cookie choices")}</button></div>'
	return banner, again


def describe(settings: dict) -> dict:
	"""What the Studio shell shows: provider, where to see the numbers, and any notes."""
	p = settings["provider"]
	out = {"provider": p, "configured": p != NONE and not validate(settings), "report_url": None, "notes": []}
	if p == PLAUSIBLE:
		origin = _host_origin(settings["host"]) or PLAUSIBLE_DEFAULT_HOST
		out["report_url"] = f"{origin}/{settings['domain']}" if settings["domain"] else origin
		out["notes"].append(_("Plausible doesn't use cookies."))
	elif p == GA4:
		out["report_url"] = "https://analytics.google.com/"
		out["notes"].append(
			_(
				"Google Analytics sets cookies, so your website asks visitors first and loads it only for those who accept. "
				"Its numbers leave out everyone who declines."
			)
		)
	return out
