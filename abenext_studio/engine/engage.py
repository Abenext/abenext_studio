"""Chat and phone buttons from Abenext Engage on a published website (R108).

The client copies one line in Engage (Messaging Channels, Website Live Chat, Copy Code) and pastes it in Studio.
Only that exact line is accepted. Studio keeps two values from it, the Engage site's host and the website key,
and writes the tag again itself, so pasted HTML is never stored or sent. The key is public by design: Engage
answers only on websites the client lists there.

Like analytics (R46), the tag and the policy sources it needs are written into the publication, so a rollback
brings back what that publication had, and previews never load it (their policy has no extra sources).
"""

import re

from frappe import _

from abenext_studio.engine.analytics import _DOMAIN

SCRIPT_PATH = "/assets/abenext_engage/chat.js"
# The phone button: the visitor's browser talks to Google directly, with a single-use token from Engage.
VOICE = "wss://generativelanguage.googleapis.com"
_KEY = re.compile(r"^[A-Za-z0-9]{32}$")
_LINE = re.compile(
	r'^<script\s+async\s+src="https://([a-z0-9.-]+)/assets/abenext_engage/chat\.js"\s+data-key="([A-Za-z0-9]{32})"\s*>\s*</script>$',
	re.IGNORECASE,
)


def parse(line: str) -> tuple[str, str] | None:
	"""(host, key) from the line Engage gives, or None for anything else."""
	m = _LINE.match((line or "").strip())
	if not m:
		return None
	host, key = m.group(1).lower(), m.group(2)
	if not _DOMAIN.match(host):
		return None
	return host, key


def settings_of(website) -> dict:
	get = website.get
	return {
		"enabled": bool(get("engage_enabled")),
		"host": (get("engage_host") or "").strip().lower(),
		"key": (get("engage_key") or "").strip(),
	}


def valid(settings: dict) -> bool:
	return bool(_DOMAIN.match(settings["host"]) and _KEY.match(settings["key"]))


def head_tag(settings: dict) -> tuple[str, dict]:
	"""(tag for <head>, policy sources by directive); nothing when off or incomplete."""
	if not settings["enabled"] or not valid(settings):
		return "", {}
	origin = f"https://{settings['host']}"
	tag = f'<script async src="{origin}{SCRIPT_PATH}" data-key="{settings["key"]}"></script>'
	return tag, {"script-src": [origin], "connect-src": [origin, VOICE]}


def merge(*sources: dict) -> dict:
	"""Policy sources of several integrations, each host once, in order."""
	out: dict[str, list[str]] = {}
	for part in sources:
		for directive, hosts in (part or {}).items():
			for host in hosts:
				if host not in out.setdefault(directive, []):
					out[directive].append(host)
	return out


def describe(settings: dict) -> dict:
	"""What the Integrations screen shows. Never the pasted line; the key is public, but only its end is shown."""
	return {
		"enabled": settings["enabled"],
		"configured": valid(settings),
		"host": settings["host"] or None,
		"key_end": settings["key"][-4:] if settings["key"] else None,
	}


def problem() -> str:
	return _(
		"That isn't the line from Abenext Engage. In Engage, open Messaging Channels, Website Live Chat, press Copy Code, "
		"and paste the whole line here."
	)
