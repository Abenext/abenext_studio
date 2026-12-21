"""Domain check: is the website's address set up to reach this site, over HTTPS? (§17.4, R62)

Studio never changes DNS, nginx or certificates. It looks, reports in plain words, and shows the records and
the commands an administrator runs:

1. DNS: the domain (and its www variant) resolves, and to this server's addresses when they're known.
2. This site: the domain is the site's own name or one of the domains added to it (site_config "domains").
3. Reaches this site: a request to the domain answers with this site's fingerprint (`api.domains.whoami`), which
   proves DNS, the web server and the domain mapping together.
4. HTTPS: a certificate that is valid, covers the domain and isn't about to expire.

Only the website's own primary domain and its www/bare variant are checked, and never at a private, loopback or
reserved address, so the check can't be used to probe other hosts or the server's own network.
"""

import hashlib
import hmac
import ipaddress
import re
import socket
import ssl
from datetime import datetime, timezone

import frappe
from frappe import _

TIMEOUT = 5
HOSTNAME = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
WHOAMI = "/api/method/abenext_studio.api.domains.whoami"
EXPIRY_WARNING_DAYS = 14


class DomainError(frappe.ValidationError):
	pass


def normalise(domain: str) -> str:
	d = (domain or "").strip().lower().rstrip(".")
	d = re.sub(r"^https?://", "", d).split("/")[0]
	if not HOSTNAME.match(d):
		raise DomainError(_("{0} isn't a domain name. Use a name like example.com or www.example.com.").format(domain))
	return d


def variant(domain: str) -> str:
	"""www.example.com ↔ example.com"""
	return domain[4:] if domain.startswith("www.") else f"www.{domain}"


def fingerprint() -> str:
	"""Identifies this site without revealing anything about it."""
	key = (frappe.local.conf.get("encryption_key") or frappe.local.site).encode()
	return hmac.new(key, f"studio-domain:{frappe.local.site}".encode(), hashlib.sha256).hexdigest()[:24]


def site_domains() -> list[str]:
	out = [frappe.local.site.lower()]
	for d in frappe.local.conf.get("domains") or []:
		name = (d.get("domain") if isinstance(d, dict) else d) or ""
		if name:
			out.append(name.lower())
	return out


def server_addresses() -> list[str]:
	"""This server's public addresses: Studio Settings, else what the site's own name resolves to."""
	listed = frappe.db.get_single_value("Studio Settings", "server_addresses") or ""
	found = []
	for line in re.split(r"[\s,]+", listed):
		try:
			found.append(str(ipaddress.ip_address(line.strip())))
		except ValueError:
			continue
	if found:
		return found
	if HOSTNAME.match(frappe.local.site):
		return [a for a in resolve(frappe.local.site)["addresses"] if _public(a)]
	return []


# ---------------------------------------------------------------- network (patched in tests)


def resolve(host: str) -> dict:
	"""{"addresses": [...], "aliases": [...]} — aliases show a CNAME chain."""
	addresses, aliases = [], []
	try:
		_name, aliases, _v4 = socket.gethostbyname_ex(host)
	except OSError:
		pass
	try:
		for info in socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP):
			if info[4][0] not in addresses:
				addresses.append(info[4][0])
	except OSError:
		pass
	return {"addresses": addresses, "aliases": aliases}


def request(ip: str, host: str, path: str, tls: bool, port: int | None = None) -> dict:
	"""GET path from ip, presenting host (SNI and Host header). Returns status, body and certificate details."""
	out = {"status": None, "body": "", "cert": None, "cert_error": None}
	family = socket.AF_INET6 if ":" in ip else socket.AF_INET
	raw = socket.socket(family, socket.SOCK_STREAM)
	raw.settimeout(TIMEOUT)
	try:
		port = port or (443 if tls else 80)
		raw.connect((ip, port))
		sock = raw
		if tls:
			ctx = ssl.create_default_context()
			try:
				sock = ctx.wrap_socket(raw, server_hostname=host)
			except ssl.SSLCertVerificationError as e:
				out["cert_error"] = e.verify_message or str(e)
				raw.close()
				raw = socket.create_connection((ip, port), timeout=TIMEOUT)
				loose = ssl.create_default_context()
				loose.check_hostname, loose.verify_mode = False, ssl.CERT_NONE
				sock = loose.wrap_socket(raw, server_hostname=host)
			out["cert"] = _cert_details(sock)
		sock.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: abenext-studio-domain-check\r\nConnection: close\r\n\r\n".encode())
		data = b""
		while len(data) < 65536:
			chunk = sock.recv(8192)
			if not chunk:
				break
			data += chunk
		head, _sep, body = data.partition(b"\r\n\r\n")
		first = head.split(b"\r\n", 1)[0].decode("latin-1")
		out["status"] = int(first.split()[1]) if len(first.split()) > 1 else None
		out["body"] = body.decode("utf-8", "replace")
		out["location"] = next(
			(line.split(b":", 1)[1].strip().decode("latin-1") for line in head.split(b"\r\n") if line.lower().startswith(b"location:")),
			None,
		)
	except (OSError, ValueError) as e:
		out["error"] = str(e) or e.__class__.__name__
	finally:
		raw.close()
	return out


def _cert_details(sock) -> dict | None:
	der = sock.getpeercert(binary_form=True)
	if not der:
		return None
	try:
		from cryptography import x509

		cert = x509.load_der_x509_certificate(der)
		try:
			names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
		except x509.ExtensionNotFound:
			names = []
		issuer = cert.issuer.get_attributes_for_oid(x509.oid.NameOID.ORGANIZATION_NAME)
		expires = getattr(cert, "not_valid_after_utc", None) or cert.not_valid_after.replace(tzinfo=timezone.utc)
		return {"names": names, "issuer": issuer[0].value if issuer else None, "expires": expires.isoformat()}
	except Exception:
		return None


# ---------------------------------------------------------------- the check


def _public(ip: str) -> bool:
	try:
		return ipaddress.ip_address(ip).is_global
	except ValueError:
		return False


def _covers(names: list[str], host: str) -> bool:
	for n in names:
		n = n.lower()
		if n == host or (n.startswith("*.") and host.count(".") == n.count(".") and host.endswith(n[1:])):
			return True
	return False


def _item(key, status, title, detail="", **extra):
	return {"key": key, "status": status, "title": title, "detail": detail, **extra}


def check(domain: str) -> dict:
	domain = normalise(domain)
	other = variant(domain)
	expected = server_addresses()
	site = frappe.local.site
	checks = []

	# 1. DNS
	dns = resolve(domain)
	addrs = dns["addresses"]
	public = [a for a in addrs if _public(a)]
	if not addrs:
		checks.append(_item("dns", "fail", _("The domain doesn't point anywhere yet"),
			_("Add the DNS records below at your domain registrar or DNS provider. Changes can take from a few minutes to a day to reach everyone.")))  # fmt: skip
	elif not public:
		checks.append(_item("dns", "fail", _("The domain points to a private address"),
			_("{0} resolves to {1}, which visitors on the internet can't reach.").format(domain, ", ".join(addrs))))  # fmt: skip
	elif expected and not set(public) & set(expected):
		checks.append(_item("dns", "fail", _("The domain points to another server"),
			_("{0} resolves to {1}; this server is {2}. Change the DNS records below.").format(domain, ", ".join(public), ", ".join(expected))))  # fmt: skip
	elif expected and set(public) - set(expected):
		checks.append(_item("dns", "warn", _("Some of the domain's addresses are another server's"),
			_("{0} resolves to {1}; only {2} is this server. Remove the other records, or some visitors reach the wrong server.").format(domain, ", ".join(public), ", ".join(expected))))  # fmt: skip
	else:
		via = _(" (through {0})").format(" → ".join(dns["aliases"])) if dns["aliases"] else ""
		checks.append(_item("dns", "ok", _("The domain points to this server"), ", ".join(public) + via))

	# 2. the domain belongs to this site
	if domain in site_domains():
		checks.append(_item("site", "ok", _("The domain is added to this site"), site))
	else:
		checks.append(_item("site", "fail", _("The domain isn't added to this site yet"),
			_("Run the server commands below so the web server sends {0} to this site.").format(domain)))  # fmt: skip

	# 3 and 4. reach the site over HTTPS (and HTTP when there's no certificate yet)
	reached, https = None, None
	# This server's address when the domain has it; otherwise the domain's own public address, which may be a
	# proxy or CDN in front of this server (Cloudflare): the fingerprint answer decides.
	target = next((a for a in public if a in expected), None) or (public[0] if public else None)
	if target:
		https = request(target, domain, WHOAMI, tls=True)
		reached = https if https.get("status") else request(target, domain, WHOAMI, tls=False)
		if reached.get("status") in (301, 302, 307, 308) and not https.get("status"):
			reached = {**reached, "redirect_only": True}
	if not target:
		checks.append(_item("reach", "skip", _("Reaching this site: checked once the domain points here")))
	elif fingerprint() in (reached.get("body") or ""):
		checks.append(_item("reach", "ok", _("Visitors reach this site"), _("{0} answers as {1}.").format(domain, site)))
		if checks[0]["status"] == "fail":  # none of its addresses is ours, yet this site answered
			checks[0] = _item("dns", "ok", _("The domain reaches this server through a proxy"),
				_("{0} resolves to {1}, a proxy or CDN in front of this server (for example Cloudflare).").format(domain, ", ".join(public)))  # fmt: skip
	elif reached.get("redirect_only"):
		checks.append(_item("reach", "warn", _("The domain only redirects (no HTTPS yet)"),
			_("HTTP sends visitors to {0}. Set up the certificate below.").format(reached.get("location") or "HTTPS")))  # fmt: skip
	elif reached.get("status"):
		checks.append(_item("reach", "fail", _("The server answers, but not with this site"),
			_("The web server doesn't send {0} to {1}. Run the server commands below.").format(domain, site)))  # fmt: skip
	else:
		checks.append(_item("reach", "fail", _("The server didn't answer"),
			_("Nothing answered on ports 443 or 80 ({0}). Check the firewall and that the web server is running.").format(reached.get("error") or _("no response"))))  # fmt: skip

	cert = (https or {}).get("cert")
	if not target:
		checks.append(_item("https", "skip", _("HTTPS: checked once the domain points here")))
	elif not (https or {}).get("status") and not cert:
		checks.append(_item("https", "fail", _("No HTTPS certificate yet"),
			_("Get a free certificate with the last server command below. The domain must point here first.")))  # fmt: skip
	elif https.get("cert_error") or (cert and not _covers(cert["names"], domain)):
		checks.append(_item("https", "fail", _("The certificate doesn't fit this domain"),
			https.get("cert_error") or _("It covers {0}.").format(", ".join(cert["names"]) or _("other names"))))  # fmt: skip
	else:
		expires = datetime.fromisoformat(cert["expires"]) if cert else None
		days = (expires - datetime.now(timezone.utc)).days if expires else None
		detail = _("{0}, expires {1}").format(cert.get("issuer") or _("Valid"), expires.date().isoformat()) if expires else ""
		if days is not None and days < EXPIRY_WARNING_DAYS:
			checks.append(_item("https", "warn", _("The certificate expires in {0} days").format(days),
				detail + ". " + _("Let's Encrypt certificates renew on their own when the renewal job runs; check it.")))  # fmt: skip
		else:
			checks.append(_item("https", "ok", _("HTTPS is working"), detail))

	# the www or bare variant: advisory
	other_dns = resolve(other)
	if other_dns["addresses"]:
		checks.append(_item("variant", "ok", _("{0} is set up too").format(other), ", ".join(other_dns["addresses"])))
	else:
		checks.append(_item("variant", "warn", _("{0} doesn't point anywhere").format(other),
			_("Visitors who type it see an error. Add its record below and add it to the site too.")))  # fmt: skip

	ok = all(c["status"] == "ok" for c in checks if c["key"] != "variant")
	return {
		"domain": domain,
		"site": site,
		"ok": ok,
		"checked_at": frappe.utils.now(),
		"checks": checks,
		"records": records(domain, expected),
		"commands": commands(domain, site),
	}


def records(domain: str, addresses: list[str]) -> list[dict]:
	bare = variant(domain) if domain.startswith("www.") else domain
	host = "@" if bare.count(".") == 1 else bare.split(".")[0]
	value_v4 = next((a for a in addresses if ":" not in a), None)
	value_v6 = next((a for a in addresses if ":" in a), None)
	out = [{"type": "A", "name": host, "value": value_v4 or _("this server's IPv4 address"), "for": bare}]
	if value_v6:
		out.append({"type": "AAAA", "name": host, "value": value_v6, "for": bare})
	out.append({"type": "CNAME", "name": "www" if host == "@" else f"www.{host}", "value": bare, "for": f"www.{bare}"})
	return out


def commands(domain: str, site: str) -> list[str]:
	cmds = []
	for d in dict.fromkeys([domain, variant(domain)]):
		if d != site:
			cmds.append(f"bench setup add-domain {d} --site {site}")
	cmds += ["bench setup nginx", "sudo systemctl reload nginx"]
	for d in dict.fromkeys([domain, variant(domain)]):
		if d == site:
			cmds.append(f"sudo -H bench setup lets-encrypt {site}")
		else:
			cmds.append(f"sudo -H bench setup lets-encrypt {site} --custom-domain {d}")
	return cmds
