"""Public, content-addressed, immutable files for publications (architecture §13.4, C8).

Bundles (CSS/JS) and every image a publication uses are copied to ``/files/studio/a/<sha256>.<ext>``.
The name is the SHA-256 of the content, so a file never changes once written, identical files are shared
between publications, and a publication never depends on mutable ``/assets/<app>/…`` paths: upgrading
the app or replacing an uploaded file can't change what an existing publication shows.

Only files that are already public can be published: app ``public/`` folders (trusted code) and the
site's public ``/files``. SVG paths are accepted only from app folders, because an uploaded SVG opened directly
could run script on the site's origin. SVGs of the media library are different: they were rebuilt without anything
that can run (engine/svg.py) and come in through `add_private`.
"""

import hashlib
import os
import secrets

import frappe

PUBLIC_PREFIX = "/files/studio/a/"
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024


class AssetError(frappe.ValidationError):
	pass


def store_dir() -> str:
	return frappe.get_site_path("public", "files", "studio", "a")


def path_for(url: str) -> str | None:
	if not url.startswith(PUBLIC_PREFIX):
		return None
	name = url[len(PUBLIC_PREFIX) :]
	if "/" in name or ".." in name:
		return None
	return os.path.join(store_dir(), name)


def resolve_source(src: str) -> str:
	"""Local file for a public image path, refusing anything outside the allowed folders."""
	if not isinstance(src, str) or ".." in src or "\\" in src:
		raise AssetError(f"{src}: not an allowed image path.")
	ext = os.path.splitext(src)[1].lower()
	if ext not in IMAGE_TYPES:
		raise AssetError(f"{src}: images must be PNG, JPEG, WebP, AVIF, GIF or SVG.")
	if src.startswith("/assets/"):
		app, _sep, rest = src[len("/assets/") :].partition("/")
		if app not in frappe.get_installed_apps() or not rest:
			raise AssetError(f"{src}: no installed app provides this file.")
		base = os.path.realpath(frappe.get_app_path(app, "public"))
	elif src.startswith("/files/"):
		if ext == ".svg":
			raise AssetError(f"{src}: uploaded SVG files can't be published; use PNG, JPEG or WebP.")
		rest = src[len("/files/") :]
		base = os.path.realpath(frappe.get_site_path("public", "files"))
	else:
		raise AssetError(f"{src}: images must be public files under /files/ or /assets/.")
	path = os.path.realpath(os.path.join(base, rest))
	if os.path.commonpath([base, path]) != base or not os.path.isfile(path):
		raise AssetError(f"{src}: the file doesn't exist.")
	if os.path.getsize(path) > MAX_IMAGE_BYTES:
		raise AssetError(f"{src}: the file is larger than 15 MB.")
	return path


def write_content(data: bytes, ext: str) -> tuple[str, str]:
	"""Store bytes under their hash; returns (url, sha256). Never overwrites an existing file."""
	sha = hashlib.sha256(data).hexdigest()
	name = f"{sha}{ext}"
	folder = store_dir()
	os.makedirs(folder, exist_ok=True)
	final = os.path.join(folder, name)
	if not os.path.exists(final):
		tmp = os.path.join(folder, f".tmp-{secrets.token_hex(6)}")
		with open(tmp, "wb") as f:
			f.write(data)
		os.chmod(tmp, 0o644)
		os.replace(tmp, final)
	return PUBLIC_PREFIX + name, sha


def verify(url: str, sha: str) -> bool:
	path = path_for(url)
	if not path or not os.path.isfile(path):
		return False
	with open(path, "rb") as f:
		return hashlib.sha256(f.read()).hexdigest() == sha


class AssetCollector:
	"""Collects the public files one publication uses (written immediately, recorded at Ready)."""

	def __init__(self):
		self.records: dict[str, dict] = {}
		self._by_source: dict[str, str] = {}

	def add_bytes(self, data: bytes, ext: str, kind: str, source: str) -> str:
		url, sha = write_content(data, ext)
		self.records[url] = {"url": url, "sha256": sha, "kind": kind, "source": source, "size": len(data)}
		return url

	def add_private(self, sha: str, source: str, kind: str = "image") -> str:
		"""Copy one private file (a picture size or an own font) into the public store, checked against its checksum."""
		key = f"private:{sha}"
		if key in self._by_source:
			url = self._by_source[key]
		else:
			from abenext_studio.engine.media import private_ext, read_private

			url = self.add_bytes(read_private(sha), private_ext(sha), kind, source)
			self._by_source[key] = url
		return url

	def add_image(self, src: str) -> str:
		if src in self._by_source:
			return self._by_source[src]
		path = resolve_source(src)
		with open(path, "rb") as f:
			data = f.read()
		url = self.add_bytes(data, os.path.splitext(path)[1].lower(), "image", src)
		self._by_source[src] = url
		return url
