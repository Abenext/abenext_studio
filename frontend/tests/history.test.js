import { describe, expect, it } from "vitest";
import { groupDocuments, versionTitle } from "../src/lib/history";
import { changedFields, nextNetwork, websiteForm } from "../src/lib/settings";

describe("revision history", () => {
	const docs = [
		{ doctype: "Studio Page", name: "a", group: "Pages", label: "Home" },
		{ doctype: "Studio Menu", name: "m", group: "Menus", label: "Header" },
		{ doctype: "Studio Page", name: "b", group: "Pages", label: "Contact" },
	];
	it("groups items and finds them by name or kind", () => {
		expect(groupDocuments(docs).map((g) => [g.label, g.items.length])).toEqual([["Pages", 2], ["Menus", 1]]);
		expect(groupDocuments(docs, " cont ")[0].items[0].label).toBe("Contact");
		expect(groupDocuments(docs, "menus")).toHaveLength(1);
		expect(groupDocuments(docs, "nothing")).toEqual([]);
	});
	it("names a version by its publication first, then by why it was kept", () => {
		expect(versionTitle({ reason: "Manual", published_in: 4 })).toBe("Published in #4");
		expect(versionTitle({ reason: "Pre-restore" })).toBe("Before a restore");
		expect(versionTitle({ reason: "Something new" })).toBe("Something new");
	});
});

describe("settings", () => {
	it("sends only what changed", () => {
		const site = { website_name: "Bakery", tagline: null, social_links: [{ network: "X", url: "https://x.com/a" }] };
		const form = websiteForm(site);
		expect(changedFields(form, websiteForm(site))).toEqual({});
		form.tagline = "Fresh";
		form.social_links[0].url = "https://x.com/b";
		expect(Object.keys(changedFields(form, websiteForm(site)))).toEqual(["tagline", "social_links"]);
		expect(site.social_links[0].url).toBe("https://x.com/a");
	});
	it("suggests a network that isn't used yet", () => {
		expect(nextNetwork(["LinkedIn", "X"], [{ network: "LinkedIn" }])).toBe("X");
		expect(nextNetwork(["X"], [{ network: "X" }])).toBe("Other");
	});
});
