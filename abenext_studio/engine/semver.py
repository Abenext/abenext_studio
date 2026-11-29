"""Minimal SemVer handling for component and preset versions and engine compatibility ranges.

Supported range syntax (space-separated comparators, all must match): ``>=1.0.0 <2.0.0``, ``^1.2``,
``~1.2.3``, ``1.2.3`` (exact) and ``*``. That covers what manifests need without a dependency.
"""

import re

_VERSION = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_PARTIAL = re.compile(r"^(0|[1-9]\d*)(?:\.(0|[1-9]\d*))?(?:\.(0|[1-9]\d*))?$")
_COMPARATOR = re.compile(r"^(>=|<=|>|<|=|\^|~)?(.+)$")


class VersionError(ValueError):
	pass


def parse(version: str) -> tuple[int, int, int]:
	m = _VERSION.match(version or "") if isinstance(version, str) else None
	if not m:
		raise VersionError(f"'{version}' isn't a version like 1.0.0")
	return tuple(int(x) for x in m.groups())


def is_version(version) -> bool:
	try:
		parse(version)
		return True
	except VersionError:
		return False


def major(version: str) -> int:
	return parse(version)[0]


def _partial(text: str) -> tuple[tuple[int, int, int], int]:
	m = _PARTIAL.match(text)
	if not m:
		raise VersionError(f"'{text}' isn't a version")
	parts = [int(x) if x is not None else None for x in m.groups()]
	given = sum(1 for p in parts if p is not None)
	return tuple(p or 0 for p in parts), given


def _matches(version: tuple, comp: str) -> bool:
	m = _COMPARATOR.match(comp)
	op, text = m.group(1) or "=", m.group(2)
	target, given = _partial(text)
	if op == "^":
		upper = (target[0] + 1, 0, 0) if target[0] else (0, target[1] + 1, 0)
		return target <= version < upper
	if op == "~":
		upper = (target[0], target[1] + 1, 0) if given >= 2 else (target[0] + 1, 0, 0)
		return target <= version < upper
	if op == "=":
		if given == 3:
			return version == target
		return version[:given] == target[:given]
	return {
		">=": version >= target,
		"<=": version <= target,
		">": version > target,
		"<": version < target,
	}[op]


def satisfies(version: str, spec: str) -> bool:
	"""True if `version` matches every comparator in `spec`."""
	v = parse(version)
	spec = (spec or "*").strip()
	if spec in ("*", ""):
		return True
	return all(_matches(v, comp) for comp in spec.split())


def check_range(spec: str) -> None:
	"""Raise VersionError if a range can't be parsed."""
	spec = (spec or "").strip()
	if spec in ("*", ""):
		return
	for comp in spec.split():
		m = _COMPARATOR.match(comp)
		if not m:
			raise VersionError(f"'{comp}' isn't a version range")
		_partial(m.group(2))
