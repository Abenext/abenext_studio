import { describe, expect, it } from "vitest";
import { previewPage, previewUrl, stepIndex, toForm, togglePart } from "../src/lib/start";

describe("start wizard", () => {
	it("finds a step, and starts at the first for an unknown one", () => {
		expect(stepIndex("look")).toBe(2);
		expect(stepIndex("nonsense")).toBe(0);
	});
	it("knows which page the preview shows", () => {
		const at = (url) => previewPage(new URL(url, "https://site.example"));
		expect(at(previewUrl("contact", 3))).toBe("contact");
		expect(at("/studio-preview/start/draft")).toBe("home");
		expect(at("/somewhere/else")).toBe(null);
	});
	it("fills missing answers without losing given ones", () => {
		const form = toForm({ business: { name: "Bakery", country: "" } }, { country: "Oman" });
		expect(form.business.name).toBe("Bakery");
		expect(form.business.country).toBe("");
		expect(form.look.brand).toBe(null);
		expect(toForm({}, { country: "Oman" }).business.country).toBe("Oman");
	});
	it("turns parts off and on once", () => {
		expect(togglePart(["a"], "a", false)).toEqual(["a"]);
		expect(togglePart(["a", "b"], "a", true)).toEqual(["b"]);
	});
});
