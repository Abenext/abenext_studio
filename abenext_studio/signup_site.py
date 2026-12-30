"""Hand a new site over to its customer. Runs in a process of its own, started by the sign-up desk (engine/signup.py):

    python -m abenext_studio.signup_site <site> [hand_over|login]   (in the bench's sites folder, the order on stdin)

It activates the licence, makes the customer Studio Administrator, fills in what they already told, and prints a
link where they choose their password. Safe to run again. It refuses every site that isn't waiting for this order.
"""

import json
import sys

import frappe


def hand_over(order: dict) -> dict:
	from abenext_studio.licensing import licence
	from abenext_studio.permissions import STUDIO_ADMINISTRATOR

	if not order.get("id") or frappe.conf.get("studio_signup") != order["id"]:
		return {"message": "This site isn't waiting for this request."}
	frappe.set_user("Administrator")
	if order.get("code") and licence.is_read_only():
		try:
			licence.activate(order["code"])
		except licence.LicenceError as e:
			frappe.db.commit()
			return {"message": str(e), "expected": True}
	if order.get("needs_code") and licence.is_read_only():
		return {"message": frappe._("Enter your activation code."), "expected": True}
	_site_settings(order)
	if frappe.db.exists("User", order["email"]):
		user = frappe.get_doc("User", order["email"])
		if order.get("login"):
			frappe.db.commit()
			return {"link": login_link(order["email"])}
		if user.last_password_reset_date:
			return {"link": frappe.utils.get_url("/login?redirect-to=/studio")}
	else:
		user = frappe.get_doc({"doctype": "User", "email": order["email"], "first_name": order["person"], "send_welcome_email": 0, "time_zone": order.get("time_zone")})
		user.flags.no_welcome_mail = True
		user.append("roles", {"role": STUDIO_ADMINISTRATOR})
		user.insert(ignore_permissions=True)
	_first_answers(order)
	if order.get("domain"):
		_ask_for_domain(order["domain"])
	if order.get("login"):  # an account's websites: no password per website, the console signs them in
		frappe.db.commit()
		return {"link": login_link(order["email"])}
	link = user._reset_password(send_email=False)
	frappe.db.commit()
	return {"link": link}


def _ask_for_domain(domain: str):
	"""The client's own domain, asked for at once; the server connects it when its DNS is right (R99)."""
	from abenext_studio.engine import own_domain

	try:
		own_domain.ask(domain)
	except Exception:  # only a convenience: they can ask again in Studio
		frappe.db.rollback()
		frappe.log_error(title="Studio account: the own domain couldn't be asked for")


LOGIN_SECONDS = 120


def login_link(email: str) -> str:
	"""A link that signs this login in once, within two minutes."""
	import hashlib
	import secrets

	token = secrets.token_urlsafe(32)
	frappe.cache.set_value(f"studio_login:{hashlib.sha256(token.encode()).hexdigest()}", email, expires_in_sec=LOGIN_SECONDS)
	return frappe.utils.get_url(f"/api/method/abenext_studio.api.account_login.enter?token={token}")


def login(order: dict) -> dict:
	if not order.get("id") or frappe.conf.get("studio_signup") != order["id"]:
		return {"message": "This site doesn't belong to this account's website."}
	if not frappe.db.exists("User", {"name": order.get("email"), "enabled": 1}):
		return {"message": "The account's login doesn't exist on this website any more."}
	return {"link": login_link(order["email"])}


def _site_settings(order: dict):
	frappe.db.set_value("Installed Application", {"app_name": "frappe"}, "is_setup_complete", 1)  # no setup wizard
	s = frappe.get_doc("System Settings")
	s.update({"setup_complete": 1, "enable_scheduler": 1, "disable_user_pass_login": 0, "default_app": "abenext_studio"})
	if order.get("time_zone"):
		s.time_zone = order["time_zone"]
	s.flags.ignore_mandatory = True
	s.save(ignore_permissions=True)


def _first_answers(order: dict):
	"""The start wizard opens with the business's name and email filled in."""
	from abenext_studio.engine import start

	if frappe.db.get_value("Studio Website", {}, "name") or start.active():
		return
	try:
		start.save(0, "business", {"name": order["business"], "email": order["email"]}, None)
	except Exception:  # only a convenience: they can type it again
		frappe.db.rollback()
		frappe.log_error(title="Studio sign-up: the first answers couldn't be kept")


ACTIONS = {"hand_over": hand_over, "login": login}


def main():
	site, order = sys.argv[1], json.loads(sys.stdin.read())
	action = ACTIONS.get(sys.argv[2] if len(sys.argv) > 2 else "hand_over")
	frappe.init(site=site, sites_path=".")
	frappe.connect()
	try:
		result = action(order) if action else {"message": "Unknown action."}
	except Exception:
		frappe.db.rollback()
		result = {"message": frappe.get_traceback()[-3000:]}
	finally:
		frappe.destroy()
	print(json.dumps(result))


if __name__ == "__main__":
	main()
