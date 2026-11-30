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

export function slugify(text) {
	return (
		String(text || "")
			.toLowerCase()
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
