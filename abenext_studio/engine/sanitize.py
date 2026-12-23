"""Output safety helpers (architecture §18.3): URL rules and the rich-text allowlist.

Rich text is sanitised when it is saved **and** again when it is rendered, so content that reached the
database by any other route still can't inject markup, scripts or styles into a page.
"""

import re

import bleach

SAFE_URL = re.compile(r"^(https?://[^\s<>\"']+|mailto:[^\s<>\"']+|tel:\+?[0-9 ()\-]{3,32})$", re.I)
INTERNAL_PATH = re.compile(
	# A path on this site, an optional simple query (name=value pairs, such as /contact?interest=support) and an
	# optional fragment. Only letters, digits, "-", "_" and "." in names and values: no quotes, slashes or spaces.
	r"^/(?:[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*)?"
	r"(?:\?[a-z0-9_-]{1,40}=[A-Za-z0-9_.-]{1,80}(?:&[a-z0-9_-]{1,40}=[A-Za-z0-9_.-]{1,80}){0,4})?"
	r"(?:#[a-z][a-z0-9_-]{0,62})?$"
)
PUBLIC_IMAGE = re.compile(
	r"^/(?:files|assets)/[A-Za-z0-9][A-Za-z0-9_./\-]{0,240}\.(?:png|jpe?g|webp|avif|gif|svg)$", re.I
)

RICH_TAGS = [
	"p", "br", "strong", "b", "em", "i", "u", "s", "a", "ul", "ol", "li",
	"h2", "h3", "h4", "blockquote", "code", "pre", "hr", "small", "sub", "sup",
]  # fmt: skip
MAX_RICH_LENGTH = 20_000


def is_safe_url(url) -> bool:
	return isinstance(url, str) and bool(SAFE_URL.match(url.strip()) or INTERNAL_PATH.match(url.strip()))


def is_public_image(src) -> bool:
	return isinstance(src, str) and bool(PUBLIC_IMAGE.match(src)) and ".." not in src


def _allow_attr(tag, name, value):
	return tag == "a" and ((name == "href" and is_safe_url(value)) or name == "title")


def sanitize_rich_text(html) -> str:
	"""Allowlist sanitiser: keeps simple formatting and safe links, removes everything else."""
	if not html:
		return ""
	if not isinstance(html, str):
		html = str(html)
	return bleach.clean(
		html[:MAX_RICH_LENGTH],
		tags=RICH_TAGS,
		attributes=_allow_attr,
		protocols=["http", "https", "mailto", "tel"],
		strip=True,
		strip_comments=True,
	)
