// Words for the Client review screen.
export function linkState(link) {
	if (link.disabled) return { label: "Turned off", tone: "neutral" };
	if (!link.open) return { label: "Ended", tone: "neutral" };
	if (link.approved_at && !link.changes_since) return { label: "Approved", tone: "success" };
	return { label: "Open", tone: "info" };
}

export function approvalText(link) {
	if (!link.approved_at) return "";
	const n = link.changes_since;
	if (!n) return "The drafts are exactly as approved.";
	return n === 1 ? "1 thing has changed since then." : `${n} things have changed since then.`;
}

// A message the person can paste into WhatsApp or an email.
export function invitation(link, websiteName, untilText) {
	return `Please have a look at the draft of ${websiteName || "your website"}:\n${link.url}\n\nYou can write comments on each page, or approve it. The link works until ${untilText}.`;
}
