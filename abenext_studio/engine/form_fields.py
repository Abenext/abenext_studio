"""The extra questions and files of an enquiry form, as the published page asks them (R102).

The public endpoint never trusts the browser about what a form may take: it looks the form up in the live
publication. A form that isn't there can still send a message, but no answers and no files.

Files come from strangers. Only listed kinds are taken, their content must match, and they are kept as private files
of the enquiry. Studio never opens, converts or shows them; people with access to enquiries download them.
"""

import gzip
import json
import os
import re

import frappe
from frappe.utils import add_days, cint, flt, getdate, now_datetime

from abenext_studio.engine import svg

KINDS = ("text", "long", "number", "date", "choice")
MAX_QUESTIONS = 12
MAX_ANSWER = 1000
MAX_FILES = 3
MAX_FILE_MB = 10
STORE_MB = 1024  # for all enquiries of a site together; `studio_enquiry_files_mb` in the site config changes it
SPAM_DAYS = 30
ENQUIRY = "Studio Enquiry"

_starts = lambda *heads: lambda data: data.startswith(heads)  # noqa: E731
ACCEPTED = {
	"png": _starts(b"\x89PNG\r\n\x1a\n"),
	"jpg": _starts(b"\xff\xd8\xff"),
	"jpeg": _starts(b"\xff\xd8\xff"),
	"webp": lambda data: data[:4] == b"RIFF" and data[8:12] == b"WEBP",
	"pdf": lambda data: b"%PDF-" in data[:1024],
	"svg": svg.looks_like,
	"ai": lambda data: b"%PDF-" in data[:1024] or data.startswith(b"%!PS"),
	"eps": _starts(b"%!PS", b"\xc5\xd0\xd3\xc6"),
	"psd": _starts(b"8BPS"),
	"dst": _starts(b"LA:"),  # embroidery machines
	"pes": _starts(b"#PES"),
}
KIND_NAMES = "PNG, JPG, WEBP, PDF, SVG, AI, EPS, PSD, DST, PES"
ACCEPT = ",".join(f".{ext}" for ext in ACCEPTED)


class NotAccepted(Exception):
	"""The reason, in English; the endpoint translates it. `values` fill its placeholders."""

	def __init__(self, reason: str, *values):
		super().__init__(reason)
		self.reason, self.values = reason, values


def questions(props: dict) -> list[dict]:
	"""The questions a form shows, in order. The template numbers its fields the same way."""
	out = []
	for q in (props or {}).get("questions") or []:
		label = (q.get("label") or "").strip()
		if not label:
			continue
		kind = q.get("kind") if q.get("kind") in KINDS else "text"
		options = [c.strip() for c in re.split(r"[\n,]", q.get("choices") or "") if c.strip()]
		if kind == "choice" and not options:
			kind = "text"
		out.append({"label": label, "kind": kind, "options": options if kind == "choice" else [], "required": bool(q.get("required")), "wide": kind == "long"})
	return out[:MAX_QUESTIONS]


def _forms(website: str, publication: str) -> dict:
	"""{section id: {"questions", "files"}} of the live publication; read from its snapshot once."""
	key = f"studio_forms:{publication}"
	found = frappe.cache.get_value(key)
	if found is None:
		from abenext_studio.engine.publish import publication_dir

		found = {}
		seq = frappe.db.get_value("Studio Publication", publication, "seq")
		with gzip.open(os.path.join(publication_dir(website, seq), "snapshot.json.gz"), "rt", encoding="utf-8") as f:
			snap = json.load(f)
		for page in snap["pages"]:
			for s in page["sections"]:
				if s.get("component") != "form.enquiry":
					continue
				props = s.get("props") or {}
				props = json.loads(props) if isinstance(props, str) else props
				found[s["section_id"]] = {"questions": questions(props), "files": bool(props.get("ask_files"))}
		frappe.cache.set_value(key, found, expires_in_sec=24 * 3600)
	return found


def of(section: str) -> dict:
	nothing = {"questions": [], "files": False}
	row = frappe.db.get_value("Studio Website", {}, ["name", "live_publication"], as_dict=True)
	if not section or not row or not row.live_publication:
		return nothing
	try:
		return _forms(row.name, row.live_publication).get(section) or nothing
	except (OSError, ValueError, KeyError):
		frappe.log_error(title="Studio enquiry: couldn't read the form's questions")
		return nothing


def _answer(q: dict, value: str) -> str:
	if not value:
		if q["required"]:
			raise NotAccepted("Please answer: {0}", q["label"])
		return ""
	if len(value) > MAX_ANSWER:
		raise NotAccepted("Please shorten your {0}.", q["label"])
	bad = q["kind"] == "choice" and value not in q["options"]
	if q["kind"] == "number":
		bad = not re.fullmatch(r"\d{1,12}(\.\d{1,4})?", value) or flt(value) < 0
	elif q["kind"] == "date":
		try:
			value = str(getdate(value))
		except Exception:
			bad = True
	if bad:
		raise NotAccepted("Please check: {0}", q["label"])
	return value


def read_answers(form: dict, sent) -> list[dict]:
	"""[{"label", "value"}] for what was filled in. `sent` is the posted form; fields are q1, q2, …"""
	out = []
	for n, q in enumerate(form["questions"], 1):
		value = _answer(q, str(sent.get(f"q{n}") or "").strip())
		if value:
			out.append({"label": q["label"], "value": value})
	return out


def _used() -> int:
	return cint(frappe.db.sql("select sum(file_size) from tabFile where attached_to_doctype = %s", ENQUIRY)[0][0])


def read_files(form: dict) -> list[tuple[str, bytes]]:
	"""The files sent with the form, checked. Reads at most one byte more than allowed of each."""
	posted = [f for f in (frappe.request.files.getlist("files") if getattr(frappe.local, "request", None) else []) if f.filename]
	if not posted or not form["files"]:
		return []
	if len(posted) > MAX_FILES:
		raise NotAccepted("Please send at most {0} files.", MAX_FILES)
	out, limit = [], MAX_FILE_MB * 1024 * 1024
	for f in posted:
		name = re.sub(r"[^\w .()\-]", "_", os.path.basename(f.filename.replace("\\", "/")))[-100:].strip(" .")
		data = f.stream.read(limit + 1)
		if len(data) > limit:
			raise NotAccepted("{0} is larger than {1} MB.", name, MAX_FILE_MB)
		check = ACCEPTED.get(name.rpartition(".")[2].lower())
		if not data or not check or not check(data):
			raise NotAccepted("{0} can't be sent. Accepted: {1}", name, KIND_NAMES)
		out.append((name, data))
	if _used() + sum(len(d) for _n, d in out) > cint(frappe.conf.get("studio_enquiry_files_mb") or STORE_MB) * 1024 * 1024:
		raise NotAccepted("Files can't be sent at the moment. Please send your message without them.")
	return out


def keep(enquiry: str, files: list[tuple[str, bytes]]):
	for name, data in files:
		doc = frappe.get_doc({"doctype": "File", "file_name": name, "attached_to_doctype": ENQUIRY, "attached_to_name": enquiry, "is_private": 1, "content": data})
		try:
			doc.insert(ignore_permissions=True)
		except Exception:  # Frappe refuses some files itself: damaged PDFs, PDFs with scripts, kinds the site doesn't allow
			frappe.clear_messages()
			raise NotAccepted("{0} can't be sent. Accepted: {1}", name, KIND_NAMES) from None


def files_of(enquiries: list[str]) -> dict:
	"""{enquiry: [{"id", "name", "size"}]}"""
	out = {}
	if enquiries:
		for f in frappe.get_all(
			"File",
			filters={"attached_to_doctype": ENQUIRY, "attached_to_name": ["in", enquiries]},
			fields=["name", "file_name", "file_size", "attached_to_name"],
			order_by="creation asc, name asc",
		):
			out.setdefault(f.attached_to_name, []).append({"id": f.name, "name": f.file_name, "size": f.file_size})
	return out


def purge():
	"""Files of messages marked as spam don't stay."""
	old = frappe.get_all(ENQUIRY, filters={"status": "Spam", "modified": ["<", add_days(now_datetime(), -SPAM_DAYS)]}, pluck="name")
	for files in files_of(old).values():
		for f in files:
			frappe.delete_doc("File", f["id"], ignore_permissions=True, force=True, delete_permanently=True)
