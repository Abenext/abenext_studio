"""Optional website analytics (C6, R46). Default: none.

Only providers listed here can be used, and only with values that pass these checks, so a setting can never
inject markup or open the page to other hosts. The tags and the security policy sources they need are written
into the publication, so a rollback brings back the analytics that publication had. Previews never track:
they use the plain policy, which blocks the provider's scripts.
"""

import base64
import hashlib
import json
import re
from urllib.parse import urlsplit

from frappe import _

NONE = "None"
PLAUSIBLE = "Plausible"
GA4 = "Google Analytics 4"
PROVIDERS = (NONE, PLAUSIBLE, GA4)
PLAUSIBLE_DEFAULT_HOST = "https://plausible.io"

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
	}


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
	return errors


def _ga_inline(ga_id: str) -> str:
	return (
		"window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
		f"gtag('js',new Date());gtag('config',{json.dumps(ga_id)});"
	)


def _hash(code: str) -> str:
	return "'sha256-" + base64.b64encode(hashlib.sha256(code.encode()).digest()).decode() + "'"


def head_tags(settings: dict) -> tuple[str, list[str], dict]:
	"""(HTML for <head>, extra inline-script hashes, extra policy sources by directive) for valid settings."""
	if settings["provider"] == NONE or validate(settings):
		return "", [], {}
	if settings["provider"] == PLAUSIBLE:
		origin = _host_origin(settings["host"])
		tag = f'<script defer data-domain="{settings["domain"]}" src="{origin}/js/script.js"></script>'
		return tag, [], {"script-src": [origin], "connect-src": [origin]}
	ga = settings["id"]
	inline = _ga_inline(ga)
	tag = f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script><script>{inline}</script>'
	return tag, [_hash(inline)], {k: list(v) for k, v in _GA_SOURCES.items()}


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
				"Google Analytics sets cookies. Depending on where your visitors are, you may need their consent first; "
				"Studio doesn't show a consent banner yet."
			)
		)
	return out
