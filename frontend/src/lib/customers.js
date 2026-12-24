// Filters for the Customers screen.
export const needsAttention = (w) => w.notes.some((n) => n.tone !== "info");

export function pick(websites, { search = "", only = "all" } = {}) {
	const words = search.toLowerCase().split(/\s+/).filter(Boolean);
	return websites.filter((w) => {
		if (only === "attention" && !needsAttention(w)) return false;
		const c = w.customer || {};
		const text = [w.name, w.site, w.address, c.business, c.person, c.email].filter(Boolean).join(" ").toLowerCase();
		return words.every((word) => text.includes(word));
	});
}
