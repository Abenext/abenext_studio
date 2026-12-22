import { describe, expect, it } from "vitest";
import { banner, day } from "../src/lib/licence";

describe("licence banner", () => {
	it("says nothing while the licence is active", () => {
		expect(banner({ state: "active" }, true)).toBeNull();
	});
	it("gives both dates in the grace period", () => {
		const b = banner({ state: "grace", paid_through: "2027-01-11", grace_until: "2027-01-21", activated: true }, true);
		expect(b.title).toContain("11 January 2027");
		expect(b.text).toContain("21 January 2027");
	});
	it("only offers the licence page's actions to administrators", () => {
		const locked = { state: "read_only", activated: true, message: "The Abenext Studio licence has expired." };
		expect(banner(locked, false).action).toBeNull();
		expect(banner(locked, true).action).toBe("See licence");
		expect(banner({ ...locked, activated: false }, true).action).toBe("Activate Studio");
		expect(banner(locked, true).text).toContain("published website stays online");
	});
	it("formats dates without shifting the day", () => {
		expect(day("2027-01-01")).toBe("1 January 2027");
		expect(day(null)).toBe("");
	});
});
