"""A website's own domain (R99): the customer's request, and the owner's command, with nginx and certbot simulated.
e2e/own_domain_check.py runs the command with the real ones."""

import copy
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime

from abenext_studio import domain as commands
from abenext_studio.api import domains as api
from abenext_studio.engine import domains, mail, own_domain, signup

SERVER, OTHER = "203.0.113.10", "198.51.100.7"


class DomainCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.delete(own_domain.DOCTYPE)
		self.dns, self.mails = {}, []
		self.addresses = [SERVER]
		self.start(patch.object(domains, "resolve", lambda h: {"addresses": self.dns.get(h, []), "aliases": []}))
		self.start(patch.object(domains, "server_addresses", lambda: self.addresses))
		self.start(patch.object(mail, "can_send", lambda: True))
		self.start(patch.object(mail, "send", lambda *a, **k: self.mails.append(a)))
		self.start(patch.dict(frappe.local.conf, {"studio_host_email": "host@example.com", "domains": [], "dns_multitenant": 1}))

	def start(self, p):
		p.start()
		self.addCleanup(p.stop)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete(own_domain.DOCTYPE)
		frappe.db.commit()

	def states(self, domain="shop.example"):
		return [n["state"] for n in own_domain.names(domain)]


class TestRequest(DomainCase):
	def test_dns_in_plain_words(self):
		self.assertEqual(self.states(), ["missing", "missing"])
		self.dns = {"shop.example": [SERVER, OTHER], "www.shop.example": [OTHER]}
		self.assertEqual(self.states(), ["mixed", "elsewhere"])
		self.dns = {"shop.example": [SERVER]}
		self.assertEqual(self.states(), ["ok", "missing"])
		self.addresses = []
		self.assertEqual(self.states(), ["unknown", "missing"])

	def test_the_host_hears_about_it_once_when_its_ready(self):
		r = api.ask("https://Shop.example/")
		self.assertEqual((r["request"]["domain"], r["request"]["status"]), ("shop.example", "Waiting for DNS"))
		self.assertEqual([(x["type"], x["value"]) for x in r["records"]], [("A", SERVER), ("CNAME", "shop.example")])
		own_domain.watch()
		self.assertEqual(self.mails, [])
		self.dns = {"shop.example": [SERVER]}
		own_domain.watch()
		self.assertEqual(api.look()["request"]["status"], "Ready")
		self.assertEqual([m[0] for m in self.mails], ["host@example.com"])
		self.assertIn("abenext_studio.domain.connect", self.mails[0][2][2])
		self.dns = {}
		self.assertEqual(api.look()["request"]["status"], "Waiting for DNS")

	def test_one_request_at_a_time(self):
		api.ask("shop.example")
		api.ask("shop.example")
		self.assertEqual(frappe.db.count(own_domain.DOCTYPE), 1)
		api.ask("other.example")
		self.assertEqual(own_domain.open_request().domain, "other.example")
		self.assertIsNone(api.withdraw()["request"])

	def test_old_requests_arent_watched(self):
		api.ask("shop.example")
		frappe.db.sql("update `tabStudio Domain Request` set creation = %s", add_days(now_datetime(), -61))
		self.dns = {"shop.example": [SERVER]}
		own_domain.watch()
		self.assertEqual(own_domain.open_request().status, "Waiting for DNS")

	def test_what_cant_be_asked_for(self):
		frappe.local.conf["domains"] = ["mine.example"]
		for wrong in ("", "localhost", "shop.example'; rm", "10.0.0.1", "mine.example", f"x.{frappe.local.site}"):
			with self.assertRaises(frappe.ValidationError, msg=wrong):
				api.ask(wrong)
			frappe.clear_messages()

	def test_who_may(self):
		frappe.set_user("Guest")
		for call in (api.get_state, api.look, api.withdraw, lambda: api.ask("shop.example")):
			self.assertRaises(frappe.PermissionError, call)


class TestConnect(DomainCase):
	def setUp(self):
		super().setUp()
		self.site = frappe.local.site
		self.configs = {self.site: {"db_name": "a", "host_name": f"https://{self.site}", "ssl_certificate": "/x", "domains": ["keep.example"]}, "other.site": {"db_name": "b", "domains": [{"domain": "taken.example"}]}}
		self.first = copy.deepcopy(self.configs)
		self.ran, self.fail = [], None
		self.start(patch.object(signup, "_config", lambda s: copy.deepcopy(self.configs.get(s, {}))))
		self.start(patch.object(signup, "_write_config", lambda s, c: self.configs.__setitem__(s, copy.deepcopy(c))))
		self.start(patch.object(commands, "_all_sites", lambda: list(self.configs)))
		self.start(patch.object(commands, "_in", lambda site, fn, *a: fn(*a) if site == self.site else None))
		self.start(patch.object(commands, "_run", self.run_))
		self.start(patch.object(commands.shutil, "which", lambda t: f"/bin/{t}"))
		self.checks = []
		self.start(patch.object(domains, "check", lambda d: {"checks": self.checks.pop() if self.checks else []}))
		self.start(patch.object(commands, "PAUSE", 0))
		self.start(patch.object(own_domain, "set_main", lambda *a, **k: None))
		self.dns = {"shop.example": [SERVER], "www.shop.example": [SERVER]}

	def run_(self, *command):
		self.ran.append(" ".join(command))
		return not (self.fail and self.fail(self.ran))

	def test_connect(self):
		api.ask("shop.example")
		self.checks = [[{"key": "https", "status": "fail", "title": "Old", "detail": ""}]] * 2  # nginx is still switching
		out = commands.connect("shop.example")
		self.assertEqual(out, {"connected": True, "site": self.site, "addresses": ["shop.example", "www.shop.example"]})
		config = self.configs[self.site]
		cert = {"ssl_certificate": "/etc/letsencrypt/live/shop.example/fullchain.pem", "ssl_certificate_key": "/etc/letsencrypt/live/shop.example/privkey.pem"}
		self.assertEqual(config["domains"], ["keep.example", {"domain": "shop.example", **cert}, {"domain": "www.shop.example", **cert}])
		self.assertEqual((config["host_name"], config["ssl_certificate"]), ("https://shop.example", "/x"))
		self.assertEqual([c.split()[1] for c in self.ran], ["setup", "nginx", "systemctl", "certbot", "setup", "nginx", "systemctl"])
		self.assertIn("--email host@example.com", self.ran[3])
		self.assertIn("-d shop.example -d www.shop.example", self.ran[3])
		self.assertNotIn("stop", " ".join(self.ran))
		self.assertEqual(frappe.db.get_value(own_domain.DOCTYPE, {}, "status"), "Connected")
		self.assertEqual(self.configs["other.site"], self.first["other.site"])
		out = commands.disconnect("www.shop.example")
		self.assertTrue(out["disconnected"])
		self.assertEqual(self.configs, self.first)
		self.assertIsNone(api.get_state()["request"])

	def test_what_stays_wrong_is_said(self):
		api.ask("shop.example")
		self.checks = [[{"key": "reach", "status": "fail", "title": "No answer", "detail": "Firewall?"}]] * 9
		self.assertEqual(commands.connect("shop.example")["look_at"], ["No answer. Firewall?"])

	def test_www_is_left_out_when_it_points_elsewhere(self):
		self.dns["www.shop.example"] = [OTHER]
		api.ask("shop.example")
		out = commands.connect("shop.example")
		self.assertEqual(out["addresses"], ["shop.example"])
		self.assertIn("www.shop.example isn't included", out["note"])
		self.assertNotIn("www.", self.ran[3])
		self.dns["www.shop.example"] = [SERVER]
		out = commands.connect("shop.example")  # once it's right, the same command adds it
		self.assertEqual(out["addresses"], ["shop.example", "www.shop.example"])
		self.assertEqual(len(self.configs[self.site]["domains"]), 3)

	def test_every_failure_puts_everything_back(self):
		api.ask("shop.example")
		for step in ("nginx -t", "certbot", "systemctl reload nginx"):
			self.ran, failed = [], []

			def fail(ran, step=step, failed=failed):
				if step in ran[-1] and not failed:
					failed.append(1)
					return True

			self.fail = fail
			out = commands.connect("shop.example")
			self.assertFalse(out["connected"], step)
			self.assertEqual(self.configs, self.first, step)
			self.assertEqual(own_domain.open_request().status, "Ready")
			if step == "nginx -t":
				self.assertNotIn("reload", self.ran[2])  # a refused configuration is never loaded

	def test_what_it_refuses(self):
		def problem(*a, **k):
			out = commands.connect(*a, **k)
			self.assertFalse(out["connected"])
			return out["problem"]

		self.assertIn("No website", problem("shop.example"))
		self.assertIn("isn't a domain", problem("shop.example; reboot"))
		api.ask("shop.example")
		self.assertIn("email address", problem("shop.example", email="x' y"))
		self.dns["shop.example"] = [OTHER]
		self.assertIn("another server", problem("shop.example"))
		self.dns["taken.example"] = self.dns["www.taken.example"] = [SERVER]
		api.ask("www.taken.example")
		self.assertIn("belongs to other.site", problem("www.taken.example"))
		with patch.object(commands, "requests", lambda: [{"domain": "d.example", "site": s} for s in ("a", "b")]):
			self.assertIn("More than one", problem("d.example"))
		frappe.local.conf["dns_multitenant"] = 0
		self.assertIn("dns_multitenant", problem("shop.example"))
		self.assertEqual((self.ran, self.configs), ([], self.first))
		self.assertFalse(commands.disconnect("nobody.example")["disconnected"])


class TestMainAddress(FrappeTestCase):
	def test_it_changes_without_a_licence_too(self):
		from abenext_studio.licensing import licence
		from abenext_studio.tests import licence_for_tests as fixture
		from abenext_studio.tests.test_start import clear

		frappe.set_user("Administrator")
		clear()
		from abenext_studio.api.website import create_website

		create_website("Shop", "own-domain-test")
		main = lambda: frappe.db.get_value("Studio Website", {}, "primary_domain")  # noqa: E731
		try:
			own_domain.set_main("shop.example")
			self.assertEqual(main(), "shop.example")
			licence._store({"entitlement": None})
			own_domain.set_main("www.shop.example")
			self.assertEqual(main(), "www.shop.example")
			own_domain.set_main(None, only_if="other.example")
			self.assertEqual(main(), "www.shop.example")
			own_domain.set_main(None, only_if="www.shop.example")
			self.assertFalse(main())
		finally:
			fixture.use_active_licence()
			clear()
