import { describe, expect, it } from "vitest";
import { approvalText, invitation, linkState } from "../src/lib/reviews";

describe("client review", () => {
	it("says where a link stands", () => {
		expect(linkState({ open: true }).label).toBe("Open");
		expect(linkState({ open: false }).label).toBe("Ended");
		expect(linkState({ open: false, disabled: true }).label).toBe("Turned off");
		expect(linkState({ open: true, approved_at: "x", changes_since: 0 }).label).toBe("Approved");
		expect(linkState({ open: true, approved_at: "x", changes_since: 2 }).label).toBe("Open");
	});
	it("counts changes after an approval", () => {
		expect(approvalText({})).toBe("");
		expect(approvalText({ approved_at: "x", changes_since: 0 })).toContain("exactly as approved");
		expect(approvalText({ approved_at: "x", changes_since: 1 })).toContain("1 thing has");
	});
	it("writes a message with the link on its own line", () => {
		expect(invitation({ url: "https://a.example/x" }, "Bakery", "6 January").split("\n")[1]).toBe("https://a.example/x");
	});
});
