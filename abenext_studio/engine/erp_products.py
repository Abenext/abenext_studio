"""Products from ERPNext on the website (R94). ERPNext stays optional and unchanged; Studio only reads.

Three different things, on purpose:

* **Texts and pictures** are copied into a Studio product when someone adds an item. They are drafts like any other
  content: edited, approved, published and kept in the history. `refresh` brings in what changed in ERPNext, except
  where someone wrote their own text.
* **Price and stock** are never copied. A published page has a marked spot for them, and the server fills in today's
  value whenever it sends the page (engine/public_runtime.py), at most a minute old. If ERPNext can't answer, the page
  shows what was true when it was published.
* **What may be shown** (price list, warehouse, which items) is pinned in the publication, like everything else, so a
  visitor can never ask for another item, price list or quantity. Stock is only "in" or "out"; amounts, costs and
  suppliers aren't read into anything public.
"""

import hashlib
import json
import re
from html import escape

import frappe
from frappe import _
from frappe.utils import cint, flt, fmt_money, nowdate, strip_html
from markupsafe import Markup

from abenext_studio.engine import content
from abenext_studio.engine.routing import slugify

KEY = "studio.product"
SETTINGS = "Studio ERPNext Products"
LINK = "Studio ERPNext Item"
FRESH = 60  # seconds
FIELDS = ("title", "category", "summary", "body", "image", "options")
MARK = re.compile(r"<!--stu:(price|stock):([\w\-]+)-->(.*?)<!--/stu-->", re.S)


class ErpError(frappe.ValidationError):
	pass


def available() -> bool:
	return "erpnext" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", "Item Price"))


def require_items_access() -> None:
	"""Choosing items needs the person's own ERPNext permission; Studio's roles don't give any."""
	if not available():
		raise ErpError(_("ERPNext isn't installed on this site."))
	if not frappe.has_permission("Item", "read") or not frappe.has_permission("Price List", "read"):
		raise frappe.PermissionError(
			_("You need permission to read items and price lists in ERPNext. Ask your ERPNext administrator for a role such as Sales User.")
		)


# ---------------------------------------------------------------- settings


def settings() -> dict:
	doc = frappe.get_cached_doc(SETTINGS) if frappe.db.exists("DocType", SETTINGS) else frappe._dict()
	return {
		"enabled": bool(doc.get("enabled")),
		"company": doc.get("company") or "",
		"price_list": doc.get("price_list") or "",
		"warehouse": doc.get("warehouse") or "",
		"show_price": bool(doc.get("show_price")),
		"show_unit": bool(doc.get("show_unit")),
		"show_stock": bool(doc.get("show_stock")),
	}


def links() -> dict:
	"""{product: item code}"""
	if not frappe.db.exists("DocType", LINK):
		return {}
	return dict(frappe.get_all(LINK, fields=["product", "item_code"], as_list=True))


def definition(products=None) -> dict | None:
	"""What a website may show from ERPNext now. A publication keeps this (`products`: those it contains)."""
	s = settings()
	if not s.pop("enabled") or not available():
		return None
	items = links()
	if products is not None:
		items = {p: items[p] for p in sorted(products) if p in items}
	return {**s, "items": items} if items else None


# ---------------------------------------------------------------- today's price and stock


def current(d: dict | None) -> dict:
	"""{product: {"price": text parts or None, "stock": "in" | "out" | None}} for a definition."""
	if not d or not d.get("items"):
		return {}
	now = links()
	codes = {product: now.get(product) or code for product, code in d["items"].items()}  # renamed since publishing
	return _lookup(d, codes)


def _lookup(d: dict, codes: dict) -> dict:
	wanted = list(set(codes.values()))
	fields = ["name", "disabled", "is_stock_item", "has_variants", "stock_uom", "sales_uom", "variant_of"]
	items = {i.name: i for i in frappe.get_all("Item", filters={"name": ["in", wanted]}, fields=fields)}
	templates = [i.name for i in items.values() if i.has_variants]
	variants: dict = {}
	if templates:
		for v in frappe.get_all("Item", filters={"variant_of": ["in", templates], "disabled": 0}, fields=fields):
			items[v.name] = v
			variants.setdefault(v.variant_of, []).append(v.name)
	prices = _prices(d, items) if d.get("show_price") else {}
	stock = _stock(d, [n for n, i in items.items() if i.is_stock_item]) if d.get("show_stock") else {}
	out = {}
	for product, code in codes.items():
		item = items.get(code)
		if not item or item.disabled:
			out[product] = {"price": None, "stock": "out" if d.get("show_stock") else None}
			continue
		group = variants.get(code) if item.has_variants else [code]
		found = [prices[c] for c in group or [] if c in prices]
		price = min(found, key=lambda p: p["rate"]) if found else prices.get(code)
		if price:
			price = {**price, "from": len({(p["rate"], p["uom"]) for p in found}) > 1}
		countable = [c for c in group or [] if items[c].is_stock_item]
		state = ("in" if any(stock.get(c, 0) > 0 for c in countable) else "out") if d.get("show_stock") and countable else None
		out[product] = {"price": price, "stock": state}
	return out


def _prices(d: dict, items: dict) -> dict:
	"""The list's normal selling price of each item today: not for one customer or batch, for the unit it's sold in."""
	if not d.get("price_list") or not items:
		return {}
	listed = frappe.db.get_value("Price List", d["price_list"], ["currency", "enabled", "selling"], as_dict=True)
	if not listed or not listed.enabled or not listed.selling:
		return {}
	rows = frappe.db.sql(
		"""select item_code, price_list_rate as rate, uom, valid_from from `tabItem Price`
		where price_list = %(list)s and item_code in %(items)s and selling = 1 and price_list_rate > 0
			and ifnull(customer, '') = '' and ifnull(batch_no, '') = ''
			and (valid_from is null or valid_from <= %(today)s) and (valid_upto is null or valid_upto >= %(today)s)
		order by valid_from asc, modified asc""",
		{"list": d["price_list"], "items": tuple(items), "today": nowdate()},
		as_dict=True,
	)
	out, rank = {}, {}
	for r in rows:
		item = items[r.item_code]
		uom = r.uom or item.stock_uom
		order = 2 if uom == item.stock_uom else 1 if uom == item.sales_uom else 0
		if order and order >= rank.get(r.item_code, 0):  # of equals, the one that became valid last
			rank[r.item_code] = order
			out[r.item_code] = {"rate": flt(r.rate), "currency": listed.currency, "uom": uom, "other_uom": uom != item.stock_uom}
	return out


def _warehouses(d: dict) -> list:
	if d.get("warehouse"):
		row = frappe.db.get_value("Warehouse", d["warehouse"], ["lft", "rgt", "is_group", "disabled"], as_dict=True)
		if not row or row.disabled:
			return []
		if not row.is_group:
			return [d["warehouse"]]
		return frappe.get_all("Warehouse", filters={"lft": [">", row.lft], "rgt": ["<", row.rgt], "is_group": 0, "disabled": 0}, pluck="name")
	return frappe.get_all("Warehouse", filters={"company": d.get("company"), "is_group": 0, "disabled": 0}, pluck="name")


def _stock(d: dict, codes: list) -> dict:
	houses = _warehouses(d)
	if not codes or not houses:
		return {}
	rows = frappe.db.sql(
		"""select item_code, sum(actual_qty - reserved_qty) from `tabBin`
		where item_code in %s and warehouse in %s group by item_code""",
		(tuple(codes), tuple(houses)),
	)
	return {code: flt(qty) for code, qty in rows}


# ---------------------------------------------------------------- what visitors see


_ARABIC = re.compile("[\u0600-\u06ff\ufb50-\ufeff]")


def _money(rate: float, currency: str, lang) -> str:
	"""The amount as ERPNext writes it. Left-to-right websites get "AED 45.00", not an Arabic currency sign."""
	text = fmt_money(rate, currency=currency)
	symbol = frappe.db.get_value("Currency", currency, "symbol", cache=True) or ""
	if not lang.rtl and _ARABIC.search(symbol):
		return f"{currency} {text.replace(symbol, '').strip()}"
	return text


def price_text(price: dict | None, show_unit: bool, lang) -> str:
	if not price:
		return ""
	text = _money(price["rate"], price["currency"], lang)
	if show_unit or price.get("other_uom"):
		text = f"{text} / {_(price['uom'])}"
	return lang.word("From {0}").replace("{0}", text) if price.get("from") else text


def _html(kind: str, values: dict, show_unit: bool, lang) -> str:
	if kind == "price":
		text = price_text(values.get("price"), show_unit, lang)
		return f'<bdi class="stu-price">{escape(text)}</bdi>' if text else ""
	state = values.get("stock")
	if not state:
		return ""
	return f'<span class="stu-stock is-{state}">{escape(lang.word("In stock") if state == "in" else lang.word("Out of stock"))}</span>'


def spot(kind: str, product: str, d: dict, values: dict, lang, public: bool) -> Markup:
	"""Price or stock of one product for a template. On published pages it's marked, so it can be filled in later."""
	if not d.get("show_price" if kind == "price" else "show_stock"):
		return Markup("")
	inner = _html(kind, values.get(product) or {}, d.get("show_unit"), lang)
	return Markup(f"<!--stu:{kind}:{product}-->{inner}<!--/stu-->" if public else inner)


def fill(html: str, d: dict | None, values: dict | None, lang) -> str:
	"""A published page with today's values. Without values, what was there when it was published stays."""

	def put(match):
		kind, product, published = match.groups()
		return published if values is None or product not in values else _html(kind, values[product], d.get("show_unit"), lang)

	return MARK.sub(put, html)


def fresh(publication: str, d: dict) -> dict | None:
	"""Today's values for a publication, asked at most once a minute. None when ERPNext can't answer."""
	key = f"studio:erp-live:{publication}"
	kept = frappe.cache.get_value(key, expires=True)
	if kept is None:
		try:
			kept = {"values": current(d) if available() else None}
		except Exception:
			frappe.log_error(title="Studio: price and stock couldn't be read from ERPNext")
			kept = {"values": None}
		frappe.cache.set_value(key, kept, expires_in_sec=FRESH)
	return kept["values"]


# ---------------------------------------------------------------- choosing items


def search(term: str = "", group: str = "", start: int = 0, limit: int = 50) -> dict:
	"""Items that can be on a website: enabled, for sale, and not a single variant of a shown item's template."""
	filters = [["disabled", "=", 0], ["is_sales_item", "=", 1], ["variant_of", "in", ["", None]]]
	if group:
		row = frappe.db.get_value("Item Group", group, ["lft", "rgt"], as_dict=True)
		inside = frappe.get_all("Item Group", filters={"lft": [">=", row.lft], "rgt": ["<=", row.rgt]}, pluck="name") if row else []
		filters.append(["item_group", "in", inside or [""]])
	like = f"%{term.strip()[:80]}%"
	either = [["name", "like", like], ["item_name", "like", like]] if term.strip() else None
	limit = min(max(cint(limit), 1), 200)
	rows = frappe.get_list(  # the person's own permissions
		"Item", filters=filters, or_filters=either, fields=["name", "item_name", "item_group", "image"],
		order_by="item_name asc, name asc", start=cint(start), page_length=limit + 1,
	)  # fmt: skip
	more, rows = len(rows) > limit, rows[:limit]
	s, taken = settings(), {code: product for product, code in links().items()}
	now = _lookup({**s, "show_price": bool(s["price_list"])}, {r.name: r.name for r in rows}) if rows else {}
	from abenext_studio.engine.language import ENGLISH

	return {
		"items": [
			{
				"code": r.name, "name": r.item_name, "group": r.item_group, "added": r.name in taken,
				"price": price_text(now[r.name]["price"], s["show_unit"], ENGLISH), "stock": now[r.name]["stock"],
			}
			for r in rows
		],
		"more": more,
	}  # fmt: skip


# ---------------------------------------------------------------- copying texts and pictures


def _sentences(text: str, limit: int = 180) -> str:
	text = " ".join(text.split())
	if len(text) <= limit:
		return text
	cut = text[: limit + 1]
	end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("۔ "))
	return cut[: end + 1] if end > 40 else cut.rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _attributes(item) -> list[dict]:
	"""Sizes and colours of a template's variants, or of the variant itself."""
	names = frappe.get_all("Item", filters={"variant_of": item.name, "disabled": 0}, pluck="name") if item.has_variants else [item.name]
	if not names:
		return []
	found: dict = {}
	for a in frappe.get_all(
		"Item Variant Attribute", filters={"parent": ["in", names], "parenttype": "Item", "attribute_value": ["is", "set"]},
		fields=["attribute", "attribute_value"], order_by="parent asc, idx asc",
	):  # fmt: skip
		values = found.setdefault(a.attribute, [])
		if a.attribute_value not in values:
			values.append(a.attribute_value)
	order = {
		(r.parent, r.attribute_value): r.idx
		for r in frappe.get_all("Item Attribute Value", filters={"parent": ["in", list(found) or [""]]}, fields=["parent", "attribute_value", "idx"])
	}
	return [
		{"label": label[:200], "value": ", ".join(sorted(values, key=lambda v: order.get((label, v), 999)))[:200]}
		for label, values in list(found.items())[:8]
	]


def texts(item) -> dict:
	"""What an item says about itself, as values of a Studio product. The picture is its address."""
	html = item.description or ""
	plain = " ".join(strip_html(html).split())
	if plain in (item.item_name, item.name):  # ERPNext fills an empty description with the name
		html, plain = "", ""
	root = frappe.db.get_value("Item Group", {"parent_item_group": ["in", ["", None]]}, "name")
	return {
		"title": (item.item_name or item.name)[:140],
		"category": item.item_group[:40] if item.item_group and item.item_group != root else None,
		"summary": _sentences(plain) or None,
		"body": html if len(plain) > 180 or "<li" in html or "<table" in html else None,
		"image": item.image or None,
		"options": _attributes(item) or None,
	}


def _picture(url: str, title: str, website) -> str | None:
	"""The item's picture as a media library image. Only files of this site; the same file is added once."""
	from abenext_studio.engine import media

	if not url.startswith(("/files/", "/private/files/")):
		raise ErpError(_("its picture is on another website"))
	name = frappe.db.get_value("File", {"file_url": url}, "name")
	doc = frappe.get_doc("File", name) if name else None
	if not doc or not doc.has_permission("read"):
		raise ErpError(_("its picture can't be read"))
	try:
		data = doc.get_content()
	except Exception as e:
		raise ErpError(_("its picture is missing")) from e
	data = data.encode() if isinstance(data, str) else data
	same = frappe.db.get_value("Studio Asset", {"sha256": hashlib.sha256(data).hexdigest(), "status": "Ready"}, "name")
	return same or media.create_asset(data, doc.file_name or "item", title=title, alt=title, website=website).name


def _values(source: dict, website, notes: list) -> dict:
	values = dict(source)
	if source["image"]:
		try:
			values["image"] = _picture(source["image"], source["title"], website)
		except frappe.ValidationError as e:
			frappe.clear_last_message()
			values["image"] = None
			notes.append(str(e))
	values["options"] = json.dumps(source["options"]) if source["options"] else None
	return values


def _free_slug(doctype: str, *names: str) -> str:
	"""A web address of its own: items often share a name."""
	made = [slugify(n) for n in names]
	base = next((s for s in made if s != "page"), "product")[:70].strip("-")  # "page": no letter it knows
	slug, n = base, 1
	while frappe.db.exists(doctype, {"slug": slug}):
		n += 1
		slug = f"{base}-{n}"
	return slug


def add(code: str, approve: bool = False) -> dict:
	"""Make a Studio product from an item. {"product", "note"}, or product None when it's already there."""
	from abenext_studio.engine.revisions import create_revision

	item = frappe.get_doc("Item", code)
	item.check_permission("read")
	if item.disabled or not item.is_sales_item:
		raise ErpError(_("{0} is disabled or not for sale in ERPNext.").format(item.item_name))
	if frappe.db.exists(LINK, {"item_code": item.name}):
		return {"product": None, "note": None}
	ct = content.get(KEY)
	if not ct:
		raise ErpError(_("Add the Products collection first."))
	frappe.has_permission(ct["doctype"], "create", throw=True)
	website = frappe.db.get_value("Studio Website", {}, "name")
	source, notes = texts(item), []
	doc = frappe.new_doc(ct["doctype"])
	doc.update({**_values(source, website, notes), "slug": _free_slug(ct["doctype"], source["title"], item.name), "website": website, "studio_status": "Approved" if approve else "Draft"})
	doc.insert()
	create_revision(doc, "Created")
	frappe.get_doc(
		{"doctype": LINK, "product": doc.name, "item_code": item.name, "image_asset": doc.image, "imported": json.dumps(source), "imported_on": frappe.utils.now()}
	).insert(ignore_permissions=True)
	return {"product": doc.name, "note": _("Added, but {0}.").format("; ".join(notes)) if notes else None}


def _same(fieldname: str, product_value, source_value) -> bool:
	"""Whether a product still says what was copied from ERPNext."""
	if fieldname == "options":
		value = json.loads(product_value) if isinstance(product_value, str) and product_value else product_value
		return (value or None) == (source_value or None)
	if fieldname == "body":
		return " ".join(strip_html(product_value or "").split()) == " ".join(strip_html(source_value or "").split())
	return (product_value or None) == (source_value or None)


def refresh(product: str) -> list[str]:
	"""Bring in texts and picture that changed in ERPNext, where nobody changed them in Studio. Returns what changed."""
	from abenext_studio.engine.revisions import cas_save

	link = frappe.db.get_value(LINK, {"product": product}, ["name", "item_code", "imported", "image_asset"], as_dict=True)
	if not link or not frappe.db.exists("Item", link.item_code):
		return []
	ct = content.get(KEY)
	item = frappe.get_doc("Item", link.item_code)
	item.check_permission("read")
	before, source = json.loads(link.imported or "{}"), texts(item)
	if before == source:
		return []
	doc = frappe.get_doc(ct["doctype"], product)
	doc.check_permission("write")
	changes, notes = {}, []
	for f in FIELDS:
		if source.get(f) == before.get(f):
			continue
		untouched = doc.get(f) == link.image_asset if f == "image" else _same(f, doc.get(f), before.get(f))
		if untouched:
			changes[f] = _values({**dict.fromkeys(FIELDS), "title": source["title"], f: source[f]}, doc.website, notes)[f]
	if notes:
		changes.pop("image", None)
	if changes:
		cas_save(ct["doctype"], product, doc.draft_rev, lambda d: d.update(changes))
	values = {"imported": json.dumps(source), "imported_on": frappe.utils.now()}
	if "image" in changes:
		values["image_asset"] = changes["image"]
	frappe.db.set_value(LINK, link.name, values)
	labels = {f["fieldname"]: f["label"] for f in ct["fields"]} | {"title": _("Title")}
	return [labels[f] for f in changes]


def describe(product: str) -> dict | None:
	"""For a product's form: the item it comes from and what visitors would see now."""
	link = frappe.db.get_value(LINK, {"product": product}, ["item_code", "imported_on"], as_dict=True) if frappe.db.exists("DocType", LINK) else None
	if not link:
		return None
	from abenext_studio.engine.language import ENGLISH

	s = settings()
	out = {"item_code": link.item_code, "imported_on": str(link.imported_on), "enabled": s["enabled"], "gone": True, "price": "", "stock": None}
	if available():
		row = frappe.db.get_value("Item", link.item_code, ["disabled"], as_dict=True)
		now = _lookup(s, {product: link.item_code})[product]
		out.update(gone=not row or bool(row.disabled), price=price_text(now["price"], s["show_unit"], ENGLISH), stock=now["stock"])
	return out


# ---------------------------------------------------------------- staying connected


def item_renamed(doc, method, old, new, merge=False) -> None:
	"""ERPNext renamed (or merged) an item."""
	if not frappe.db.exists("DocType", LINK):
		return
	name = frappe.db.get_value(LINK, {"item_code": old}, "name")
	if name and not frappe.db.exists(LINK, {"item_code": new}):
		frappe.db.set_value(LINK, name, "item_code", new)


def forget(product: str | None = None) -> None:
	if frappe.db.exists("DocType", LINK):
		frappe.db.delete(LINK, {"product": product} if product else None)


def named_in(title: str) -> dict | None:
	"""The published product an enquiry is about: {"product", "item_code"}."""
	ct = content.get(KEY) if title else None
	if not ct:
		return None
	row = frappe.db.get_value(ct["doctype"], {"title": title, "studio_status": "Approved"}, ["name", "title"], as_dict=True)
	return {"product": row.title, "item_code": links().get(row.name)} if row else None
