import { describe, expect, it } from "vitest";
import { progressText } from "@/lib/publishing";

describe("progressText", () => {
	it("has nothing to say without a publication", () => expect(progressText(null).title).toBe(""));
	it("waits and checks without a percentage", () => {
		expect(progressText({ seq: 7, status: "Queued" })).toMatchObject({ title: "Publication #7 is waiting to start", percent: null });
		expect(progressText({ seq: 7, status: "Validating" })).toMatchObject({ title: "Checking publication #7", percent: null });
	});
	it("counts pages, and never says 100 before it's live", () => {
		expect(progressText({ seq: 7, status: "Rendering", done: 50, total: 200 })).toMatchObject({ title: "Building publication #7: 25%", detail: "100 pages.", percent: 25 });
		expect(progressText({ seq: 7, status: "Rendering", done: 200, total: 200 }).percent).toBe(99);
		expect(progressText({ seq: 7, status: "Rendering" }).percent).toBe(0);
	});
});
