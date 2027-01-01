"""All customer websites, for the server's owner (engine/customers.py). Works without a licence on this site."""

import frappe

from abenext_studio.engine import customers, signup


@frappe.whitelist(methods=["GET"])
def get_customers() -> dict:
	customers.require()
	return customers.overview()


@frappe.whitelist(methods=["POST"])
def look_again() -> dict:
	customers.require()
	customers.start()
	return customers.overview()


@frappe.whitelist(methods=["POST"])
def answer(name: str, approve: bool) -> dict:
	"""Approve or decline a request; the person gets an email either way."""
	customers.require()
	doc = frappe.get_doc(signup.DOCTYPE, name, for_update=True)
	try:
		doc.approve() if frappe.utils.cint(approve) else doc.decline()
	except signup.SignupError as e:
		frappe.throw(str(e), type(e))
	return customers.overview()


@frappe.whitelist(methods=["POST"])
def update_all() -> dict:
	"""The server helper updates Studio on every site of this bench at its next run (R105)."""
	customers.require()
	from abenext_studio.engine import helper

	if not frappe.conf.get("studio_helper"):
		frappe.throw(frappe._("The server helper isn't set up on this server. Update in the terminal instead."))
	helper.request_update()
	return customers.overview()


@frappe.whitelist(methods=["POST"])
def hold(name: str, on: bool) -> dict:
	"""Stop, or start again, the pause-and-delete clock of an account that stopped paying (R107)."""
	customers.require()
	from abenext_studio.engine import lapse

	lapse.hold(name, frappe.utils.cint(on))
	return customers.overview()
