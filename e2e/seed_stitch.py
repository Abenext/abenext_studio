"""Development only, for stitch_check.py: publishes the Stitch template on a test site.

It removes the site's Studio website first. In the bench's sites folder:
    ../env/bin/python ../apps/abenext_studio/e2e/seed_stitch.py <site>
"""

import sys

import frappe

frappe.init(site=sys.argv[1], sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
from abenext_studio.engine import packages, publish  # noqa: E402
from abenext_studio.tests.test_start import clear  # noqa: E402
from abenext_studio.tests.test_templates import drop_website  # noqa: E402

clear()
drop_website()
frappe.db.delete("Studio Enquiry")
website = packages.create_website("stitch")["website"]
frappe.db.sql("update `tabStudio Product` set is_sample = 0")
frappe.db.set_value("Studio Website", website, "public_routing", "Studio pages and home page")
frappe.db.commit()
print(publish.publish(website, "check"))
frappe.db.commit()
frappe.destroy()
