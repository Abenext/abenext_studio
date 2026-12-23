import { describe, expect, it } from "vitest";
import { COLOR_GROUPS, applyPreset, cleanHex, firstFont, presetOf, weightName } from "@/lib/branding";

const presets = { corners: { square: { sm: 0, md: 0 }, soft: { sm: 4, md: 6 } }, scale: { regular: { h1: [32, 48] } }, density: { regular: [64, 112] } };
const tokens = { type: { scale: { h1: [32, 48] }, families: {} }, shape: { radius: { md: 6, sm: 4 }, shadow: {} }, space: { section: [60, 100], base: 4 } };

describe("branding", () => {
	it("recognises presets whatever the order of their values", () => {
		expect(presetOf("corners", tokens, presets)).toBe("soft");
		expect(presetOf("scale", tokens, presets)).toBe("regular");
		expect(presetOf("density", tokens, presets)).toBe(null);
	});
	it("applies a preset and leaves the rest alone", () => {
		const next = applyPreset("density", "regular", tokens, presets);
		expect(next.space).toEqual({ section: [64, 112], base: 4 });
		expect(tokens.space.section).toEqual([60, 100]);
	});
	it("reads colours and font names", () => {
		expect(cleanHex("ABC")).toBe("#aabbcc");
		expect(cleanHex(" #1D4ED8 ")).toBe("#1d4ed8");
		expect(cleanHex("blue")).toBe(null);
		expect(firstFont("'IBM Plex Mono', monospace")).toBe("IBM Plex Mono");
	});
	it("names every colour once", () => {
		const keys = COLOR_GROUPS.flatMap((g) => Object.keys(g.keys));
		expect(new Set(keys).size).toBe(33);
		expect(keys.length).toBe(33);
	});
});

describe("weightName", () => {
	it("says what a font file is", () => {
		expect(weightName("400", "normal")).toBe("Regular");
		expect(weightName("700", "italic")).toBe("Bold, italic");
		expect(weightName("350", "normal")).toBe("Weight 350");
		expect(weightName("100 900", "normal")).toBe("All weights from 100 to 900");
	});
});
