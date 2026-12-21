"""Domain check (§17.4, R62): plain-words status of DNS, this site's domains, reachability and HTTPS."""

import datetime
import socket
import ssl
import tempfile
import threading
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from abenext_studio.engine import domains

SERVER = "203.0.113.10"  # documentation range, treated as public in the patched checks
ELSEWHERE = "198.51.100.7"


def fake_dns(table):
	return lambda host: {"addresses": table.get(host, []), "aliases": []}


def cert(names, days=60, issuer="Let's Encrypt"):
	exp = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days)).isoformat()
	return {"names": names, "issuer": issuer, "expires": exp}


class DomainCase(FrappeTestCase):
	def setUp(self):
		frappe.db.set_single_value("Studio Settings", "server_addresses", SERVER)
		patcher = patch.object(domains, "_public", lambda ip: not ip.startswith(("10.", "127.", "192.168.")))
		patcher.start()
		self.addCleanup(patcher.stop)
		conf = patch.dict(frappe.local.conf, {"domains": ["example.com", {"domain": "www.example.com"}]})
		conf.start()
		self.addCleanup(conf.stop)

	def tearDown(self):
		frappe.db.set_single_value("Studio Settings", "server_addresses", None)

	def run_check(self, dns, answer=None, domain="example.com"):
		def request(ip, host, path, tls, port=None):
			return (answer or {}).get(tls, {"status": None, "error": "refused"})

		with patch.object(domains, "resolve", fake_dns(dns)), patch.object(domains, "request", request):
			out = domains.check(domain)
		return out, {c["key"]: c for c in out["checks"]}

	def ours(self, c=None, cert_error=None):
		return {"status": 200, "body": f'{{"message":{{"studio":"{domains.fingerprint()}"}}}}', "cert": c, "cert_error": cert_error}


class TestDomainCheck(DomainCase):
	def test_all_set_up(self):
		out, c = self.run_check(
			{"example.com": [SERVER], "www.example.com": [SERVER]},
			{True: self.ours(cert(["example.com", "www.example.com"]))},
		)
		self.assertTrue(out["ok"], out["checks"])
		self.assertEqual([c[k]["status"] for k in ("dns", "site", "reach", "https", "variant")], ["ok"] * 5)
		self.assertIn("Let's Encrypt", c["https"]["detail"])

	def test_nothing_set_up_yet_explains_the_records(self):
		frappe.local.conf["domains"] = []
		out, c = self.run_check({}, domain="client.example")
		self.assertFalse(out["ok"])
		self.assertEqual((c["dns"]["status"], c["site"]["status"], c["reach"]["status"]), ("fail", "fail", "skip"))
		self.assertEqual(out["records"][0], {"type": "A", "name": "@", "value": SERVER, "for": "client.example"})
		self.assertEqual(out["records"][-1]["name"], "www")
		self.assertIn(f"bench setup add-domain client.example --site {frappe.local.site}", out["commands"])
		self.assertIn(f"sudo -H bench setup lets-encrypt {frappe.local.site} --custom-domain client.example", out["commands"])

	def test_points_to_another_server_or_partly(self):
		_out, c = self.run_check({"example.com": [ELSEWHERE]})
		self.assertEqual(c["dns"]["status"], "fail")
		self.assertIn(ELSEWHERE, c["dns"]["detail"])
		self.assertEqual(c["reach"]["status"], "fail", "another server answered, or nothing did")
		# A proxy in front of this server (Cloudflare): its addresses aren't ours, but this site answers.
		_out, c = self.run_check({"example.com": [ELSEWHERE]}, {True: self.ours(cert(["example.com"]))})
		self.assertEqual((c["dns"]["status"], c["reach"]["status"]), ("ok", "ok"))
		self.assertIn("proxy", c["dns"]["title"])
		_out, c = self.run_check({"example.com": [SERVER, ELSEWHERE]}, {True: self.ours(cert(["example.com"]))})
		self.assertEqual(c["dns"]["status"], "warn")

	def test_private_addresses_are_never_contacted(self):
		frappe.db.set_single_value("Studio Settings", "server_addresses", None)
		calls = []

		def request(*a, **k):
			calls.append(a)
			return {"status": 200}

		with patch.object(domains, "resolve", fake_dns({"example.com": ["127.0.0.1"]})), patch.object(domains, "request", request):
			out = domains.check("example.com")
		self.assertEqual(calls, [])
		self.assertEqual(out["checks"][0]["title"], "The domain points to a private address")

	def test_no_certificate_yet_but_http_reaches_the_site(self):
		_out, c = self.run_check({"example.com": [SERVER]}, {False: self.ours()})
		self.assertEqual((c["reach"]["status"], c["https"]["status"]), ("ok", "fail"))
		self.assertEqual(c["https"]["title"], "No HTTPS certificate yet")

	def test_wrong_certificate_and_expiring_certificate(self):
		_out, c = self.run_check({"example.com": [SERVER]}, {True: self.ours(cert(["other.example"]))})
		self.assertEqual(c["https"]["status"], "fail")
		self.assertIn("other.example", c["https"]["detail"])
		_out, c = self.run_check({"example.com": [SERVER]}, {True: self.ours(cert(["*.com", "example.com"], days=5))})
		self.assertEqual(c["https"]["status"], "warn")

	def test_another_site_answers(self):
		answer = {True: {"status": 200, "body": '{"message":{"studio":"someone-else"}}', "cert": cert(["example.com"])}}
		_out, c = self.run_check({"example.com": [SERVER]}, answer)
		self.assertEqual(c["reach"]["status"], "fail")
		self.assertEqual(c["reach"]["title"], "The server answers, but not with this site")

	def test_names_and_wildcards(self):
		self.assertEqual(domains.normalise(" https://WWW.Example.com/path "), "www.example.com")
		for bad in ("localhost", "127.0.0.1", "exa mple.com", "", "-x.com"):
			with self.assertRaises(domains.DomainError):
				domains.normalise(bad)
		self.assertTrue(domains._covers(["*.example.com"], "www.example.com"))
		self.assertFalse(domains._covers(["*.example.com"], "example.com"))
		self.assertFalse(domains._covers(["*.example.com"], "a.b.example.com"))
		self.assertEqual(domains.records("shop.example.com", [])[0]["name"], "shop")


class TestDomainApi(DomainCase):
	def test_only_the_websites_domain_and_only_publishers(self):
		from abenext_studio.api import domains as api
		from abenext_studio.tests.test_data_model import reset_website

		website = reset_website()
		frappe.db.set_value("Studio Website", website, "primary_domain", "example.com")
		with patch.object(domains, "resolve", fake_dns({})):
			self.assertEqual(api.check()["domain"], "example.com")
			self.assertEqual(api.check("www.example.com")["domain"], "www.example.com")
			with self.assertRaises(frappe.PermissionError):
				api.check("victim.example")
			frappe.set_user("Guest")
			try:
				with self.assertRaises(frappe.PermissionError):
					api.check()
				self.assertEqual(api.whoami(), {"studio": domains.fingerprint()})
			finally:
				frappe.set_user("Administrator")


class TestRequest(FrappeTestCase):
	"""The real HTTPS request against a local server with a self-signed certificate."""

	def test_reads_certificate_and_reports_the_trust_problem(self):
		from cryptography import x509
		from cryptography.hazmat.primitives import hashes, serialization
		from cryptography.hazmat.primitives.asymmetric import ec

		key = ec.generate_private_key(ec.SECP256R1())
		name = x509.Name([x509.NameAttribute(x509.oid.NameOID.COMMON_NAME, "example.com")])
		now = datetime.datetime.now(datetime.timezone.utc)
		crt = (
			x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
			.serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(days=30))
			.add_extension(x509.SubjectAlternativeName([x509.DNSName("example.com")]), critical=False)
			.sign(key, hashes.SHA256())
		)  # fmt: skip
		tmp = tempfile.mkdtemp()
		open(f"{tmp}/c.pem", "wb").write(crt.public_bytes(serialization.Encoding.PEM))
		open(f"{tmp}/k.pem", "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
		ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
		ctx.load_cert_chain(f"{tmp}/c.pem", f"{tmp}/k.pem")
		srv = socket.socket()
		srv.bind(("127.0.0.1", 0))
		srv.listen(2)
		port = srv.getsockname()[1]

		def serve():
			for _ in range(2):
				conn, _a = srv.accept()
				try:
					s = ctx.wrap_socket(conn, server_side=True)
					s.recv(4096)
					s.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{"message":{"studio":"x"}}')
					s.close()
				except (ssl.SSLError, OSError):
					conn.close()

		threading.Thread(target=serve, daemon=True).start()
		out = domains.request("127.0.0.1", "example.com", domains.WHOAMI, tls=True, port=port)
		srv.close()
		self.assertEqual(out["status"], 200)
		self.assertIn("self", out["cert_error"].lower())
		self.assertEqual(out["cert"]["names"], ["example.com"])
		self.assertIn('"studio":"x"', out["body"])
