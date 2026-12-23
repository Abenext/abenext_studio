"""The upgrade command and the readiness checks. Destructive like the other Studio suites: run on a test site."""

import io
import os
import shutil
from contextlib import redirect_stdout
from unittest.mock import patch

import frappe

from abenext_studio import upgrade
from abenext_studio.engine import content, media, storage
from abenext_studio.engine import publish as engine
from abenext_studio.tests.test_data_model import attempt
from abenext_studio.tests.test_publishing import PublishingCase, serve


class TestUpgrade(PublishingCase):
	def test_run_repairs_what_an_older_version_lacks_and_can_run_again(self):
		content.install_standard()
		self.publish()
		job = upgrade._scheduled_jobs()[0][1]
		frappe.db.delete("Scheduled Job Type", {"method": job})
		frappe.get_doc(
			{"doctype": "Scheduled Job Type", "method": "abenext_studio.gone.job", "frequency": "Daily"}
		).insert()
		patch_name = "abenext_studio.patches.add_route_unique_index"
		frappe.db.delete("Patch Log", {"patch": patch_name})
		frappe.db.commit()
		self.assertIn(job, upgrade.outdated())
		self.assertIn(patch_name, upgrade.outdated())
		live = self.live()
		mode = frappe.conf.developer_mode
		out = upgrade.run()
		self.assertEqual(out["patches"], [patch_name])
		self.assertEqual(upgrade.outdated(), [])
		self.assertFalse(frappe.db.exists("Scheduled Job Type", {"method": "abenext_studio.gone.job"}))
		self.assertEqual((self.live(), frappe.conf.developer_mode), (live, mode), "nothing published or configured changes")
		self.assertEqual(serve("/about-us").status_code, 200)
		self.assertEqual(upgrade.run()["patches"], [])

	def test_only_studios_own_records_are_touched(self):
		others = lambda: frappe.get_all(  # noqa: E731
			"Scheduled Job Type", filters={"method": ["not like", "abenext_studio.%"]}, pluck="name", order_by="name"
		)
		before = others()
		reloaded = []
		real = frappe.reload_doc
		with patch.object(frappe, "reload_doc", side_effect=lambda *a, **k: reloaded.append(a) or real(*a, **k)):
			upgrade.run()
		self.assertTrue(reloaded)
		self.assertEqual({a[0] for a in reloaded}, {"studio_core", "studio_content", "studio_media"})
		self.assertEqual(others(), before)

	def test_workspace_file_is_safe_on_developer_mode_sites(self):
		kinds = []
		old = frappe.conf.developer_mode
		try:
			frappe.conf.developer_mode = 1
			with patch.object(frappe, "reload_doc", side_effect=lambda *a, **k: kinds.append(a[1])):
				self.assertIn("skipped", upgrade.run()["workspace"])
			self.assertEqual(set(kinds), {"doctype"})
		finally:
			frappe.conf.developer_mode = old

	def test_works_while_the_licence_is_view_only(self):
		from abenext_studio.tests import licence_for_tests as fixture

		content.install_standard()
		fixture.store(None)
		try:
			ct = frappe.get_doc("Studio Content Type", "studio.service")
			dropped = ct.fields[-1].name
			frappe.db.delete("Studio Content Field", {"name": dropped})
			self.assertEqual(upgrade.run()["collections_extended"], ["studio.service"])
			self.assertEqual({r["title"]: r["status"] for r in upgrade.checks()}["Studio licence is active"], "fail")
		finally:
			fixture.use_active_licence()

	def test_only_administrators_run_it(self):
		frappe.set_user("dm-designer@example.com")
		frappe.local.flags.in_test = False  # Frappe skips this check in its test runner
		try:
			for fn in (upgrade.run, upgrade.readiness):
				with attempt(self, frappe.PermissionError):
					fn()
		finally:
			frappe.local.flags.in_test = True

	def test_readiness(self):
		self.publish()
		conf = {k: frappe.conf.get(k) for k in ("developer_mode", "allow_tests", "domains")}
		try:
			frappe.conf.update({"developer_mode": 0, "allow_tests": 0, "domains": ["juniper.example"]})
			frappe.db.set_value("Studio Website", self.website, "primary_domain", "juniper.example")
			with patch("frappe.utils.scheduler.is_scheduler_disabled", return_value=False):
				rows = {r["title"]: r["status"] for r in upgrade.checks()}
				self.assertNotIn("fail", rows.values(), rows)
				frappe.db.set_value("Studio Website", self.website, {"primary_domain": "other.example", "public_routing": "Off"})
				rows = {r["title"]: r["status"] for r in upgrade.checks()}
				self.assertEqual(rows["Primary domain belongs to this site"], "fail")
				self.assertEqual(rows["Studio serves the home page"], "fail")
				text = io.StringIO()
				with redirect_stdout(text):
					upgrade.readiness()
				self.assertIn("2 to fix before visitors arrive.", text.getvalue())
		finally:
			frappe.conf.update(conf)
			frappe.db.set_value(
				"Studio Website", self.website, {"primary_domain": None, "public_routing": "Studio pages and home page"}
			)
			engine.invalidate_live_cache()


class TestStorage(PublishingCase):
	def setUp(self):
		super().setUp()
		if os.path.islink(storage.old_root()):  # left by an earlier upgrade of the test site
			os.unlink(storage.old_root())

	def test_private_files_are_where_backups_look(self):
		self.publish()
		files = frappe.get_site_path("private", "files")
		for path in (engine.publications_root(), media.private_dir()):
			self.assertTrue(path.startswith(files + os.sep), path)

	def test_older_sites_keep_serving_and_move_in_one_step(self):
		pub = self.publish()
		new, old = storage.current_root(), storage.old_root()
		os.rename(new, old)
		try:
			engine.invalidate_live_cache()
			frappe.cache.delete_keys("studio:html")
			self.assertEqual(serve("/about-us").status_code, 200, "before the update")
			frappe.db.delete("Patch Log", {"patch": "abenext_studio.patches.move_private_files"})
			upgrade.run()
			self.assertTrue(os.path.islink(old), "older web processes still find the files")
			self.assertTrue(os.path.isdir(os.path.join(old, "publications", self.website)))
			self.assertEqual(storage.private_root(), new)
			frappe.cache.delete_keys("studio:html")
			self.assertEqual(serve("/about-us").status_code, 200, "after the update")
			self.assertEqual(engine.verify_integrity(frappe.get_doc("Studio Publication", pub)), [])
			self.assertFalse(storage.move_old_files())
		finally:
			if os.path.islink(old):
				os.unlink(old)
			elif os.path.exists(old) and not os.path.exists(new):
				os.rename(old, new)

	def test_a_leftover_folder_never_overwrites_newer_files(self):
		new, old = storage.current_root(), storage.old_root()
		os.makedirs(os.path.join(new, "x"), exist_ok=True)
		os.makedirs(os.path.join(old, "x"))
		try:
			for root, name, text in ((new, "both", "new"), (old, "both", "old"), (old, "only-old", "old")):
				with open(os.path.join(root, "x", name), "w") as f:
					f.write(text)
			self.assertEqual(storage.private_root(), new)
			storage.move_old_files()
			with open(os.path.join(new, "x", "both")) as f:
				self.assertEqual(f.read(), "new")
			self.assertTrue(os.path.exists(os.path.join(new, "x", "only-old")))
		finally:
			shutil.rmtree(old)
			shutil.rmtree(os.path.join(new, "x"))
