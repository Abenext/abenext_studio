"""Create the development test users used by e2e/shell_check.py. Development sites only."""

import json
import os

import requests

B = os.environ.get("STUDIO_BASE", "http://127.0.0.1:8000")
H = {"Host": os.environ.get("STUDIO_HOST", "studio.localhost")}
ADMIN_PWD = os.environ.get("STUDIO_ADMIN_PASSWORD", "admin")
s = requests.Session()
s.headers.update(H)
r = s.post(B + "/api/method/login", data={"usr": "Administrator", "pwd": ADMIN_PWD})
print("login", r.status_code)
s.headers["X-Frappe-CSRF-Token"] = ""
users = [
	("ayesha.content@studio.test", "Ayesha", "Khan", ["Content Editor"]),
	("omar.designer@studio.test", "Omar", "Siddiqui", ["Website Designer", "Website Publisher"]),
	("sara.noaccess@studio.test", "Sara", "Ahmed", []),
]
for email, first, last, roles in users:
	if s.get(B + f"/api/resource/User/{email}").status_code == 200:
		s.delete(B + f"/api/resource/User/{email}")
	doc = {
		"email": email,
		"first_name": first,
		"last_name": last,
		"send_welcome_email": 0,
		"new_password": "Studio#Dev2026",
		"user_type": "System User",
		"roles": [{"role": r} for r in roles],
	}
	r = s.post(B + "/api/resource/User", json=doc)
	print(email, r.status_code, r.text[:200] if r.status_code != 200 else "")
