"""A licence for the test run: signed with a key generated in memory, only inside the test runner."""

import base64
import json
import time

import frappe
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from frappe.utils.password import set_encrypted_password

from abenext_studio.licensing import licence
from abenext_studio.licensing.abenext_licence_check import canonical

KID = "run-only"
KEY = Ed25519PrivateKey.generate()
PUBLIC = base64.b64encode(KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
SECRET = "secret-of-this-test-run"
DAY = 86400


def day(offset: int) -> str:
	return time.strftime("%Y-%m-%d", time.gmtime(time.time() + offset * DAY))


def envelope(key=KEY, kid=KID, **changes) -> dict:
	now = int(time.time())
	stored = licence._stored()
	payload = {
		"type": "entitlement",
		"version": 2,
		"iss": "abenext.com",
		"aud": stored.installation_id,
		"entitlement_id": "EN-TEST",
		"product": licence.PRODUCT,
		"licence_id": "ABX-LIC-0000000001",
		"customer_id": "CUST-TEST",
		"installation_id": stored.installation_id,
		"site_domain": stored.site_domain,
		"plan": "studio-test",
		"state": "active",
		"read_only_reason": None,
		"paid_through": day(30),
		"grace_until": day(40),
		"issued_at": now,
		"refresh_after": now + 6 * 3600,
		"offline_valid_until": now + 7 * DAY,
		"revocation_epoch": 0,
		"features": [],
		"meters": {},
	}
	payload.update(changes)
	return {
		"alg": "Ed25519",
		"kid": kid,
		"payload": payload,
		"signature": base64.b64encode(key.sign(canonical(payload))).decode(),
	}


def store(env: dict | None):
	licence._store({"entitlement": json.dumps(env) if env else None})


def use_active_licence():
	if not frappe.flags.in_test:
		raise frappe.PermissionError("Only for the test runner.")
	licence.installation_id()
	licence._store(
		{
			"licence_id": "ABX-LIC-0000000001",
			"site_domain": licence.site_domains()[0],
			"trusted_keys": json.dumps({KID: PUBLIC}),
			"last_issued_at": 0,
			"last_error": None,
		}
	)
	set_encrypted_password(licence.DOCTYPE, licence.DOCTYPE, SECRET, "signing_secret")
	store(envelope())
	frappe.db.commit()
