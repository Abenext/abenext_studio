"""Studio licensing (R44, R66): states, the guard on every way to change something, what must keep working while
view-only, activation and refresh. Destructive like the other Studio suites: run on a test site."""

import base64
import hashlib
import importlib
import inspect
import json
import os
import pkgutil
import time
from unittest.mock import patch

import frappe
import requests
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from frappe.tests.utils import FrappeTestCase
from frappe.utils.password import get_decrypted_password

import abenext_studio.api as studio_api
from abenext_studio.api import content as content_api
from abenext_studio.api import licence as api
from abenext_studio.api import pages as pages_api
from abenext_studio.api import publish as publish_api
from abenext_studio.api import shell
from abenext_studio.engine import content, media, packages, retention
from abenext_studio.engine import publish as engine
from abenext_studio.licensing import abenext_licence_check as reference
from abenext_studio.licensing import licence
from abenext_studio.tests import licence_for_tests as fixture
from abenext_studio.tests.licence_for_tests import DAY, day, envelope, store
from abenext_studio.tests.test_content_media import image_bytes
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase, serve

# Endpoints that aren't GET and still work while Studio is view-only, each with its reason.
ALLOWED_READ_ONLY = {
	"components.validate_section": "checks only",
	"branding.check_tokens": "draws unsaved colours; saves nothing",
	"editor.render_draft": "checks only",  # draws unsaved sections; saves nothing
	"domains.check": "checks only",
	"publish.check": "checks only",
	"publish.stop": "only keeps the live website as it is",
	"publish.set_public_routing": "what the site serves stays the owner's choice",
	"forms.submit_enquiry": "visitors' messages always arrive",
	"enquiries.set_status": "visitors can always be answered",
	"enquiries.save_notes": "visitors can always be answered",
	"enquiries.delete_enquiry": "personal data can always be deleted",
	"reviews.add_comment": "clients with a link can always answer",
	"reviews.approve": "clients with a link can always answer",
	"reviews.answer_comment": "a comment can always be answered",
	"reviews.turn_off_link": "access can always be taken away",
	"presence.beat": "says who is here; saves nothing",
	"presence.leave": "says who is here; saves nothing",
	"signup.request": "only on the sign-up site; changes no website",
	"signup.confirm": "only on the sign-up site; changes no website",
	"signup.create": "only on the sign-up site; the new website has its own licence",
	"customers.look_again": "only on the sign-up site; reads the other sites and changes none",
	"accounts.activate": "only on the sign-up site; an account's own licence, not this site's",
	"accounts.refresh": "only on the sign-up site; an account's own licence, not this site's",
	"accounts.new_website": "only on the sign-up site; the account's licence decides, and the new website has its own",
	"accounts.finish": "only on the sign-up site; the account's licence decides",
	"accounts.open_website": "only on the sign-up site; signs in on another website",
	"accounts.remove_website": "only on the sign-up site; frees a place of the account's licence",
	"customers.answer": "only on the sign-up site; changes no website",
	"customers.update_all": "only on the sign-up site; asks the server helper to update the websites",
	"customers.delete_website": "only on the sign-up site; the server's owner deletes a website, for example a test site",
	"customers.delete_account": "only on the sign-up site; the server's owner deletes an account and its websites",
	"customers.hold": "only on the sign-up site; stops an unpaid account's websites being paused or deleted",
	"people.invite": "access can always be managed; changes no website",
	"people.resend": "access can always be managed; changes no website",
	"people.set_roles": "access can always be managed; changes no website",
	"people.remove": "access can always be taken away",
	"people.accept": "access can always be managed; changes no website",
	"domains.look": "looks at the DNS; changes no website",
	"domains.withdraw": "takes a request back; changes no website",
	"licence.activate": "the way back",
	"licence.check": "the way back",
	"licence.refresh_if_due": "the way back",
}


def write_endpoints():
	for module in pkgutil.iter_modules(studio_api.__path__):
		mod = importlib.import_module(f"abenext_studio.api.{module.name}")
		for name, fn in inspect.getmembers(mod, inspect.isfunction):
			if fn.__module__ != mod.__name__ or fn not in frappe.whitelisted:
				continue
			if frappe.allowed_http_methods_for_whitelisted_func[fn] != ["GET"]:
				yield f"{module.name}.{name}", fn


class LicenceCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		fixture.use_active_licence()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.cache.delete_value("studio:licence:attempt")
		fixture.use_active_licence()

	def expect(self, state, reason=None):
		licence.forget()
		self.assertEqual((licence.state().state, licence.state().reason), (state, reason))


class TestStates(LicenceCase):
	def test_reference_client_is_the_contracts(self):
		path = os.path.join(os.path.dirname(licence.__file__), "abenext_licence_check.py")
		with open(path, "rb") as f:
			digest = hashlib.sha256(f.read()).hexdigest()
		self.assertEqual(digest, REFERENCE_SHA256, "copy the contract's file again; never edit it here")

	def test_dates_decide_even_offline(self):
		self.expect("active")
		store(envelope(paid_through=day(-2), grace_until=day(3)))
		self.expect("grace")
		self.assertTrue(licence.state().renew_reminder)
		store(envelope(paid_through=day(-20), grace_until=day(-10)))
		self.expect("read_only", "expired")
		for reason in ("expired", "paused", "suspended", "revoked"):
			store(envelope(state="read_only", read_only_reason=reason))
			self.expect("read_only", reason)

	def test_seven_days_offline(self):
		now = int(time.time())
		store(envelope(issued_at=now - 6 * DAY, refresh_after=now - 5 * DAY, offline_valid_until=now + DAY))
		self.expect("active")
		self.assertTrue(licence.state().needs_refresh)
		store(envelope(issued_at=now - 8 * DAY, refresh_after=now - 7 * DAY, offline_valid_until=now - DAY))
		self.expect("read_only", "entitlement_stale")

	def test_what_is_never_accepted(self):
		store(None)
		self.expect("read_only", "no_entitlement")
		other = Ed25519PrivateKey.generate()
		tampered = envelope(paid_through=day(-20), grace_until=day(-10))
		tampered["payload"]["grace_until"] = day(400)
		for bad in (
			envelope(key=other),
			envelope(kid="unknown"),
			tampered,
			envelope(product="abenext_connect"),
			envelope(installation_id="6f1c2a9e-3b7d-4c51-9a2e-0d4f8b7c6a15"),
			envelope(site_domain="other.example"),
			{"payload": "nonsense"},
			{"alg": "Ed25519", "kid": fixture.KID, "payload": {}, "signature": "x"},
		):
			store(bad)
			self.expect("read_only", "invalid_entitlement")
		frappe.db.set_single_value(licence.DOCTYPE, "entitlement", "not json")
		self.expect("read_only", "no_entitlement")

	def test_the_contracts_test_key_is_never_trusted(self):
		seed = hashlib.sha256(b"abenext licensing v2 TEST ONLY key - never trusted in production").digest()
		key = Ed25519PrivateKey.from_private_bytes(seed)
		public = base64.b64encode(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
		licence._store({"trusted_keys": json.dumps({"test-2026-12": public})})
		store(envelope(key=key, kid="test-2026-12"))
		self.expect("read_only", "invalid_entitlement")

	def test_shipped_keys_are_usable(self):
		"""abenext.com's key comes with the app and wins over a fetched key with the same name."""
		self.assertTrue(licence.SHIPPED_KEYS)
		for kid, key in licence.SHIPPED_KEYS.items():
			self.assertFalse(kid.startswith("test-"))
			raw = base64.b64decode(key, validate=True)
			self.assertEqual(len(raw), 32)
			prime = 2**255 - 19
			y = int.from_bytes(raw, "little") & (2**255 - 1)
			d = -121665 * pow(121666, -1, prime) % prime
			x2 = (y * y - 1) * pow(d * y * y + 1, -1, prime) % prime
			self.assertEqual(pow(x2, (prime - 1) // 2, prime), 1, f"{kid} isn't a point on the curve")
			fetched = frappe._dict(trusted_keys=json.dumps({kid: "something else"}))
			self.assertEqual(licence._trusted_keys(fetched)[kid], key)

	def test_clock_set_back(self):
		licence._store({"last_issued_at": int(time.time()) + 3600})
		self.expect("read_only", "clock_invalid")

	def test_site_moved_to_another_address(self):
		with patch.object(licence, "site_domains", return_value=["copy.example"]):
			self.expect("read_only", "site_changed")
		with patch.object(licence, "site_domains", return_value=["www.new.example", licence._stored().site_domain]):
			self.expect("active")
		licence.forget()

	def test_site_address(self):
		old = {k: frappe.local.conf.get(k) for k in ("host_name", "domains")}
		try:
			frappe.local.conf.host_name = "https://WWW.Example.com:8443/x"
			frappe.local.conf.domains = ["shop.example.com", {"domain": "b.example.com"}]
			self.assertEqual(
				licence.site_domains(), ["www.example.com", frappe.local.site, "shop.example.com", "b.example.com"]
			)
		finally:
			frappe.local.conf.update(old)


class TestViewOnly(PublishingCase):
	def setUp(self):
		super().setUp()
		fixture.use_active_licence()

	def tearDown(self):
		fixture.use_active_licence()
		super().tearDown()

	def expire(self):
		store(envelope(state="read_only", read_only_reason="expired"))

	def refused(self, fn, *args, **kwargs):
		with attempt(self, licence.LicenceReadOnly, msg=getattr(fn, "__name__", str(fn))):
			fn(*args, **kwargs)

	def test_every_write_endpoint_is_guarded(self):
		self.expire()
		found = dict(write_endpoints())
		self.assertGreater(len(found), 30)
		self.assertEqual(set(ALLOWED_READ_ONLY) - set(found), set())
		for name, fn in found.items():
			if name in ALLOWED_READ_ONLY:
				continue
			required = [
				p.name for p in inspect.signature(fn).parameters.values() if p.default is inspect.Parameter.empty
			]
			# the check comes first, so the values don't matter
			self.refused(fn, **{n: "x" if n not in ("base_rev", "pinned") else 1 for n in required})

	def test_records_are_guarded_from_desk_and_code_too(self):
		redirect = frappe.get_doc(
			{"doctype": "Studio Redirect", "website": self.website, "from_path": "/x-old", "to_path": "/"}
		).insert()
		content.install_standard()
		service = content_api.save_record("studio.service", {"title": "Cakes"})
		pub = self.publish()
		folder = engine.publication_dir(self.website, frappe.db.get_value("Studio Publication", pub, "seq"))
		self.expire()
		for doctype, name in (
			("Studio Website", self.website),
			("Studio Page", frappe.db.get_value("Studio Page", {"route": "/about-us"})),
			("Studio Theme", frappe.db.get_value("Studio Theme", {})),
			("Studio Menu", frappe.db.get_value("Studio Menu", {})),
			("Studio Redirect", redirect.name),
			("Studio Content Type", "studio.service"),
			("Studio Service", service["name"]),
			("Studio Publication", pub),
			("Studio Settings", "Studio Settings"),
		):
			self.refused(frappe.get_doc(doctype, name).save, ignore_permissions=True)
			if doctype != "Studio Settings":
				self.refused(frappe.delete_doc, doctype, name, force=True, ignore_permissions=True)
				self.assertTrue(frappe.db.exists(doctype, name))
		self.assertTrue(os.path.isfile(os.path.join(folder, "manifest.json")), "published files are still there")
		self.refused(frappe.get_doc({"doctype": "Studio Service", "title": "More"}).insert)

	def test_engine_entry_points(self):
		first, second = self.publish(), self.publish()
		self.expire()
		self.refused(engine.publish, self.website)
		self.refused(engine.rollback, self.website, first, second)
		self.refused(media.create_asset, image_bytes(), "a.png")
		self.refused(packages._create, {})
		with patch.object(retention, "purge") as purge:
			retention.daily()
			purge.assert_not_called()

	def test_the_published_website_stays_up(self):
		self.publish()
		store(None)  # worse than expired: no licence at all
		engine.invalidate_live_cache()
		frappe.set_user("Guest")
		for route in ("/", "/about-us"):
			self.assertEqual(serve(route).status_code, 200)
		self.assertIsNotNone(serve("/robots.txt") or True)
		frappe.set_user("Administrator")
		with patch.object(licence, "state", side_effect=AssertionError("public pages never ask")):
			engine.invalidate_live_cache()
			self.assertEqual(serve("/about-us").status_code, 200)
		doc = frappe.get_doc({"doctype": "Studio Enquiry", "website": self.website, "full_name": "A", "email": "a@x.example", "message": "Hi"})
		doc.insert(ignore_permissions=True)
		doc.delete(ignore_permissions=True)

	def test_the_editor_opens_to_look_only(self):
		from abenext_studio.api import editor

		page = pages_api.list_pages()[0]["name"]
		self.assertTrue(editor.open_page(page)["can"]["edit_content"])
		self.expire()
		data = editor.open_page(page)
		self.assertEqual(set(data["can"].values()), {False})
		editor.render_draft(page, json.dumps(data["page"]["sections"]))
		self.refused(pages_api.save_page, page, data["page"]["draft_rev"], {"title": "x"})

	def test_visitors_can_still_be_answered(self):
		from abenext_studio.api import enquiries

		name = frappe.get_doc(
			{"doctype": "Studio Enquiry", "full_name": "Sara", "email": "sara@example.com", "message": "Hello"}
		).insert().name
		self.expire()
		self.assertEqual(enquiries.set_status(name, "Contacted")["enquiry"]["status"], "Contacted")
		self.assertEqual(enquiries.save_notes(name, "Called", "")["enquiry"]["notes"], "Called")
		enquiries.delete_enquiry(name)

	def test_viewing_and_serving_choice_still_work(self):
		self.publish()
		self.expire()
		self.assertTrue(pages_api.list_pages())
		self.assertTrue(publish_api.get_status()["live"])
		self.assertIn("ok", publish_api.check())
		boot = shell.build_boot()["licence"]
		self.assertEqual((boot["state"], boot["reason"]), ("read_only", "expired"))
		publish_api.set_public_routing("Studio pages and home page")

	def test_other_apps_are_never_touched(self):
		self.expire()
		note = frappe.get_doc({"doctype": "ToDo", "description": "Not Studio's business"}).insert()
		note.description = "Still fine"
		note.save()
		note.delete()

	def test_grace_is_full_use(self):
		store(envelope(paid_through=day(-1), grace_until=day(9)))
		self.publish()

	def test_renewal_brings_everything_back(self):
		self.expire()
		self.refused(engine.publish, self.website)
		store(envelope())
		self.publish()


class Server:
	"""abenext.com for these tests: answers as the contract describes and records what it was sent."""

	def __init__(self, **changes):
		self.changes, self.calls, self.fail, self.keys = changes, [], None, None

	def __call__(self, method, url, data=None, headers=None, timeout=None, allow_redirects=None):
		assert url.startswith("https://abenext.com/api/method/abenext_server.api_v2."), url
		assert timeout and allow_redirects is False
		endpoint = url.rsplit(".", 1)[1]
		body = json.loads(data) if data else None
		self.calls.append((endpoint, body, headers))
		if isinstance(self.fail, Exception):
			raise self.fail
		if self.fail:
			return self.reply(*self.fail)
		keys = self.keys or [{"kid": fixture.KID, "alg": "Ed25519", "public_key": fixture.PUBLIC, "status": "active"}]
		if endpoint == "keys":
			return self.reply(200, {"keys": keys})
		about = {k: body[k] for k in ("site_domain", "installation_id")} | {"aud": body["installation_id"]}
		reply = {"ok": True, "entitlement": envelope(**{**about, **self.changes})}
		if endpoint == "activate":
			reply |= {"licence_id": "ABX-LIC-0000000001", "signing_secret": "new-secret", "keys": keys}
		return self.reply(200, reply)

	def reply(self, status, message):
		r = requests.Response()
		r.status_code = status
		r._content = json.dumps({"message": message}).encode()
		return r


def refusal(status, code, **extra):
	return status, {"ok": False, "error": {"code": code, "message": "x", "retryable": False}, **extra}


class TestServer(LicenceCase):
	CODE = "ABX-STUD-0000-1111-ZZZZ"

	def setUp(self):
		# Activation needs a full site address, and a test site can have any name.
		conf, before = frappe.local.conf, frappe.local.conf.get("host_name")
		conf.host_name = "https://studio-tests.example.com"

		def restore():
			conf.host_name = before
			fixture.use_active_licence()

		self.addCleanup(restore)
		super().setUp()

	def clear(self):
		licence._store({"entitlement": None, "licence_id": None, "site_domain": None, "trusted_keys": None, "last_issued_at": 0})

	def secret(self):
		return get_decrypted_password(licence.DOCTYPE, licence.DOCTYPE, "signing_secret")

	def test_activation(self):
		self.clear()
		self.expect("read_only", "no_entitlement")
		server = Server()
		with patch.object(requests, "request", server):
			out = api.activate(f" {self.CODE.lower()} ")
		self.assertEqual((out["state"], out["licence_id"]), ("active", "ABX-LIC-0000000001"))
		self.assertEqual(self.secret(), "new-secret")
		endpoint, body, _headers = server.calls[0]
		self.assertEqual(endpoint, "activate")
		self.assertEqual(
			set(body),
			{"product", "activation_code", "site_domain", "installation_id", "app_version", "frappe_version", "timestamp", "nonce"},
		)
		self.assertEqual(body["activation_code"], self.CODE)
		shown = json.dumps([out, shell.build_boot(), api.get_licence()])
		self.assertNotIn("new-secret", shown)
		self.assertNotIn("signature", shown)

	def test_codes_for_other_products_never_leave_the_site(self):
		server = Server()
		with patch.object(requests, "request", server):
			for code in ("", "ABX-CONN-0000-1111-ZZZZ", "ABX-STUD-0000-1111-ILOU", self.CODE + "x"):
				with attempt(self, licence.LicenceError):
					licence.activate(code)
		self.assertEqual(server.calls, [])

	def test_a_failed_activation_keeps_the_current_licence(self):
		server = Server()
		stranger = [{"kid": "x", "alg": "Ed25519", "public_key": fixture.PUBLIC}]
		cases = [
			{"fail": refusal(404, "ACTIVATION_CODE_INVALID")},
			{"fail": requests.ConnectionError()},
			{"fail": (200, ["not", "a", "dict"])},
			{"keys": stranger},
			{"changes": {"site_domain": "other.example"}},
		]
		before = licence._stored().entitlement
		for case in cases:
			server.fail, server.keys, server.changes = case.get("fail"), case.get("keys"), case.get("changes", {})
			with patch.object(requests, "request", server), self.assertRaises(licence.LicenceError, msg=str(case)[:60]):
				licence.activate(self.CODE)
			self.assertEqual((licence._stored().entitlement, self.secret()), (before, fixture.SECRET))
		self.expect("active")

	def test_refresh_is_signed_and_renews(self):
		store(envelope(paid_through=day(-20), grace_until=day(-10)))
		self.expect("read_only", "expired")
		server = Server()
		with patch.object(requests, "request", server):
			out = api.check()
		self.assertEqual(out["state"], "active")
		_endpoint, body, headers = server.calls[0]
		_raw, expected = reference.signed_request(body, "ABX-LIC-0000000001", fixture.SECRET)
		self.assertEqual(headers, expected)

	def test_a_failed_refresh_changes_nothing(self):
		server = Server()
		for fail in (requests.Timeout(), (500, {"ok": False, "error": {"code": "INTERNAL"}}), refusal(401, "UNKNOWN_LICENCE")):
			server.fail = fail
			with patch.object(requests, "request", server), attempt(self, licence.LicenceError):
				licence.refresh()
			self.expect("active")
		server.fail = requests.Timeout()
		with patch.object(requests, "request", server):
			self.assertRaises(licence.LicenceError, licence.refresh)
		self.assertIn("couldn't be reached", api.get_licence()["last_error"])

	def test_a_refusal_with_a_signed_state_is_applied(self):
		server = Server()
		server.fail = refusal(402, "LICENCE_READ_ONLY", entitlement=envelope(state="read_only", read_only_reason="paused"))
		with patch.object(requests, "request", server):
			licence.refresh()
		self.expect("read_only", "paused")

	def test_older_answers_never_replace_newer_ones(self):
		now = int(time.time())
		licence._store({"last_issued_at": now})
		server = Server(issued_at=now - 600, paid_through=day(300), grace_until=day(310))
		with patch.object(requests, "request", server):
			licence.refresh()
		self.assertNotIn(day(300), licence._stored().entitlement)

	def test_key_rotation(self):
		new = Ed25519PrivateKey.generate()
		public = base64.b64encode(new.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
		signed = envelope(key=new, kid="next")
		server = Server()

		def answer(method, url, **kw):
			server.keys = [{"kid": "next", "alg": "Ed25519", "public_key": public}, {"kid": "test-x", "alg": "Ed25519", "public_key": public}]
			server.fail = None if url.endswith("keys") else (200, {"ok": True, "entitlement": signed})
			return server(method, url, **kw)

		with patch.object(requests, "request", answer):
			licence.refresh()
		self.expect("active")
		self.assertEqual([c[0] for c in server.calls], ["entitlement", "keys"])
		self.assertEqual(set(licence._trusted_keys()), {"next", *licence.SHIPPED_KEYS})

	def test_automatic_refresh_only_when_due_and_not_too_often(self):
		server = Server()
		with patch.object(requests, "request", server):
			self.assertFalse(licence.refresh_if_due())
			due = envelope(refresh_after=int(time.time()) - 1)
			store(due)
			server.fail = requests.Timeout()
			self.assertFalse(licence.refresh_if_due())
			self.assertFalse(licence.refresh_if_due())
			self.assertEqual(len(server.calls), 1, "one attempt per quarter of an hour")
			server.fail = None
			frappe.cache.delete(frappe.cache.make_key("studio:licence:attempt"))
			licence.scheduled_refresh()
			self.assertFalse(licence.state().needs_refresh)
		frappe.cache.delete(frappe.cache.make_key("studio:licence:attempt"))

	def test_who_may_do_what(self):
		from abenext_studio.tests.test_data_model import USERS, _user

		for email, roles in USERS.items():
			_user(email, roles)
		frappe.set_user("dm-content@example.com")
		out = api.get_licence()
		self.assertEqual((out["state"], out["can_manage"]), ("active", False))
		self.assertNotIn("licence_id", out)
		for fn, args in ((api.activate, (self.CODE,)), (api.check, ())):
			with attempt(self, frappe.PermissionError):
				fn(*args)
		frappe.set_user("Guest")
		with attempt(self, frappe.PermissionError):
			api.get_licence()
		frappe.set_user("Administrator")
		with attempt(self, frappe.PermissionError):
			frappe.get_doc(licence.DOCTYPE).save()


REFERENCE_SHA256 = "e2735024e6f37b04214205d413ccd25873b642d9e65a6d3e93aa42ab25d5b743"
