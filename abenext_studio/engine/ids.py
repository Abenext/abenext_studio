"""Stable identifiers for sections and menu items (architecture §6.3)."""

import re
import secrets

_ALPHABET = "abcdefghijklmnopqrstuvwxyz234567"  # base32, lowercase
_SECTION_RE = re.compile(r"^s_[a-z2-7]{10}$")
_ITEM_RE = re.compile(r"^m_[a-z2-7]{10}$")


def _token(n: int = 10) -> str:
	return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def new_section_id() -> str:
	return "s_" + _token()


def new_item_id() -> str:
	return "m_" + _token()


def is_section_id(value: str | None) -> bool:
	return bool(value and _SECTION_RE.match(value))


def is_item_id(value: str | None) -> bool:
	return bool(value and _ITEM_RE.match(value))
