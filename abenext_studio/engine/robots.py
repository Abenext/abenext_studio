"""The website's own robots.txt text: checks and warnings (architecture §17.5, R64).

Mistakes here can remove a website from search results without anything looking broken, so the text is checked line
by line when it's saved, and rules that hide published pages (or the files they need) are pointed out in words.
Rule matching follows RFC 9309: the longest matching rule wins, Allow wins a tie, * and $ are supported.
"""

import re

from frappe import _

MAX_LENGTH = 10_000
FIELDS = {
	"user-agent": "User-agent",
	"allow": "Allow",
	"disallow": "Disallow",
	"sitemap": "Sitemap",
	"crawl-delay": "Crawl-delay",
}
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def normalise(text: str | None) -> str:
	lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
	return "\n".join(line.rstrip() for line in lines).strip()


def _lines(text: str):
	"""(line number, field, value) of every line that isn't empty or a comment; field None when it has no colon."""
	for n, line in enumerate(text.split("\n"), 1):
		line = line.split("#", 1)[0].strip()
		if not line:
			continue
		field, sep, value = line.partition(":")
		yield n, (field.strip().lower() if sep else None), value.strip()


def validate(text: str) -> list[str]:
	errors = []
	if len(text) > MAX_LENGTH:
		return [_("robots.txt can be at most {0} characters long.").format(MAX_LENGTH)]
	if _CONTROL.search(text):
		return [_("robots.txt contains characters that aren't text.")]
	has_agent = False
	for n, field, value in _lines(text):
		if field not in FIELDS:
			errors.append(
				_("Line {0}: start with User-agent, Allow, Disallow, Crawl-delay or Sitemap, followed by a colon.").format(n)
			)
		elif field == "user-agent":
			has_agent = True
			if not value:
				errors.append(_("Line {0}: name a crawler, or use * for all of them.").format(n))
		elif field == "sitemap":
			if not re.match(r"^https?://[^\s]+$", value, re.I):
				errors.append(_("Line {0}: a sitemap needs its full address, starting with https://.").format(n))
		elif not has_agent:
			errors.append(_("Line {0}: put a User-agent line before the first rule.").format(n))
		elif field in ("allow", "disallow") and value and not value.startswith(("/", "*")):
			errors.append(_("Line {0}: addresses start with /.").format(n))
		elif field == "crawl-delay" and not re.match(r"^\d+(\.\d+)?$", value):
			errors.append(_("Line {0}: the crawl delay is a number of seconds.").format(n))
	return errors


def _groups(text: str) -> dict:
	"""Crawler name -> [(allowed, path)]. Groups naming the same crawler are combined."""
	groups, agents, in_rules = {}, [], False
	for _n, field, value in _lines(text):
		if field == "user-agent":
			if in_rules:
				agents, in_rules = [], False
			agents.append(value.lower())
			groups.setdefault(value.lower(), [])
		elif field in ("allow", "disallow"):
			in_rules = True
			if value:
				for a in agents:
					groups[a].append((field == "allow", value))
	return groups


def _matches(rule: str, path: str) -> bool:
	end = rule.endswith("$")
	first, *rest = (rule[:-1] if end else rule).split("*")
	if not path.startswith(first):
		return False
	if not rest:
		return not end or path == first
	at, last = len(first), rest.pop()
	for part in rest:
		found = path.find(part, at)
		if found < 0:
			return False
		at = found + len(part)
	return path.endswith(last) and len(path) - len(last) >= at if end else path.find(last, at) >= 0


def is_blocked(text: str, path: str, agent: str = "*") -> bool:
	groups = _groups(text)
	rules = groups.get(agent.lower(), groups.get("*", []))
	hits = [(len(rule), allowed) for allowed, rule in rules if _matches(rule, path)]
	return bool(hits) and not max(hits)[1]


def warnings(text: str, routes: list) -> list[str]:
	"""What the rules hide from every crawler, or from Google, in plain words. `routes` are the indexable pages."""
	if not text:
		return []
	out = []
	for agent, who in (("*", _("search engines")), ("googlebot", _("Google"))):
		if agent != "*" and agent not in _groups(text):
			continue
		blocked = [r for r in routes if is_blocked(text, r, agent)]
		if is_blocked(text, "/", agent) and len(blocked) == len(routes):
			out.append(_("This asks {0} to stay away from the whole website.").format(who))
			continue
		if blocked:
			shown = ", ".join(blocked[:5]) + (_(" and {0} more").format(len(blocked) - 5) if len(blocked) > 5 else "")
			out.append(_("This hides published pages from {0}: {1}").format(who, shown))
		if is_blocked(text, "/files/studio/a/file.css", agent):
			out.append(_("This hides the website's styles and pictures (/files/) from {0}, so pages may be judged as broken.").format(who))
	return out
