"""The language of a website: its direction, the fixed words sections and the engine show, and its letters.

What people write in Studio is shown as they wrote it. This module covers the rest: form labels, the menu button,
the cookie banner, "Page not found". A word without a translation stays in English. Published pages keep the
language they were published with. One language per website (R88).
"""

from html import escape

from abenext_studio.engine import fonts

DEFAULT = "English"

# English: (Arabic, Urdu)
WORDS = {
	"Skip to content": ("تخطَّ إلى المحتوى", "مواد پر جائیں"),
	"Main": ("القائمة الرئيسية", "مرکزی مینو"),
	"Menu": ("القائمة", "مینو"),
	"More links": ("روابط أخرى", "مزید روابط"),
	"Breadcrumb": ("مسار التنقل", "صفحے کا راستہ"),
	"At a glance": ("لمحة سريعة", "ایک نظر میں"),
	"Related pages": ("صفحات ذات صلة", "متعلقہ صفحات"),
	"Kinds of step": ("أنواع الخطوات", "مراحل کی اقسام"),
	"Pictures": ("الصور", "تصاویر"),
	"Picture {0} of {1}": ("الصورة {0} من {1}", "تصویر {0} از {1}"),
	"Other products": ("منتجات أخرى", "دیگر مصنوعات"),
	"Show a category": ("عرض فئة", "زمرہ دکھائیں"),
	"Everything": ("الكل", "سب"),
	"Name": ("الاسم", "نام"),
	"Problem:": ("المشكلة:", "مسئلہ:"),
	"Outcome:": ("النتيجة:", "نتیجہ:"),
	"Working": ("جارٍ العمل", "کام جاری ہے"),
	"Illustrative image": ("صورة توضيحية", "وضاحتی تصویر"),
	"Search": ("بحث", "تلاش"),
	"In stock": ("متوفر", "دستیاب ہے"),
	"Out of stock": ("غير متوفر حاليًا", "ابھی دستیاب نہیں"),
	"From {0}": ("ابتداءً من {0}", "{0} سے شروع"),
	"All rights reserved.": ("جميع الحقوق محفوظة.", "جملہ حقوق محفوظ ہیں۔"),
	# enquiry form
	"Full name": ("الاسم الكامل", "پورا نام"),
	"Email": ("البريد الإلكتروني", "ای میل"),
	"Company": ("الشركة", "کمپنی"),
	"Phone": ("الهاتف", "فون"),
	"(optional)": ("(اختياري)", "(اختیاری)"),
	"message": ("الرسالة", "پیغام"),
	"I'm interested in": ("موضوع الاهتمام", "دلچسپی کا موضوع"),
	"How can we help?": ("كيف يمكننا مساعدتك؟", "ہم آپ کی کیا مدد کر سکتے ہیں؟"),
	"Leave this field empty": ("اترك هذا الحقل فارغًا", "یہ خانہ خالی چھوڑیں"),
	"Send message": ("إرسال الرسالة", "پیغام بھیجیں"),
	"Thank you. Your message has been sent.": ("شكرًا لك. تم إرسال رسالتك.", "شکریہ۔ آپ کا پیغام بھیج دیا گیا ہے۔"),
	"We couldn't send your message. Please check the details and try again.": (
		"تعذّر إرسال رسالتك. يُرجى مراجعة البيانات والمحاولة مرة أخرى.",
		"آپ کا پیغام نہیں بھیجا جا سکا۔ براہِ کرم تفصیلات دیکھ کر دوبارہ کوشش کریں۔",
	),
	"Please enter your name and a message.": ("يُرجى كتابة اسمك ورسالتك.", "براہِ کرم اپنا نام اور پیغام لکھیں۔"),
	"Please enter a valid email address.": ("يُرجى كتابة بريد إلكتروني صحيح.", "براہِ کرم درست ای میل لکھیں۔"),
	"Please shorten your {0}.": ("يُرجى اختصار هذا الحقل: {0}.", "براہِ کرم اسے مختصر کریں: {0}۔"),
	"Choose…": ("اختر…", "منتخب کریں…"),
	"Files": ("الملفات", "فائلیں"),
	"Up to {0} files, {1} MB each: {2}": ("حتى {0} ملفات، {1} ميغابايت لكل ملف: {2}", "زیادہ سے زیادہ {0} فائلیں، ہر ایک {1} ایم بی تک: {2}"),
	"Please answer: {0}": ("يُرجى الإجابة عن: {0}", "براہِ کرم جواب دیں: {0}"),
	"Please check: {0}": ("يُرجى التحقق من: {0}", "براہِ کرم دوبارہ دیکھیں: {0}"),
	"Please send at most {0} files.": ("يُرجى إرسال {0} ملفات كحد أقصى.", "براہِ کرم زیادہ سے زیادہ {0} فائلیں بھیجیں۔"),
	"{0} is larger than {1} MB.": ("حجم الملف {0} أكبر من {1} ميغابايت.", "{0} کا سائز {1} ایم بی سے زیادہ ہے۔"),
	"{0} can't be sent. Accepted: {1}": ("لا يمكن إرسال {0}. الأنواع المقبولة: {1}", "{0} نہیں بھیجی جا سکتی۔ قابلِ قبول: {1}"),
	"Files can't be sent at the moment. Please send your message without them.": (
		"لا يمكن إرسال الملفات حاليًا. يُرجى إرسال رسالتك من دونها.",
		"ابھی فائلیں نہیں بھیجی جا سکتیں۔ براہِ کرم اپنا پیغام فائلوں کے بغیر بھیجیں۔",
	),
	# page not found
	"Page not found": ("الصفحة غير موجودة", "صفحہ نہیں ملا"),
	"The page you were looking for isn't here. It may have moved.": (
		"الصفحة التي تبحث عنها ليست هنا. ربما نُقلت إلى عنوان آخر.",
		"آپ جو صفحہ تلاش کر رہے ہیں وہ یہاں نہیں ہے۔ ہو سکتا ہے اس کا پتہ بدل گیا ہو۔",
	),
	"Go to the home page": ("العودة إلى الصفحة الرئيسية", "مرکزی صفحے پر جائیں"),
	# cookie banner
	"Cookies": ("ملفات تعريف الارتباط", "کوکیز"),
	"Decline": ("رفض", "مسترد کریں"),
	"Accept": ("قبول", "قبول کریں"),
	"Cookie choices": ("خيارات ملفات تعريف الارتباط", "کوکیز کا انتخاب"),
	"We'd like to use Google Analytics cookies to see how this website is used. They are only set if you accept.": (
		"نودّ استخدام ملفات تعريف الارتباط من Google Analytics لنعرف كيف يُستخدم هذا الموقع. لن تُحفظ إلا إذا وافقت.",
		"ہم Google Analytics کی کوکیز استعمال کرنا چاہتے ہیں تاکہ جان سکیں کہ یہ ویب سائٹ کیسے استعمال ہوتی ہے۔ یہ صرف آپ کی اجازت سے محفوظ ہوں گی۔",
	),
}
# Words the page's scripts show. They read window.StudioWords and fall back to English.
SCRIPT_WORDS = {
	"Please fill in your name, a valid email and your message.": (
		"يُرجى كتابة اسمك وبريد إلكتروني صحيح ورسالتك.",
		"براہِ کرم اپنا نام، درست ای میل اور پیغام لکھیں۔",
	),
	"I'm interested in: ": ("أرغب في الاستفسار عن: ", "استفسار کا موضوع: "),
	"Too many messages from this connection. Please try again later.": (
		"وصلتنا رسائل كثيرة من هذا الاتصال. يُرجى المحاولة لاحقًا.",
		"اس کنکشن سے بہت زیادہ پیغامات آئے ہیں۔ براہِ کرم کچھ دیر بعد کوشش کریں۔",
	),
	"We couldn't reach the server. Please check your connection and try again.": (
		"تعذّر الوصول إلى الخادم. يُرجى التحقق من اتصالك والمحاولة مرة أخرى.",
		"سرور سے رابطہ نہیں ہو سکا۔ براہِ کرم اپنا انٹرنیٹ دیکھ کر دوبارہ کوشش کریں۔",
	),
	"Please fill in the marked fields.": ("يُرجى تعبئة الحقول المحددة.", "براہِ کرم نشان زدہ خانے پُر کریں۔"),
	"1 product shown": ("عدد المنتجات المعروضة: 1", "دکھائی گئی مصنوعات: 1"),
	"{0} products shown": ("عدد المنتجات المعروضة: {0}", "دکھائی گئی مصنوعات: {0}"),
	"Pause animation": ("إيقاف الحركة", "حرکت روکیں"),
	"Play animation": ("تشغيل الحركة", "حرکت چلائیں"),
}


class Language:
	"""`font` completes theme fonts that have none of the language's letters."""

	def __init__(self, name: str, code: str, script: str | None = None, column: int | None = None, font: str | None = None):
		self.name, self.code, self.script, self.font = name, code, script, font
		self.rtl = script == "arabic"
		self.words = {} if column is None else {k: v[column] for k, v in WORDS.items()}
		self._script_words = {} if column is None else {k: v[column] for k, v in SCRIPT_WORDS.items()}

	@property
	def attributes(self) -> str:
		return f'lang="{escape(self.code)}"' + (' dir="rtl"' if self.rtl else "")

	def word(self, text: str) -> str:
		return self.words.get(text, text)

	def script_words(self) -> dict:
		return self._script_words

	def companion(self, tokens: dict) -> str | None:
		"""The font to add when the theme's body or heading font lacks the letters."""
		families = tokens["type"]["families"]
		if self.script and not all(fonts.covers(families[role], self.script, self.code) for role in ("body", "heading")):
			return self.font
		return None

	def tokens(self, tokens: dict) -> dict:
		"""The theme with the companion font behind each font without the letters, so names and numbers in Latin
		letters keep the brand's font."""
		if not self.script:
			return tokens
		families = {
			role: value if fonts.covers(value, self.script, self.code) else _insert(value, self.font)
			for role, value in tokens["type"]["families"].items()
		}
		return {**tokens, "type": {**tokens["type"], "families": families}}

	def stylesheets(self, tokens: dict) -> list[str]:
		if not self.rtl:
			return []
		families = self.tokens(tokens)["type"]["families"]
		nastaliq = any("Nastaliq" in families[role] for role in ("body", "heading"))
		return ["rtl.css", *(["nastaliq.css"] if nastaliq else [])]


def _insert(families: str, name: str) -> str:
	first, _comma, rest = families.partition(",")
	return ", ".join(p for p in (first.strip(), f"'{name}'", rest.strip()) if p)


ENGLISH = Language(DEFAULT, "en")
LANGUAGES = {
	DEFAULT: ENGLISH,
	"Arabic": Language("Arabic", "ar", "arabic", 0, "Cairo"),
	"Urdu": Language("Urdu", "ur", "arabic", 1, "Noto Nastaliq Urdu"),
}


def of(website) -> Language:
	"""The language of a website (a document, a captured publication or None)."""
	return LANGUAGES.get((website.get("language") if website else None) or DEFAULT, ENGLISH)


def current() -> Language:
	"""The language visitors see now: the live publication's."""
	import frappe

	from abenext_studio.engine import publish

	row = frappe.db.get_value("Studio Website", {}, ["language", "live_publication"], as_dict=True)
	if row and row.live_publication:
		try:
			live = publish.read_manifest(frappe.get_doc("Studio Publication", row.live_publication)).get("language")
			return LANGUAGES.get(live or DEFAULT, ENGLISH)
		except Exception:
			pass  # a damaged publication: the setting is the next best answer
	return of(row)
