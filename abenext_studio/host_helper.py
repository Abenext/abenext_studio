#!/usr/bin/env python3
"""The server helper for a bench of customers' websites (R105; docs/deployment/server-helper.md).

Run by the server as root, every minute, from a systemd timer. Standard library only: it never imports Frappe and
never runs code a website wrote. It asks the sign-up desk what to do (engine/helper.py, run as the bench's user),
checks every name and path itself, and runs only these commands as root:

    nginx -t, systemctl reload nginx, certbot certonly --webroot … (names it checked), supervisorctl signal HUP …

Everything else runs as the bench's user. One run at a time (a lock file). Settings: /etc/abenext-studio/helper.json

    {"bench": "/home/frappe/studio-bench", "desk": "start.sites.example.com", "user": "frappe",
     "email": "certificates@example.com", "studio_ref": "main",
     "web": "studio-bench-web:", "workers": "studio-bench-workers:",
     "password_file": "/etc/abenext-studio/db-root-password"}
"""

import fcntl
import json
import os
import re
import shlex
import subprocess
import sys

CONF = os.environ.get("ABENEXT_STUDIO_HELPER", "/etc/abenext-studio/helper.json")
LOCK = "/run/abenext-studio-helper.lock"
NAME = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
REF = re.compile(r"^[A-Za-z0-9._/-]{1,80}$")
GROUP = re.compile(r"^[A-Za-z0-9_.-]{1,60}:$")
TIMEOUT = 900


class Stop(Exception):
	pass


def load() -> dict:
	with open(CONF, encoding="utf-8") as f:
		conf = json.load(f)
	for key in ("bench", "desk", "user"):
		if not conf.get(key):
			raise Stop(f"{CONF}: '{key}' is missing.")
	if not NAME.match(conf["desk"]) or not os.path.isdir(os.path.join(conf["bench"], "sites", conf["desk"])):
		raise Stop(f"{CONF}: the desk {conf['desk']} isn't a site of {conf['bench']}.")
	if not REF.match(conf.get("studio_ref", "main")):
		raise Stop(f"{CONF}: studio_ref isn't a branch or tag name.")
	for key in ("web", "workers"):
		if conf.get(key) and not GROUP.match(conf[key]):
			raise Stop(f"{CONF}: '{key}' isn't a supervisor group like studio-bench-web:")
	return conf


# ---------------------------------------------------------------- running things


def say(text: str):
	print(text, flush=True)


def root(*command: str) -> bool:
	say("# " + " ".join(shlex.quote(c) for c in command))
	return subprocess.run(command, timeout=TIMEOUT).returncode == 0


def as_user(conf: dict, command: str, stdin: str | None = None, cwd: str | None = None) -> subprocess.CompletedProcess:
	"""A command as the bench's user, with that user's login PATH (bench, node, yarn)."""
	say(f"$ {command}")
	# a login shell of that user: its own environment and PATH, nothing of root's
	return subprocess.run(
		["runuser", "-l", conf["user"], "-c", f"cd {shlex.quote(cwd or conf['bench'])} && {command}"],
		input=stdin, capture_output=True, text=True, timeout=TIMEOUT,
	)  # fmt: skip


def desk(conf: dict, method: str, stdin: str | None = None, **kwargs) -> dict:
	"""Run engine.helper.<method> on the desk and read what it returned."""
	args = f" --kwargs {shlex.quote(repr(kwargs))}" if kwargs else ""
	done = as_user(conf, f"bench --site {shlex.quote(conf['desk'])} execute abenext_studio.engine.helper.{method}{args}", stdin)
	for line in reversed(done.stdout.strip().splitlines()):
		try:
			value = json.loads(line)
			if isinstance(value, dict):
				return value
		except ValueError:
			continue
	raise Stop(f"{method} gave no answer: {(done.stderr or done.stdout)[-800:]}")


def nginx(conf: dict) -> bool:
	if as_user(conf, "bench setup nginx --yes").returncode != 0:
		return False
	return root("nginx", "-t") and root("systemctl", "reload", "nginx")


# ---------------------------------------------------------------- the jobs


def connect(conf: dict, item: dict):
	domain, site = str(item.get("domain", "")), str(item.get("site", ""))
	if not NAME.match(domain) or not NAME.match(site):
		raise Stop(f"Refused a request with a strange name: {domain!r} for {site!r}.")
	step = desk(conf, "domain_prepare", domain=domain, site=site)
	if not step.get("ok"):
		return
	names = [n for n in step.get("names") or [] if isinstance(n, str) and NAME.match(n)]
	webroot = os.path.realpath(step.get("webroot") or "")
	if not names or webroot != os.path.realpath(os.path.join(conf["bench"], "sites", site, "public")):
		desk(conf, "domain_undo", domain=domain, site=site, problem="The helper refused the names or the folder it was given.")
		nginx(conf)
		return
	account = ["--email", conf["email"]] if conf.get("email") else ["--register-unsafely-without-email"]
	ok = nginx(conf) and root(
		"certbot", "certonly", "--non-interactive", "--agree-tos", *account, "--webroot", "-w", webroot,
		"--cert-name", domain, "--keep-until-expiring", "--expand", "--deploy-hook", "systemctl reload nginx",
		*[part for name in names for part in ("-d", name)],
	)  # fmt: skip
	if ok:
		finished = desk(conf, "domain_finish", domain=domain, site=site)
		ok = finished.get("ok") and nginx(conf)
	if not ok:
		desk(conf, "domain_undo", domain=domain, site=site, problem="nginx or the certificate failed; the website's settings were put back. The server's journal has the details.")
		nginx(conf)


def db_password(conf: dict) -> str:
	path = conf.get("password_file") or "/etc/abenext-studio/db-root-password"
	info = os.stat(path)
	if info.st_uid != 0 or info.st_mode & 0o077:
		raise Stop(f"{path} must belong to root and be readable by root only (chmod 600).")
	with open(path, encoding="utf-8") as f:
		return f.readline().rstrip("\n")


def delete(conf: dict, items: list):
	"""Websites of accounts that stopped paying, or removed from a console, whose kept days are over (R107)."""
	password, changed = db_password(conf), False
	for item in items[:5]:
		site = str(item.get("site", ""))
		if not NAME.match(site) or site == conf["desk"] or site.startswith("spare-"):
			say(f"Refused to delete {site!r}.")
			continue
		done = desk(conf, "drop_site", stdin=password + "\n", site=site)
		if not done.get("ok"):
			continue
		changed = True
		for cert in done.get("certs") or []:
			if NAME.match(str(cert)):
				root("certbot", "delete", "--non-interactive", "--cert-name", str(cert))
	if changed:
		nginx(conf)


def spares(conf: dict, count: int):
	password = db_password(conf)
	count = max(1, min(int(count), 5))
	done = as_user(conf, f"bench --site {shlex.quote(conf['desk'])} execute abenext_studio.signup.prepare --kwargs {shlex.quote(repr({'count': count}))}", stdin=password + "\n")
	result = {}
	for line in reversed(done.stdout.strip().splitlines()):
		try:
			result = json.loads(line)
			break
		except ValueError:
			continue
	desk(conf, "spares_made", made=int(result.get("made") or 0), problem=result.get("problem") or (None if result else (done.stderr or "no answer")[-500:]))


def update(conf: dict):
	app = os.path.join(conf["bench"], "apps", "abenext_studio")
	ref = conf.get("studio_ref", "main")
	target = ref if re.match(r"^v\d", ref) else f"origin/{ref}"  # a release tag, or a branch on GitHub
	steps = [
		(f"git fetch --tags origin && git checkout --detach {shlex.quote(target)}", app),
		("yarn install --frozen-lockfile --non-interactive && yarn build", app),
		("bench build --app abenext_studio", None),
	]
	for command, where in steps:
		done = as_user(conf, command, cwd=where)
		if done.returncode != 0:
			return desk(conf, "update_done", ok=0, problem=f"{command}: {(done.stderr or done.stdout)[-800:]}")
	failed = []
	for site in sorted(os.listdir(os.path.join(conf["bench"], "sites"))):
		if NAME.match(site) or site.startswith("spare-"):
			config = os.path.join(conf["bench"], "sites", site, "site_config.json")
			if os.path.isfile(config) and as_user(conf, f"bench --site {shlex.quote(site)} execute abenext_studio.upgrade.run").returncode != 0:
				failed.append(site)
	if conf.get("web"):
		root("supervisorctl", "signal", "HUP", conf["web"])  # web workers reload one by one; websites stay online
	if conf.get("workers"):
		root("supervisorctl", "restart", conf["workers"])
	desk(conf, "update_done", ok=0 if failed else 1, problem=f"Not updated: {', '.join(failed)}" if failed else None)


def run():
	conf = load()
	plan = desk(conf, "plan")
	if plan.get("update"):
		update(conf)
		return
	for item in plan.get("domains") or []:
		try:
			connect(conf, item)
		except Stop as e:
			say(str(e))
	if plan.get("delete"):
		try:
			delete(conf, plan["delete"])
		except Stop as e:
			say(str(e))
	if int(plan.get("spares_needed") or 0) > 0:
		spares(conf, int(plan["spares_needed"]))


def main():
	if os.geteuid() != 0:
		sys.exit("Run this as root (the systemd service does).")
	with open(LOCK, "w") as lock:
		try:
			fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
		except BlockingIOError:
			return  # the previous run is still busy
		try:
			run()
		except (Stop, OSError, subprocess.TimeoutExpired) as e:
			sys.exit(f"Studio helper: {e}")


if __name__ == "__main__":
	main()
