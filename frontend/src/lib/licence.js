// What the licence banner says (contract states: active, grace, read_only). Dates come from the server.
export function day(value) {
	if (!value) return "";
	const [y, m, d] = String(value).split("-").map(Number);
	return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

export function banner(licence, canManage) {
	if (!licence || licence.state === "active") return null;
	if (licence.state === "grace") {
		return {
			tone: "warning",
			title: `The licence ended on ${day(licence.paid_through)}.`,
			text: `Everything keeps working until ${day(licence.grace_until)}. Renew before then to keep editing and publishing.`,
			action: canManage ? "See licence" : null,
		};
	}
	return {
		tone: licence.activated ? "error" : "info",
		title: licence.message || "Studio is view-only.",
		text: licence.activated
			? "You can view everything, and your published website stays online. Editing and publishing start again when the licence is active."
			: "You can look around. Editing and publishing start once Studio is activated.",
		action: canManage ? (licence.activated ? "See licence" : "Activate Studio") : null,
	};
}
