"""Publish lease (architecture §13.5): one publish or rollback per website at a time.

The lease is a Redis key set with NX, holding a random owner token, with a 120 s TTL that is renewed
between publishing stages. It keeps two publishers from doing the work twice; correctness does not
depend on it. The database is the authority: every operation that holds the lease also increments the
website's ``publish_fence``, and the final compare-and-swap switch only succeeds if the fence is still
the one this operation took (fencing token). A publisher whose lease expired mid-way therefore loses at
the switch, even if Redis has already handed the lease to someone else.
"""

import secrets

import frappe
from frappe import _
from frappe.utils import now_datetime

TTL_SECONDS = 120

_RELEASE = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"
_RENEW = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('expire', KEYS[1], ARGV[2]) else return 0 end"


class PublishBusyError(frappe.ValidationError):
	http_status_code = 409


def _key(website: str):
	return frappe.cache.make_key(f"studio:publish:{website}")


def _who_key(website: str):
	return frappe.cache.make_key(f"studio:publish:{website}:who")


def _decode(value):
	return value.decode() if isinstance(value, bytes) else value


class Lease:
	def __init__(self, website: str, token: str):
		self.website, self.token = website, token

	def renew(self) -> bool:
		return bool(frappe.cache.eval(_RENEW, 1, _key(self.website), self.token, TTL_SECONDS))

	def held(self) -> bool:
		return _decode(frappe.cache.get(_key(self.website))) == self.token

	def release(self) -> None:
		frappe.cache.eval(_RELEASE, 1, _key(self.website), self.token)
		frappe.cache.delete(_who_key(self.website))


def acquire(website: str, action: str = "publish") -> Lease:
	token = secrets.token_hex(16)
	if not frappe.cache.set(_key(website), token, nx=True, ex=TTL_SECONDS):
		who = _decode(frappe.cache.get(_who_key(website))) or ""
		frappe.throw(
			_("Another publish or rollback is in progress{0}. Try again in a moment.").format(
				f" ({who})" if who else ""
			),
			PublishBusyError,
			title=_("Publishing is busy"),
		)
	frappe.cache.set(
		_who_key(website),
		f"{action} by {frappe.session.user} since {now_datetime():%H:%M:%S}",
		ex=TTL_SECONDS,
	)
	return Lease(website, token)


def take_fence(website: str) -> int:
	"""Increment and return the website's fencing token (committed, so other workers see it)."""
	frappe.db.sql(
		"update `tabStudio Website` set publish_fence = coalesce(publish_fence, 0) + 1 where name = %s",
		website,
	)
	fence = frappe.db.sql("select publish_fence from `tabStudio Website` where name = %s", website)[0][0]
	frappe.db.commit()
	return int(fence)
