import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { NAV_GROUPS, NAV_ITEMS, findNavItem, navGroups } from "../src/lib/nav";

describe("navigation", () => {
	it("matches the approved information architecture groups", () => {
		expect(NAV_GROUPS.map((g) => g.label)).toEqual(["Workspace", "Design & content", "Manage"]);
	});
	it("has unique keys and paths", () => {
		expect(new Set(NAV_ITEMS.map((i) => i.key)).size).toBe(NAV_ITEMS.length);
		expect(new Set(NAV_ITEMS.map((i) => i.path)).size).toBe(NAV_ITEMS.length);
	});
	it("opens a real screen for every item", () => {
		const router = readFileSync("src/router.js", "utf8");
		const views = router.match(/const VIEWS = \{(.*?)\}/s)[1];
		for (const item of NAV_ITEMS.filter((i) => i.key !== "overview")) expect(views, item.key).toContain(`${item.key}:`);
	});
	it("shows Customers only on the sign-up site", () => {
		const keys = (boot) => navGroups(boot).flatMap((g) => g.items.map((i) => i.key));
		expect(keys({})).not.toContain("customers");
		expect(keys({ customers: true, website: { exists: true } })).toHaveLength(NAV_ITEMS.length);
	});
	it("leaves out the website's areas on a site without a website", () => {
		const keys = (boot) => navGroups(boot).flatMap((g) => g.items.map((i) => i.key));
		expect(keys({ customers: true, website: { exists: false } })).toEqual(["overview", "templates", "customers", "licence", "access"]);
		expect(keys({ website: { exists: true } })).toContain("settings");
	});
	it("finds items by key", () => {
		expect(findNavItem("motion").capability).toBe("design");
		expect(findNavItem("publish").capability).toBeUndefined(); // every Studio role can see publishing status
		expect(findNavItem("licence").capability).toBeUndefined(); // reachable for everyone in every licence state
		expect(findNavItem("nope")).toBeNull();
	});
});
