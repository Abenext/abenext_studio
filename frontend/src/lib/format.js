// Small display helpers.
export function timeAgo(value, now = new Date()) {
	if (!value) return "";
	const date = new Date(String(value).replace(" ", "T"));
	const s = Math.round((now - date) / 1000);
	if (Number.isNaN(s)) return "";
	if (s < 45) return "just now";
	const m = Math.round(s / 60);
	if (m < 60) return `${m} minute${m === 1 ? "" : "s"} ago`;
	const h = Math.round(m / 60);
	if (h < 24) return `${h} hour${h === 1 ? "" : "s"} ago`;
	const d = Math.round(h / 24);
	if (d < 30) return `${d} day${d === 1 ? "" : "s"} ago`;
	return date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

// Arabic and Urdu letters in Latin ones, to suggest an address; the same list as in engine/routing.py.
const LATIN = { ا: "a", أ: "a", إ: "i", آ: "a", ب: "b", پ: "p", ت: "t", ٹ: "t", ث: "th", ج: "j", چ: "ch", ح: "h", خ: "kh", د: "d", ڈ: "d", ذ: "dh", ر: "r", ڑ: "r", ز: "z", ژ: "zh", س: "s", ش: "sh", ص: "s", ض: "d", ط: "t", ظ: "z", ع: "a", غ: "gh", ف: "f", ق: "q", ك: "k", ک: "k", گ: "g", ل: "l", م: "m", ن: "n", ں: "n", ه: "h", ہ: "h", ھ: "h", ة: "a", و: "w", ؤ: "w", ي: "y", ی: "y", ى: "a", ئ: "y", ے: "e" };

export function slugify(text) {
	return (
		String(text || "")
			.toLowerCase()
			.replace(/[\u0621\u0640\u064b-\u0655\u0670]/g, "")
			.replace(/[\u0600-\u06ff]/g, (c) => LATIN[c] || " ")
			.replace(/[^a-z0-9]+/g, "-")
			.replace(/^-+|-+$/g, "")
			.replace(/-{2,}/g, "-")
			.slice(0, 80) || ""
	);
}

export function fileSize(bytes) {
	if (!bytes) return "0 KB";
	if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`;
	if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
	return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

// How a redirect stands compared with the live website (api/redirects.py `state`).
export const REDIRECT_STATE = {
	live: { label: "Live", tone: "success" },
	new: { label: "Not published yet", tone: "neutral" },
	changed: { label: "Changed, not published", tone: "warning" },
	off: { label: "Off", tone: "neutral" },
	off_pending: { label: "Off after publishing", tone: "warning" },
};
