import { describe, expect, it } from "vitest";
import { applyToForm, applyToSection, taskOptions, withTicks } from "@/lib/ai";

describe("writing help", () => {
	const text = (o) => ({ key: ["heading"], before: "Old", after: "New", doubts: [], too_long: false, ...o });
	it("ticks only what needs no second look", () => {
		expect(withTicks([text(), text({ doubts: ["20"] }), text({ too_long: true })]).map((t) => t.take)).toEqual([true, false, false]);
	});
	it("puts texts where they belong and leaves the original alone", () => {
		const section = { props: { heading: "Old", items: [{ title: "A" }, { title: "B" }] } };
		const next = applyToSection(section, [text(), text({ key: ["items", 1, "title"], before: "B", after: "C" })]);
		expect(next.props).toEqual({ heading: "New", items: [{ title: "A" }, { title: "C" }] });
		expect(section.props.heading).toBe("Old");
	});
	it("doesn't overwrite what changed in the meantime", () => {
		expect(applyToSection({ props: { heading: "Newer" } }, [text()]).props.heading).toBe("Newer");
		const form = { heading: "Newer", summary: null };
		applyToForm(form, [text(), text({ key: ["summary"], before: "" })]);
		expect(form).toEqual({ heading: "Newer", summary: "New" });
	});
	it("names the website's language", () => {
		expect(taskOptions("Urdu").at(-1).label).toBe("Translate into Urdu");
	});
});
