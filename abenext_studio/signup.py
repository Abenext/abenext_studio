"""Commands for the server's owner, on the site where customers sign up (docs/deployment/self-service.md):

    bench --site <desk> execute abenext_studio.signup.prepare --kwargs "{'count': 5}"
    bench --site <desk> execute abenext_studio.signup.status

`prepare` asks for the database's root password, uses it for these sites only and doesn't keep it. Each site is made
in a process of its own, which gets the password through a pipe.
"""

import getpass
import json
import os
import secrets
import shutil
import subprocess
import sys

import frappe

from abenext_studio.engine import signup

MOST = 50


def status() -> dict:
	frappe.only_for("System Manager")
	rows = frappe.get_all(signup.DOCTYPE, fields=["status", "count(name) as n"], group_by="status")
	return {"problems": signup.problems(), "spare_sites": len(signup.spares()), "requests": {r.status: r.n for r in rows}}


def prepare(count: int = 5, root_login: str = "root") -> dict:
	"""Make empty sites with Studio, ready for the next customers. About a minute each."""
	frappe.only_for("System Manager")
	# plain answers instead of errors: `bench execute` hides an error behind another one
	if not signup.is_desk():
		return {"made": 0, "problem": "This site isn't set up for sign-ups. Set studio_signup_desk to 1 first."}
	count = int(count)
	if not 1 <= count <= MOST:
		return {"made": 0, "problem": f"Choose a number from 1 to {MOST}."}
	# the server helper passes the password through a pipe (engine/helper.py); a person types it
	password = sys.stdin.readline().rstrip("\n") if not sys.stdin.isatty() else getpass.getpass(f"Database password of {root_login}: ")
	order = json.dumps({"login": root_login, "password": password})
	made, problem = 0, None
	for i in range(count):
		name = f"spare-{secrets.token_hex(6)}"
		print(f"Site {i + 1} of {count}…", flush=True)
		done = subprocess.run([sys.executable, "-m", "abenext_studio.signup", name], input=order, capture_output=True, text=True, cwd=signup._sites())
		config = signup._config(name)
		if done.returncode or not config.get("db_name"):
			problem = f"{name} couldn't be made: " + (done.stderr.strip().split("\n") or ["?"])[-1]
			if "OperationalError" in problem:  # the database refused, so there's only the folder that was just made
				shutil.rmtree(os.path.join(signup._sites(), name), ignore_errors=True)
			break
		signup._write_config(name, {**config, "studio_spare": "ready", "pause_scheduler": 1})
		made += 1
	return {"made": made, "spare_sites": len(signup.spares()), **({"problem": problem} if problem else {})}


def _make(name: str, order: dict):
	from frappe.installer import _new_site

	frappe.init(site=name, sites_path=".", new_site=True)
	# nobody knows this Administrator password; `bench --site … set-admin-password` sets a new one when needed
	_new_site(None, name, db_root_username=order["login"], db_root_password=order["password"], admin_password=secrets.token_urlsafe(24), install_apps=["abenext_studio"])


if __name__ == "__main__":
	_make(sys.argv[1], json.loads(sys.stdin.read()))
