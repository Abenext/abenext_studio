import { describe, expect, it } from "vitest";
import { NAV_GROUPS, NAV_ITEMS, findNavItem } from "../src/lib/nav";
import { AREAS } from "../src/lib/areas";

describe("navigation", () => {
	it("matches the approved information architecture groups", () => {
		expect(NAV_GROUPS.map((g) => g.label)).toEqual(["Workspace", "Design & content", "Manage"]);
	});
	it("has unique keys and paths", () => {
		expect(new Set(NAV_ITEMS.map((i) => i.key)).size).toBe(NAV_ITEMS.length);
		expect(new Set(NAV_ITEMS.map((i) => i.path)).size).toBe(NAV_ITEMS.length);
	});
	it("describes every planned area and names its milestone", () => {
		for (const item of NAV_ITEMS.filter((i) => i.status === "planned")) {
			expect(AREAS[item.key], item.key).toBeTruthy();
			expect(item.milestone, item.key).toBeTruthy();
		}
	});
	it("finds items by key", () => {
		expect(findNavItem("motion").capability).toBe("design");
		expect(findNavItem("publish").status).toBe("ready"); // every Studio role can see publishing status
		expect(findNavItem("licence").capability).toBeUndefined(); // reachable for everyone in every licence state
		expect(findNavItem("nope")).toBeNull();
		expect(findNavItem("media").status).toBe("ready");
		expect(findNavItem("content").status).toBe("ready");
	});
});
