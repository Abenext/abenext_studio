"""Development only, for customers_check.py: two requests that wait on the desk, and a customer's site with things to do.

    cd <bench>/sites; ../env/bin/python ../apps/abenext_studio/e2e/seed_customers.py <desk> <a customer's site>
"""

import os
import sys

import frappe
from frappe.utils import add_days, now_datetime

desk, site = sys.argv[1:3]

frappe.init(site=desk, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
for address, business, person in (("e2e-oak", "Oak Bakery", "Omar Said"), ("e2e-pine", "Pine Studio", "Sara Ali")):
	frappe.db.delete("Studio Sign-up", {"address": address})
	frappe.get_doc({"doctype": "Studio Sign-up", "business": business, "person": person, "email": f"{address}@example.com", "address": address, "status": "Waiting for approval", "confirmed_on": now_datetime()}).insert()
frappe.db.commit()
if os.path.exists(path := frappe.get_site_path("private", "studio-customers.json")):
	os.remove(path)
frappe.destroy()

frappe.init(site=site, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
frappe.db.sql("update tabUser set last_active = %s where user_type = 'System User' and name not in ('Administrator', 'Guest')", add_days(now_datetime(), -45))
frappe.db.delete("Studio Domain Request", {"domain": "e2e-bloom.example"})
frappe.get_doc({"doctype": "Studio Domain Request", "domain": "e2e-bloom.example", "status": "Ready", "requested_by": "Administrator"}).insert()
frappe.db.commit()
frappe.destroy()
