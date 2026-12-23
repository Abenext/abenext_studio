// Words and grouping for the Revision history screen.
export const REASON = {
	Created: "Created",
	Manual: "Saved version",
	"Autosave checkpoint": "Saved while editing",
	"Pre-publish": "Published",
	"Pre-restore": "Before a restore",
	"Template install": "Template installed",
};

export const KIND = {
	added: { label: "Not in this version", tone: "warning" },
	removed: { label: "Only in this version", tone: "success" },
	changed: { label: "Different", tone: "info" },
	moved: { label: "Order", tone: "neutral" },
};

// Documents in the order the server sent them, one entry per group; only those whose name matches the search.
export function groupDocuments(documents, search = "") {
	const words = search.trim().toLowerCase();
	const groups = [];
	for (const doc of documents) {
		if (words && !`${doc.label} ${doc.group}`.toLowerCase().includes(words)) continue;
		let group = groups.find((g) => g.label === doc.group);
		if (!group) groups.push((group = { label: doc.group, items: [] }));
		group.items.push(doc);
	}
	return groups;
}

export const docKey = (doc) => `${doc.doctype}:${doc.name}`;

export function versionTitle(version) {
	return version.published_in ? `Published in #${version.published_in}` : REASON[version.reason] || version.reason;
}
