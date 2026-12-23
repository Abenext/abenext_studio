// Small rules of the ERPNext product screens.
export const PER_REQUEST = 20; // api/erp_products.py, MAX_AT_ONCE

export function batches(list, size = PER_REQUEST) {
	const out = [];
	for (let i = 0; i < list.length; i += size) out.push(list.slice(i, i + size));
	return out;
}
export const stockLabel = (s) => ({ in: "In stock", out: "Out of stock" })[s] || "";

/** What still has to be chosen before products from ERPNext can be switched on, or "". */
export function missing(s) {
	if (!s.show_price && !s.show_stock) return "Choose what to show: prices, stock or both.";
	if (s.show_price && !s.price_list) return "Choose a price list.";
	if (s.show_stock && !s.company) return "Choose the company whose stock counts.";
	return "";
}
/** "3 products added. 1 was already there." */
export function addedText(added, asked, failed) {
	const there = asked - added - failed;
	const parts = [`${added} product${added === 1 ? "" : "s"} added.`];
	if (there > 0) parts.push(`${there} ${there === 1 ? "was" : "were"} already there.`);
	return parts.join(" ");
}
