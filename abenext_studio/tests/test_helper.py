"""The server helper (R105): what the desk tells it, the domain steps, updates on request, and the root script's own
checks, with nginx, certbot and bench simulated."""

import copy
import json
import os
import tempfile
from unittest.mock import patch

import frappe

from abenext_studio import host_helper
from abenext_studio.api import customers as customers_api
from abenext_studio.api import domains as api
from abenext_studio.engine import customers, helper, own_domain, signup
from abenext_studio.tests import test_own_domain

SERVER = test_own_domain.SERVER


class HelperCase(test_own_domain.TestConnect):
	"""Websites with domain requests, as in the own-domain tests, on a desk."""

	def setUp(self):
		super().setUp()
		frappe.db.delete(helper.LOG)
		self.start(patch.dict(frappe.local.conf, {"studio_signup_desk": 1, "studio_helper": 1}))
		self.start(patch.object(signup, "spares", lambda: self.spare_sites))
		self.spare_sites = ["spare-1"]
		self.kept = tempfile.mkdtemp()
		self.start(patch.object(helper, "_kept_path", lambda site: os.path.join(self.kept, f"{site}.json")))

	def tearDown(self):
		frappe.db.delete(helper.LOG)
		frappe.db.set_single_value(signup.SETTINGS, "update_requested_on", None)
		super().tearDown()


for _name in [n for n in dir(test_own_domain.TestConnect) if n.startswith("test")]:
	setattr(HelperCase, _name, None)  # the own-domain tests run once, in their own module


class TestPlan(HelperCase):
	def test_spares_and_domains_whose_dns_is_ready(self):
		frappe.db.set_single_value(signup.SETTINGS, "keep_spares", 3)
		self.assertEqual(helper.plan(), {"spares_needed": 2, "domains": [], "update": False, "delete": []})
		api.ask("shop.example")
		self.dns = {}
		self.assertEqual(helper.plan()["domains"], [], "not until the DNS points here")
		self.dns = {"shop.example": [SERVER], "www.shop.example": [SERVER]}
		self.assertEqual(helper.plan()["domains"], [{"domain": "shop.example", "site": self.site, "names": ["shop.example", "www.shop.example"]}])

	def test_only_a_system_manager_on_the_desk(self):
		frappe.set_user("Guest")
		with patch.dict(frappe.local.flags, {"in_test": False}), self.assertRaises(frappe.PermissionError):  # Frappe skips this check while tests run
			helper.plan()
		frappe.set_user("Administrator")
		with patch.dict(frappe.local.conf, {"studio_signup_desk": 0}), self.assertRaises(frappe.DoesNotExistError):
			helper.plan()


class TestDomainSteps(HelperCase):
	def test_prepare_then_finish(self):
		api.ask("shop.example")
		step = helper.domain_prepare("shop.example", self.site)
		self.assertEqual((step["ok"], step["names"]), (True, ["shop.example", "www.shop.example"]))
		self.assertTrue(step["webroot"].endswith(f"/{self.site}/public"))
		self.assertEqual(self.configs[self.site]["domains"], ["keep.example", "shop.example", "www.shop.example"])
		self.assertEqual(helper.domain_finish("shop.example", self.site), {"ok": True})
		config = self.configs[self.site]
		self.assertEqual(config["host_name"], "https://shop.example")
		self.assertEqual(config["domains"][1]["ssl_certificate"], "/etc/letsencrypt/live/shop.example/fullchain.pem")
		self.assertEqual(frappe.db.get_value(own_domain.DOCTYPE, {}, "status"), "Connected")
		self.assertEqual(helper.recent(1)[0]["ok"], 1)

	def test_undo_puts_everything_back(self):
		api.ask("shop.example")
		helper.domain_prepare("shop.example", self.site)
		helper.domain_undo("shop.example", self.site, "certbot failed")
		self.assertEqual(self.configs, self.first)
		self.assertEqual((helper.recent(1)[0]["ok"], helper.recent(1)[0]["message"]), (0, "certbot failed"))

	def test_site_names_are_checked_against_the_bench(self):
		self.assertTrue(helper.SITE.match("test_site"), "Frappe allows _ in site folder names")
		self.assertFalse(helper.SITE.match("../etc"))
		self.assertFalse(helper.SITE.match("-x"))

	def test_nothing_without_a_request_or_with_someone_elses_domain(self):
		self.assertFalse(helper.domain_prepare("shop.example", self.site)["ok"], "nobody asked for it")
		self.assertFalse(helper.domain_prepare("shop.example", "not-a-site.example")["ok"])
		api.ask("taken.example")
		self.dns["taken.example"] = [SERVER]
		self.assertIn("other.site", helper.domain_prepare("taken.example", self.site)["problem"])
		self.assertEqual(self.configs, self.first)
		self.assertFalse(helper.domain_finish("shop.example", self.site)["ok"], "nothing was prepared")


class TestUpdates(HelperCase):
	def test_the_button_asks_and_the_helper_clears_it(self):
		with patch.object(customers, "_found", lambda: {"at": None, "sites": {}}):
			out = customers_api.update_all()
			self.assertTrue(out["helper"]["update_requested_on"])
			self.assertTrue(helper.plan()["update"])
			helper.update_done(1)
			self.assertFalse(helper.plan()["update"])
			self.assertEqual(customers.overview()["helper"]["log"][0]["message"], "Every site is up to date.")
			with patch.dict(frappe.local.conf, {"studio_helper": 0}):
				self.assertIsNone(customers.overview()["helper"])
				with self.assertRaises(frappe.ValidationError):
					customers_api.update_all()


class TestRootScript(HelperCase):
	"""host_helper.py runs as root: every name and path it uses is checked there again."""

	def setUp(self):
		super().setUp()
		self.bench = tempfile.mkdtemp()
		os.makedirs(os.path.join(self.bench, "sites", "start.sites.example.com"))
		os.makedirs(os.path.join(self.bench, "sites", "shop-site.example.com", "public"))
		self.conf = {"bench": self.bench, "desk": "start.sites.example.com", "user": "frappe", "email": "host@example.com"}
		self.root_ran, self.desk_calls, self.answers = [], [], {}
		self.start(patch.object(host_helper, "root", lambda *c: self.root_ran.append(c) or True))
		self.start(patch.object(host_helper, "as_user", lambda conf, cmd, stdin=None, cwd=None: frappe._dict(returncode=0, stdout="", stderr="")))
		self.start(patch.object(host_helper, "desk", self.fake_desk))

	def fake_desk(self, conf, method, stdin=None, **kwargs):
		self.desk_calls.append((method, kwargs))
		if method == "drop_site":
			assert stdin == "pw\n", "the password goes through the pipe, never the command line"
		return self.answers.get(method, {"ok": True})

	def test_a_domain_is_connected_with_checked_commands_only(self):
		webroot = os.path.join(self.bench, "sites", "shop-site.example.com", "public")
		self.answers["domain_prepare"] = {"ok": True, "names": ["shop.example", "www.shop.example"], "webroot": webroot}
		host_helper.connect(self.conf, {"domain": "shop.example", "site": "shop-site.example.com"})
		certbot = [c for c in self.root_ran if c[0] == "certbot"][0]
		self.assertEqual(certbot[certbot.index("-w") + 1], os.path.realpath(webroot))
		self.assertIn("--email", certbot)
		self.assertEqual([m for m, _k in self.desk_calls], ["domain_prepare", "domain_finish"])

	def test_strange_names_or_folders_are_refused(self):
		for item in ({"domain": "shop.example; rm -rf /", "site": "shop-site.example.com"}, {"domain": "shop.example", "site": "../etc"}):
			with self.assertRaises(host_helper.Stop):
				host_helper.connect(self.conf, item)
		self.answers["domain_prepare"] = {"ok": True, "names": ["shop.example", "--deploy-hook=evil"], "webroot": "/etc"}
		host_helper.connect(self.conf, {"domain": "shop.example", "site": "shop-site.example.com"})
		self.assertFalse([c for c in self.root_ran if c[0] == "certbot"], "no certbot for a folder outside the site")
		self.assertEqual(self.desk_calls[-1][0], "domain_undo")

	def test_a_failed_certificate_is_undone(self):
		webroot = os.path.join(self.bench, "sites", "shop-site.example.com", "public")
		self.answers["domain_prepare"] = {"ok": True, "names": ["shop.example"], "webroot": webroot}
		with patch.object(host_helper, "root", lambda *c: c[0] != "certbot"):
			host_helper.connect(self.conf, {"domain": "shop.example", "site": "shop-site.example.com"})
		self.assertEqual([m for m, _k in self.desk_calls], ["domain_prepare", "domain_undo"])

	def test_deleting_passes_the_password_by_pipe_and_removes_certificates(self):
		self.answers["drop_site"] = {"ok": True, "certs": ["www.shop.example", "bad name; rm -rf /"]}
		with patch.object(host_helper, "db_password", return_value="pw"), patch.object(host_helper, "nginx", return_value=True) as nginx:
			host_helper.delete(self.conf, [{"site": "shop-site.example.com"}, {"site": "start.sites.example.com"}, {"site": "spare-0a"}, {"site": "../etc"}])
		self.assertEqual(self.desk_calls, [("drop_site", {"site": "shop-site.example.com"})], "never the desk, a spare or a strange name")
		self.assertEqual([c for c in self.root_ran if c[0] == "certbot"], [("certbot", "delete", "--non-interactive", "--cert-name", "www.shop.example")])
		nginx.assert_called_once()

	def test_the_password_file_must_be_roots_alone(self):
		path = os.path.join(self.bench, "pw")
		with open(path, "w") as f:
			f.write("secret\n")
		os.chmod(path, 0o644)
		with self.assertRaisesRegex(host_helper.Stop, "readable by root only"):
			host_helper.spares({**self.conf, "password_file": path}, 2)

	def test_settings_are_checked(self):
		path = os.path.join(self.bench, "helper.json")
		for bad in ({**self.conf, "desk": "elsewhere.example.com"}, {**self.conf, "studio_ref": "main; reboot"}, {**self.conf, "web": "x y"}):
			with open(path, "w") as f:
				json.dump(bad, f)
			with patch.object(host_helper, "CONF", path), self.assertRaises(host_helper.Stop):
				host_helper.load()
		with open(path, "w") as f:
			json.dump(self.conf, f)
		with patch.object(host_helper, "CONF", path):
			self.assertEqual(host_helper.load()["desk"], "start.sites.example.com")

	def test_update_builds_once_then_updates_every_site(self):
		ran = []
		self.conf.update({"web": "studio-bench-web:", "workers": "studio-bench-workers:", "studio_ref": "v0.2.0"})
		os.makedirs(os.path.join(self.bench, "sites", "spare-abc"))
		for site in ("start.sites.example.com", "shop-site.example.com", "spare-abc"):
			open(os.path.join(self.bench, "sites", site, "site_config.json"), "w").write("{}")
		with patch.object(host_helper, "as_user", lambda conf, cmd, stdin=None, cwd=None: ran.append(cmd) or frappe._dict(returncode=0, stdout="", stderr="")):
			host_helper.update(self.conf)
		self.assertIn("git checkout --detach v0.2.0", ran[0], "a release tag as it is")
		self.assertEqual(sum("upgrade.run" in c for c in ran), 3, "every site, spares too")
		self.assertIn(("supervisorctl", "signal", "HUP", "studio-bench-web:"), self.root_ran)
		self.assertEqual(self.desk_calls[-1], ("update_done", {"ok": 1, "problem": None}))
		ran.clear()
		with patch.object(host_helper, "as_user", lambda conf, cmd, stdin=None, cwd=None: ran.append(cmd) or frappe._dict(returncode=1 if "yarn" in cmd else 0, stdout="", stderr="no network")):
			host_helper.update({**self.conf, "studio_ref": "main"})
		self.assertIn("origin/main", ran[0], "a branch from GitHub")
		self.assertFalse(any("upgrade.run" in c for c in ran), "no site is touched when the build fails")
		self.assertEqual(self.desk_calls[-1][1]["ok"], 0)
