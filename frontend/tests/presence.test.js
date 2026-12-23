import { describe as group, expect, it } from "vitest";
import { describe } from "@/lib/presence";

const at = (name, more = {}) => ({ name, me: false, here: true, spot: null, block: null, ...more });
const spotName = (id) => ({ s_1: "Hero" })[id] || "";

group("describe", () => {
	it("says nothing when nobody else is there", () => expect(describe([])).toBe(""));
	it("names one person and their section", () => {
		expect(describe([at("Ayesha")])).toBe("Ayesha is also editing this page.");
		expect(describe([at("Ayesha", { spot: "s_1" })], { spotName })).toBe("Ayesha is also editing this page, in “Hero”.");
		expect(describe([at("Ayesha", { spot: "gone" })], { spotName })).toBe("Ayesha is also editing this page.");
	});
	it("names several people once each", () => {
		expect(describe([at("Ayesha"), at("Ayesha"), at("Omar"), at("Sana")])).toBe("Ayesha, Omar and Sana are also editing this page.");
	});
	it("warns about the same section", () => {
		expect(describe([at("Ayesha", { spot: "s_1" }), at("Omar")], { spot: "s_1", spotName })).toMatch(/^Ayesha is in this section too/);
	});
	it("mentions the shared header only when this page has it", () => {
		const people = [at("Omar", { here: false, block: "b1" })];
		expect(describe(people, { blocks: ["b1"] })).toMatch(/^Omar is changing the shared header or footer/);
		expect(describe(people, { blocks: ["b2"] })).toBe("");
	});
	it("tells people about their own second tab", () => {
		expect(describe([at("Me", { me: true })], { what: "this menu" })).toBe("You have this menu open in another tab or window too.");
	});
});
