"""Where Studio keeps its private files (R67): publications and picture sizes.

They live inside `private/files`, because that is the only private folder `bench backup --with-files` saves. Nothing
there can be downloaded by address: Frappe sends a private file only when a File record allows it, and these have none.
Until the site has been updated, files from older versions stay in use where they are.
"""

import os

import frappe


def current_root() -> str:
	return frappe.get_site_path("private", "files", "studio")


def old_root() -> str:
	return frappe.get_site_path("private", "studio")


def private_root() -> str:
	new, old = current_root(), old_root()
	return old if os.path.isdir(old) and not os.path.isdir(new) else new


def move_old_files() -> bool:
	"""Move an older version's folder into place; False if there's nothing to do.

	One rename, and a link stays at the old place: web processes that still run the older code until the restart
	keep finding the published pages."""
	new, old = current_root(), old_root()
	if os.path.islink(old) or not os.path.isdir(old):
		return False
	os.makedirs(os.path.dirname(new), exist_ok=True)
	if not os.path.isdir(new):
		os.rename(old, new)
		os.symlink(os.path.join("files", "studio"), old)
		return True
	# Both exist only after an interrupted restore or a manual copy: fill in what's missing, never overwrite.
	for folder, _dirs, files in os.walk(old, topdown=False):
		target = os.path.join(new, os.path.relpath(folder, old))
		for name in files:
			if not os.path.exists(os.path.join(target, name)):
				os.makedirs(target, exist_ok=True)
				os.rename(os.path.join(folder, name), os.path.join(target, name))
	return True
