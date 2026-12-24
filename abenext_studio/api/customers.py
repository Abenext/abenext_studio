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
