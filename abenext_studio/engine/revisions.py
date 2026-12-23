"""Optimistic concurrency and revisions (architecture §13.6, correction C10).

Every Studio draft document carries `draft_rev`. Any save increments it (see StudioDraftDocument).
Studio APIs save through `cas_save`, which locks the row and refuses the save if the client's
`base_rev` is stale, so two people can never silently overwrite each other's work.
"""

import json

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, get_datetime, now_datetime

from abenext_studio.licensing.licence import LicensedDocument


class StudioConflictError(frappe.ValidationError):
	"""The document changed since the client loaded it. HTTP 409."""

	http_status_code = 409


class StudioDraftDocument(LicensedDocument):
	"""Base controller for Studio draft DocTypes: increments draft_rev on every save, from any entry point."""

	def before_insert(self):
		self.draft_rev = 1
		self.published_rev = 0

	def before_save(self):
		if self.is_new():
			return
		current = frappe.db.get_value(self.doctype, self.name, "draft_rev", for_update=True) or 0
		self.draft_rev = int(current) + 1

	def on_trash(self):
		frappe.db.delete("Studio Revision", {"ref_doctype": self.doctype, "ref_name": self.name})


def snapshot(doc: Document) -> dict:
	"""JSON-safe restorable state of a document (system fields removed)."""
	data = doc.as_dict(no_default_fields=True, convert_dates_to_str=True)
	for k in (
		"modified",
		"creation",
		"owner",
		"modified_by",
		"docstatus",
		"idx",
		"_user_tags",
		"_comments",
		"_assign",
		"_liked_by",
	):
		data.pop(k, None)
	for value in data.values():
		if isinstance(value, list):
			for row in value:
				if isinstance(row, dict):
					for k in (
						"name",
						"parent",
						"parentfield",
						"parenttype",
						"doctype",
						"owner",
						"creation",
						"modified",
						"modified_by",
						"docstatus",
					):
						row.pop(k, None)
	return data


def conflict(doc_or_doctype, name: str | None = None, base_rev: int | None = None):
	"""Raise a 409 with the current server state so the client can compare or reload."""
	if isinstance(doc_or_doctype, Document):
		doc = doc_or_doctype
	else:
		doc = frappe.get_doc(doc_or_doctype, name)
	frappe.local.response["studio_conflict"] = {
		"doctype": doc.doctype,
		"name": doc.name,
		"base_rev": base_rev,
		"current_rev": doc.draft_rev,
		"modified_by": doc.modified_by,
		"modified_by_name": frappe.utils.get_fullname(doc.modified_by),
		"modified": str(doc.modified),
		"current": snapshot(doc),
	}
	frappe.throw(
		_(
			"{0} changed this since you opened it. Your changes haven't been saved. Reload to see the latest version, or copy your changes first."
		).format(frappe.utils.get_fullname(doc.modified_by)),
		StudioConflictError,
		title=_("Someone else saved a newer version"),
	)


def lock_and_check(doctype: str, name: str, base_rev) -> int:
	"""Lock the row for this transaction and verify base_rev. Returns the current draft_rev."""
	if base_rev is None or str(base_rev).strip() == "":
		frappe.throw(_("Missing base revision. Reload and try again."), frappe.ValidationError)
	try:
		base_rev = int(base_rev)
	except (TypeError, ValueError):
		frappe.throw(_("Invalid base revision."), frappe.ValidationError)
	current = frappe.db.get_value(doctype, name, "draft_rev", for_update=True)
	if current is None:
		raise frappe.DoesNotExistError(_("{0} {1} not found").format(_(doctype), name))
	if int(current) != base_rev:
		conflict(doctype, name, base_rev)
	return int(current)


def cas_save(doctype: str, name: str, base_rev, apply_changes) -> Document:
	"""Compare-and-swap save: lock, check base_rev, apply changes, save (draft_rev + 1), checkpoint."""
	lock_and_check(doctype, name, base_rev)
	doc = frappe.get_doc(doctype, name)
	keep_earlier_state(doc)
	apply_changes(doc)
	doc.save()
	maybe_checkpoint(doc)
	return doc


def keep_earlier_state(doc: Document) -> str | None:
	"""Keep the draft as it was before a new round of editing starts.

	Checkpoints are taken at most every few minutes, so the last saves of an editing session, and drafts that were
	never edited before, would otherwise have no version. A new round starts when someone else saves, or when the
	last save is older than the checkpoint interval."""
	last = frappe.db.get_value(
		"Studio Revision",
		{"ref_doctype": doc.doctype, "ref_name": doc.name},
		["draft_rev", "creation"],
		order_by="creation desc, draft_rev desc",
		as_dict=True,
	)
	if last and int(last.draft_rev or 0) == int(doc.draft_rev or 0):
		return None
	minutes = _settings_int("revision_checkpoint_minutes", 10)
	resumed = get_datetime(doc.modified) < add_to_date(now_datetime(), minutes=-minutes)
	if last and not resumed and doc.modified_by == frappe.session.user:
		return None
	return create_revision(doc, "Autosave checkpoint", author=doc.modified_by, at=doc.modified)


def _settings_int(field: str, default: int) -> int:
	try:
		value = frappe.db.get_single_value("Studio Settings", field)
	except Exception:
		value = None
	return int(value) if value else default


def create_revision(doc: Document, reason: str = "Manual", author: str | None = None, at=None) -> str:
	"""Keep the document as it is now as a version. `author` and `at` say who made that state and when, if not
	the current user just now."""
	data = snapshot(doc)
	payload = json.dumps(data, default=str, sort_keys=True)
	rev = frappe.get_doc(
		{
			"doctype": "Studio Revision",
			"ref_doctype": doc.doctype,
			"ref_name": doc.name,
			"draft_rev": doc.draft_rev,
			"reason": reason,
			"author": author or frappe.session.user,
			"size": len(payload.encode()),
			"data": payload,
		}
	).insert(ignore_permissions=True)
	if at:
		rev.db_set("creation", at, update_modified=False)
	prune_revisions(doc.doctype, doc.name)
	return rev.name


def maybe_checkpoint(doc: Document) -> str | None:
	"""Autosave checkpoint at most every N minutes of editing per document (§13.6)."""
	minutes = _settings_int("revision_checkpoint_minutes", 10)
	last = frappe.db.get_value(
		"Studio Revision",
		{"ref_doctype": doc.doctype, "ref_name": doc.name},
		"creation",
		order_by="creation desc",
	)
	if last and last > add_to_date(now_datetime(), minutes=-minutes):
		return None
	return create_revision(doc, "Autosave checkpoint")


def keep_published(captured_revs: dict) -> int:
	"""Keep a version of every draft a publication was made from, so what was published can always be put back.
	Drafts that didn't change since they were last published already have theirs. Call it while the drafts are
	still the ones that were captured."""
	have = set(
		frappe.get_all(
			"Studio Revision",
			filters={"reason": "Pre-publish"},
			fields=["ref_doctype", "ref_name", "draft_rev"],
			as_list=True,
		)
	)
	kept = 0
	for key, rev in captured_revs.items():
		doctype, _sep, name = key.partition(":")
		if doctype in ("Studio Asset", "Studio Redirect") or (doctype, name, int(rev or 0)) in have:
			continue
		if int(frappe.db.get_value(doctype, name, "draft_rev") or 0) != int(rev or 0):
			continue  # changed while publishing; the next publication keeps it
		create_revision(frappe.get_doc(doctype, name), "Pre-publish")
		kept += 1
	return kept


def prune_revisions(doctype: str, name: str) -> int:
	"""Keep the newest N revisions per document. Pre-publish revisions are always kept (§13.6)."""
	keep = _settings_int("max_revisions_per_document", 50)
	rows = frappe.get_all(
		"Studio Revision",
		filters={"ref_doctype": doctype, "ref_name": name, "reason": ["!=", "Pre-publish"]},
		pluck="name",
		order_by="creation desc",
	)
	stale = rows[keep:]
	for r in stale:
		frappe.delete_doc("Studio Revision", r, ignore_permissions=True, force=True)
	return len(stale)
