"""Writing help (R97): what may be sent, what comes back, whose key is used, and that nothing is saved."""

import json
from types import SimpleNamespace
from unittest.mock import patch

import frappe
import requests
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime

from abenext_studio.api import ai as api
from abenext_studio.engine import ai, content
from abenext_studio.engine.registry import get_registry

KEY = "test-key-1234567890"


def answer(status=200, body=None, text=None):
	return SimpleNamespace(status_code=status, json=lambda: body, text=text or "")


def gemini(texts, missing=()):
	said = json.dumps({"texts": texts, "missing": list(missing)}, ensure_ascii=False)
	return answer(body={"candidates": [{"content": {"parts": [{"text": "hm", "thought": True}, {"text": said}]}}], "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 20, "thoughtsTokenCount": 5}})


def claude(texts):
	return answer(body={"content": [{"type": "text", "text": json.dumps({"texts": texts, "missing": []})}], "usage": {"input_tokens": 7, "output_tokens": 3}})


class AiCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.sent = []
		self.reply = gemini([])
		self.patches = [patch.object(ai.requests, "post", self.post), patch.dict(frappe.local.conf, {"studio_ai": None})]
		for p in self.patches:
			p.start()
		self.clean()
		self.set(enabled=1, provider=ai.GEMINI, api_key=KEY, facts="We print T-shirts in Dubai since 2019.", tone="Formal", daily_limit=50, model="")

	def tearDown(self):
		frappe.set_user("Administrator")
		self.clean()
		for p in reversed(self.patches):
			p.stop()

	def clean(self):
		frappe.db.delete(ai.USE)
		frappe.db.delete("Singles", {"doctype": ai.SETTINGS})
		frappe.db.delete("__Auth", {"doctype": ai.SETTINGS})
		frappe.clear_document_cache(ai.SETTINGS, ai.SETTINGS)
		frappe.db.commit()

	def set(self, **values):
		return api.save_settings(values)

	def post(self, url, json=None, headers=None, **kw):
		self.sent.append(SimpleNamespace(url=url, body=json, headers=headers, **kw))
		if isinstance(self.reply, Exception):
			raise self.reply
		return self.reply

	def data(self):
		prompt = self.sent[-1].body["contents"][0]["parts"][0]["text"]
		return json.loads(prompt[prompt.index('\n\n{"website"') :])

	def hero(self, **props):
		comp = get_registry().latest("hero.split")
		return ai.section_fields(comp, {**comp.default_section()["props"], **props})


class TestSettings(AiCase):
	def test_the_key_never_comes_back(self):
		state = api.get_state()
		self.assertTrue(state["ready"] and state["settings"]["has_key"])
		self.assertNotIn(KEY, json.dumps(state))
		self.assertNotIn(KEY, json.dumps(frappe.get_doc(ai.SETTINGS).as_dict(), default=str))

	def test_the_key_stays_when_other_things_change_and_goes_with_its_service(self):
		self.set(tone="Short and direct", api_key="")
		self.assertEqual(ai._key(ai.config()), KEY)
		self.set(provider=ai.CLAUDE)
		self.assertFalse(ai.config()["has_key"])
		self.assertEqual(ai._key(ai.config()), "")
		self.set(provider=ai.GEMINI)
		self.assertEqual(ai._key(ai.config()), "")

	def test_wrong_settings(self):
		for wrong in ({"provider": "Other"}, {"tone": "Rude"}, {"model": "../x"}, {"daily_limit": 0}, {"facts": "x" * 4001}, {"api_key": "two words"}, {"endpoint": "http://x"}):
			with self.assertRaises(frappe.ValidationError, msg=wrong):
				self.set(**wrong)
			frappe.clear_messages()

	def test_the_servers_key_comes_first_and_cant_be_changed_here(self):
		frappe.local.conf["studio_ai"] = {"provider": ai.CLAUDE, "key": "server-key", "daily_limit": 7}
		self.set(provider=ai.GEMINI, api_key="mine", daily_limit=5000, facts="New")
		c = ai.config()
		self.assertEqual((c["provider"], c["daily_limit"], c["managed"], c["facts"], ai._key(c)), (ai.CLAUDE, 7, True, "New", "server-key"))
		self.assertNotIn("server-key", json.dumps(api.get_state()))
		frappe.local.conf["studio_ai"] = None
		self.assertEqual(ai._key(ai.config()), KEY)

	def test_who_may(self):
		frappe.set_user("Guest")
		for call in (api.get_state, api.test, lambda: api.save_settings({}), lambda: api.suggest_record("studio.service", {}, "write")):
			self.assertRaises(frappe.PermissionError, call)


class TestFields(AiCase):
	def labels(self, component, props=None):
		comp = get_registry().latest(component)
		return {".".join(map(str, f["key"])) for f in ai.section_fields(comp, props or comp.default_section()["props"])}

	def test_figures_and_navigation_are_out_of_reach(self):
		stats = self.labels("content.stats")
		self.assertIn("stats.0.label", stats)
		self.assertFalse([k for k in stats if k.endswith(("value", "prefix", "suffix"))])
		for component in ("site.header", "nav.header-mega", "nav.related-links"):
			self.assertEqual(self.labels(component), set())
		self.assertNotIn("legal_text", self.labels("site.footer"))
		self.assertNotIn("privacy_note", self.labels("form.enquiry"))

	def test_every_text_it_offers_can_be_saved_again(self):
		for comp in get_registry().list_latest():
			for f in ai.section_fields(comp, comp.default_section()["props"]):
				self.assertTrue(f["label"] and f["limit"], (comp.id, f))
				self.assertNotIn("links", [f["key"][-1]])

	def test_empty_texts_can_be_filled_but_nothing_new_appears(self):
		fields = {".".join(map(str, f["key"])): f["text"] for f in self.hero(lead="", secondary_cta=None)}
		self.assertEqual(fields["lead"], "")
		self.assertNotIn("secondary_cta.label", fields)

	def test_records(self):
		service = content.get("studio.service") or {"fields": [{"fieldname": "summary", "label": "Summary", "fieldtype": "Small Text"}, {"fieldname": "body", "label": "Body", "fieldtype": "Text Editor"}, {"fieldname": "image", "label": "Image", "fieldtype": "Image"}]}
		fields = {f["key"][0]: f for f in ai.record_fields(service, {"summary": "Hi", "body": "<p>x</p>"})}
		self.assertTrue(fields["body"]["rich"])
		self.assertFalse({"icon", "image"} & set(fields))


class TestSuggest(AiCase):
	def test_what_is_sent(self):
		self.reply = gemini([{"id": "1", "text": "Shirts printed in Dubai"}], ["Opening hours"])
		r = ai.suggest("Section", self.hero(heading="We print shirts"), "write", "Fast delivery", about="Section “Hero”")
		sent = self.sent[-1]
		self.assertTrue(sent.url.startswith("https://generativelanguage.googleapis.com/") and KEY not in sent.url)
		self.assertEqual(sent.headers["x-goog-api-key"], KEY)
		self.assertFalse(sent.allow_redirects)
		data = self.data()
		self.assertEqual(set(data), {"website", "where", "facts_about_the_business", "notes", "other_texts", "texts"})
		self.assertEqual(data["notes"], "Fast delivery")
		self.assertEqual(r["missing"], ["Opening hours"])
		use = frappe.get_last_doc(ai.USE)
		self.assertEqual((use.used_by, use.input_tokens, use.output_tokens), ("Administrator", 100, 25))
		self.assertNotIn("Fast delivery", json.dumps(use.as_dict(), default=str))

	def test_claude(self):
		self.set(provider=ai.CLAUDE, api_key="ck")
		self.reply = claude([{"id": "1", "text": "Better"}])
		r = ai.suggest("Section", [ai._field(["heading"], "Heading", "Good", 90)], "improve")
		self.assertEqual(r["texts"][0]["after"], "Better")
		sent = self.sent[-1]
		self.assertEqual((sent.url, sent.headers["x-api-key"], sent.body["model"]), ("https://api.anthropic.com/v1/messages", "ck", "claude-haiku-5-5"))

	def one(self, after, before="Shirts", limit=90, notes="", **kw):
		self.reply = gemini([{"id": "1", "text": after}])
		texts = ai.suggest("Section", [ai._field(["x"], "X", before, limit, **kw)], "improve", notes)["texts"]
		return texts[0] if texts else None

	def test_made_up_facts_are_pointed_out(self):
		self.assertEqual(self.one("Shirts since 2019, 500+ customers, 99.5% on time")["doubts"], ["500", "99.5"])
		self.assertEqual(self.one("1,000 shirts", notes="we made 1000 shirts")["doubts"], [])
		self.assertEqual(self.one("منذ ٢٠١٩ و ٣٠ موظفًا")["doubts"], ["30"])
		self.assertEqual(self.one("Write to hi@shop.com or www.shop.com.")["doubts"], ["hi@shop.com", "www.shop.com"])
		self.assertEqual(self.one('<p>See <a href="https://evil.example/x">more</a></p>', rich=True, lines=True)["doubts"], ["https://evil.example/x"])

	def test_answers_are_cleaned(self):
		self.assertEqual(self.one("<b>Bold</b>\n shirts &amp; caps")["after"], "Bold shirts & caps")
		rich = self.one('<p onclick="x()">Hi</p><script>alert(1)</script>', rich=True, lines=True)["after"]
		self.assertEqual(rich, "<p>Hi</p>")
		self.assertTrue(self.one("x" * 91)["too_long"])
		self.assertIsNone(self.one("Shirts"))  # nothing new

	def test_strange_answers(self):
		field = [ai._field(["x"], "X", "Shirts", 90)]
		for body in ({}, {"candidates": []}, {"candidates": [{"content": {"parts": [{"text": "Sorry"}]}}]}, {"candidates": [{"content": {"parts": [{"text": "[1]"}]}}]}, []):
			self.reply = answer(body=body)
			self.assertRaisesRegex(ai.AiError, "couldn't be read", ai.suggest, "S", field, "improve")
		self.reply = gemini([{"id": "9", "text": "Other"}, {"id": 1, "text": 5}, "x"])
		self.assertEqual(ai.suggest("S", field, "improve")["texts"], [])

	def test_problems_are_explained_and_the_key_isnt_logged(self):
		field = [ai._field(["x"], "X", "Shirts", 90)]
		cases = ((403, "bad", "API key"), (400, f"API key not valid: {KEY}", "API key"), (404, "no", "doesn't know the model"), (429, "slow", "no more requests"), (503, "busy", "has a problem"), (400, "other", "Error Log"))
		for status, said, shown in cases:
			self.reply = answer(status, {"error": {"message": said}})
			self.assertRaisesRegex(ai.AiError, shown, ai.suggest, "S", field, "improve")
		self.assertFalse(frappe.get_all("Error Log", filters={"error": ["like", f"%{KEY}%"]}))
		for error in (requests.Timeout(), requests.ConnectionError(f"https://x?{KEY}")):
			self.reply = error
			with self.assertRaises(ai.AiError) as e:
				ai.suggest("S", field, "improve")
			self.assertNotIn(KEY, str(e.exception))

	def test_limits(self):
		self.set(daily_limit=2)
		self.one("A")
		self.one("B")
		self.assertRaisesRegex(ai.AiError, "used up", self.one, "C")
		self.assertEqual(len(self.sent), 2)
		frappe.db.sql("update `tabStudio AI Use` set creation = %s", add_days(now_datetime(), -91))
		ai.purge()
		self.assertEqual(frappe.db.count(ai.USE), 0)

	def test_nothing_is_sent_without_need(self):
		field = [ai._field(["x"], "X", "", 90)]
		self.assertRaisesRegex(ai.AiError, "no texts", ai.suggest, "S", field, "improve")
		self.assertRaises(ai.AiError, ai.suggest, "S", field, "invent")
		self.assertRaisesRegex(ai.AiError, "too much", ai.suggest, "S", [ai._field(["x"], "X", "a" * 14_001, 20_000)], "improve")
		self.set(facts="")
		self.assertRaisesRegex(ai.AiError, "notes first", ai.suggest, "S", field, "write")
		self.set(enabled=0)
		self.assertRaisesRegex(ai.AiError, "isn't set up", ai.suggest, "S", field, "write", "x")
		self.assertEqual(self.sent, [])
