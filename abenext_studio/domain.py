"""Commands for the server's owner: connect a customer's own domain (docs/deployment/own-domain.md).

    bench --site <any site with Studio> execute abenext_studio.domain.requests
    bench --site <any site with Studio> execute abenext_studio.domain.connect --kwargs "{'domain': 'example.com'}"
    bench --site <any site with Studio> execute abenext_studio.domain.disconnect --kwargs "{'domain': 'example.com'}"

`connect` only uses what the bench uses anyway: `bench setup nginx`, certbot, and a reload of nginx. The proof for the
certificate is a file that nginx already serves from the site's public folder, so nginx never stops and other websites
stay online. nginx is only reloaded after its own test; if a step fails, everything is put back.
"""

import os
import re
import shutil
import subprocess
import time

import frappe

from abenext_studio.engine import domains, own_domain, signup

TRIES, PAUSE = 5, 2
CERTS = "/etc/letsencrypt/live"
EMAIL = re.compile(r"^[^\s@'\"]+@[^\s@'\"]+\.[^\s@'\"]+$")


class Stop(Exception):
	"""A step didn't work. The text is for the person at the terminal."""


# ---------------------------------------------------------------- helpers


def _in(site: str, fn, *args):
	"""Run something inside another site of this bench."""
	here = frappe.local.site
	if site == here:
		out = fn(*args)
		frappe.db.commit()
		return out
	frappe.db.commit()
	frappe.destroy()
	try:
		frappe.init(site=site)
		frappe.connect()
		frappe.set_user("Administrator")
		out = fn(*args)
		frappe.db.commit()
		return out
	finally:
		frappe.destroy()
		frappe.init(site=here)
		frappe.connect()
		frappe.set_user("Administrator")


def _all_sites() -> list[str]:
	base = signup._sites()
	return sorted(n for n in os.listdir(base) if signup._config(n).get("db_name") and not n.startswith("spare-"))


def _names_of(site: str) -> set[str]:
	config = signup._config(site)
	listed = [d.get("domain") if isinstance(d, dict) else d for d in config.get("domains") or []]
	return {site.lower(), *(str(d).lower() for d in listed if d)}


def _open(site: str) -> dict | None:
	if "abenext_studio" not in frappe.get_installed_apps() or not frappe.db.table_exists(own_domain.DOCTYPE):
		return None
	doc = own_domain.open_request()
	if not doc:
		return None
	website = frappe.db.get_value("Studio Website", {}, "website_name")
	return {"domain": doc.domain, "site": site, "website": website, "asked_by": doc.requested_by, "asked_on": str(doc.creation)[:16], "status": doc.status}


def _run(*command: str) -> bool:
	"""In the bench's folder, with its output on the terminal. sudo may ask for the password there."""
	print("\n$ " + " ".join(command), flush=True)
	return subprocess.run(command, cwd=os.path.dirname(signup._sites())).returncode == 0


def _nginx():
	if not _run("bench", "setup", "nginx", "--yes"):
		raise Stop("bench couldn't write the nginx configuration.")
	if not _run("sudo", "nginx", "-t"):
		raise Stop("nginx refuses the new configuration, so it wasn't loaded. The lines above say why.")
	if not _run("sudo", "systemctl", "reload", "nginx"):
		raise Stop("nginx couldn't be reloaded.")


def _put_back(site: str, config: dict):
	signup._write_config(site, config)
	try:
		_nginx()
		print("\nEverything is as it was before.")
	except Stop as e:
		print(f"\nThe site's settings are as before, but nginx needs a look: {e}")


def _without(listed, names) -> list:
	return [d for d in listed or [] if (d.get("domain") if isinstance(d, dict) else d) not in names]


# ---------------------------------------------------------------- commands


def requests() -> list[dict]:
	"""Domains that customers of this bench are waiting for."""
	frappe.only_for("System Manager")
	found = [_in(site, _open, site) for site in _all_sites()]
	return [r for r in found if r]


def connect(domain: str, email: str | None = None, site: str | None = None) -> dict:
	"""`email`: where Let's Encrypt warns you about certificates; else `studio_host_email` from the config."""
	frappe.only_for("System Manager")
	try:  # plain answers instead of errors: `bench execute` hides an error behind another one
		return _connect(domains.normalise(domain), email or frappe.conf.get("studio_host_email"), site)
	except (Stop, domains.DomainError) as e:
		return {"connected": False, "problem": str(e)}


def _connect(domain: str, email: str | None, site: str | None) -> dict:
	if not frappe.conf.get("dns_multitenant"):
		raise Stop("This bench doesn't choose sites by name yet. Run: bench config dns_multitenant on")
	if email and not EMAIL.match(email):
		raise Stop(f"{email} isn't an email address.")
	missing = [tool for tool in ("bench", "certbot", "sudo") if not shutil.which(tool)]
	if missing:
		raise Stop(f"Not installed, or not in this user's PATH: {', '.join(missing)}.")
	waiting = [r for r in requests() if r["domain"] == domain and site in (None, r["site"])]
	if not waiting:  # again for a connected domain: adds its www form once that points here
		waiting = [{"site": s} for s in _all_sites() if domain in _names_of(s) - {s.lower()} and site in (None, s)]
	if not waiting:
		raise Stop(f"No website on this bench is waiting for {domain}. The customer asks for it in Studio, under Publish & domains.")
	if len(waiting) > 1:
		raise Stop(f"More than one website asked for {domain}: {', '.join(r['site'] for r in waiting)}. Find out whose it is, then add 'site'.")
	site = waiting[0]["site"]
	both = {domain, domains.variant(domain)}
	for other in _all_sites():
		if other != site and _names_of(other) & both:
			raise Stop(f"{domain} already belongs to {other}.")
	found = _in(site, own_domain.names, domain)
	if found[0]["state"] != "ok":
		raise Stop(f"{domain}: {found[0]['text']}")
	wanted = [n["name"] for n in found if n["state"] == "ok"]

	before = signup._config(site)
	rest = _without(before.get("domains"), both)
	try:
		signup._write_config(site, {**before, "domains": [*rest, *wanted]})
		_nginx()
		account = ["--email", email] if email else ["--register-unsafely-without-email"]
		public = os.path.join(signup._sites(), site, "public")
		if not _run(
			"sudo", "certbot", "certonly", "--non-interactive", "--agree-tos", *account, "--webroot", "-w", public,
			"--cert-name", domain, "--keep-until-expiring", "--expand", "--deploy-hook", "systemctl reload nginx",
			*[part for name in wanted for part in ("-d", name)],
		):  # fmt: skip
			raise Stop("The certificate couldn't be made. The lines above say why.")
		cert = {"ssl_certificate": f"{CERTS}/{domain}/fullchain.pem", "ssl_certificate_key": f"{CERTS}/{domain}/privkey.pem"}
		signup._write_config(site, {**before, "domains": [*rest, *({"domain": n, **cert} for n in wanted)], "host_name": f"https://{domain}"})
		_nginx()
	except Stop:
		_put_back(site, before)
		raise
	_in(site, own_domain.finish, domain)
	out = {"connected": True, "site": site, "addresses": wanted}
	for _attempt in range(TRIES):  # just after a reload, nginx still answers a little with what it had before
		time.sleep(PAUSE)
		check = _in(site, domains.check, domain)
		left = [f"{c['title']}. {c['detail']}" for c in check["checks"] if c["status"] in ("fail", "warn") and c["key"] != "variant"]
		if not left:
			break
	if left:
		out["look_at"] = left
	if len(wanted) == 1:
		out["note"] = f"{domains.variant(domain)} isn't included: {found[1]['text']} Once that's right, run this command again."
	return out


def disconnect(domain: str) -> dict:
	frappe.only_for("System Manager")
	try:
		domain = domains.normalise(domain)
		both = {domain, domains.variant(domain)}
		sites = [s for s in _all_sites() if (_names_of(s) - {s.lower()}) & both]
		if not sites:
			raise Stop(f"{domain} isn't connected to a site of this bench.")
		site = sites[0]
		before = signup._config(site)
		config = {**before, "domains": _without(before.get("domains"), both)}
		if re.sub(r"^https?://", "", str(before.get("host_name") or "")) in both:
			config["host_name"] = f"{'https' if before.get('ssl_certificate') else 'http'}://{site}"
		try:
			signup._write_config(site, config)
			_nginx()
		except Stop:
			_put_back(site, before)
			raise
		for name in both:
			_in(site, own_domain.undo, name)
			if os.path.isdir("/etc/letsencrypt/renewal") and any(isinstance(d, dict) and d.get("ssl_certificate") == f"{CERTS}/{name}/fullchain.pem" for d in before.get("domains") or []):
				_run("sudo", "certbot", "delete", "--non-interactive", "--cert-name", name)
		return {"disconnected": True, "site": site}
	except (Stop, domains.DomainError) as e:
		return {"disconnected": False, "problem": str(e)}
