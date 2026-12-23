"""Create the development test users used by the browser checks. Development sites only.

Usage:
    python3 e2e/seed_users.py --base http://studio.localhost:8001 --password '<Administrator password>'
(--base and --password can also come from STUDIO_BASE and STUDIO_ADMIN_PASSWORD.)
"""

import argparse
import json
import os
from urllib.parse import urlparse

import requests

ap = argparse.ArgumentParser()
ap.add_argument("--base", default=os.environ.get("STUDIO_BASE", "http://127.0.0.1:8000"))
ap.add_argument("--password", default=os.environ.get("STUDIO_ADMIN_PASSWORD", "admin"))
ap.add_argument(
	"--host", default=os.environ.get("STUDIO_HOST"), help="Host header, if --base is an IP address"
)
args = ap.parse_args()
B = args.base.rstrip("/")
host = args.host or urlparse(B).hostname
H = {"Host": "studio.localhost" if host in ("127.0.0.1", "localhost") else host}
ADMIN_PWD = args.password
s = requests.Session()
s.headers.update(H)
r = s.post(B + "/api/method/login", data={"usr": "Administrator", "pwd": ADMIN_PWD})
print("login", r.status_code)
s.headers["X-Frappe-CSRF-Token"] = ""
users = [
	("ayesha.content@studio.test", "Ayesha", "Khan", ["Content Editor"]),
	("omar.designer@studio.test", "Omar", "Siddiqui", ["Website Designer", "Website Publisher"]),
	("sana.admin@studio.test", "Sana", "Malik", ["Studio Administrator"]),
	("sara.noaccess@studio.test", "Sara", "Ahmed", []),
]
for email, first, last, roles in users:
	doc = {
		"email": email,
		"first_name": first,
		"last_name": last,
		"send_welcome_email": 0,
		"new_password": "Studio#Dev2026",
		"user_type": "System User",
		"enabled": 1,
		"roles": [{"role": r} for r in roles],
	}
	if s.get(B + f"/api/resource/User/{email}").status_code == 200:
		# update in place: users who published or edited can't be deleted
		r = s.put(B + f"/api/resource/User/{email}", json=doc)
	else:
		r = s.post(B + "/api/resource/User", json=doc)
	print(email, r.status_code, r.text[:200] if r.status_code != 200 else "")
