import { describe, expect, it } from "vitest";
import { History } from "@/lib/editor/history";
import { forget, keep, kept } from "@/lib/editor/keep";
import { RenderScope } from "@/lib/editor/scope";
import * as S from "@/lib/editor/sections";

const row = (id, landmark = "none", extra = {}) => ({ section_id: id, component: `x.${landmark}`, label: id, props: {}, landmark, ...extra });
const landmarkOf = (s) => s.landmark;
const ids = (list) => list.map((s) => s.section_id).join("");

describe("editing sections", () => {
	const list = [row("H", "banner"), row("a"), row("b"), row("c"), row("F", "contentinfo")];

	it("moves sections only between the header and the footer", () => {
		expect(ids(S.move(list, 1, 3, landmarkOf))).toBe("HbcaF");
		expect(ids(S.move(list, 1, 99, landmarkOf))).toBe("HbcaF");
		expect(ids(S.move(list, 3, 0, landmarkOf))).toBe("HcabF");
		expect(S.move(list, 0, 2, landmarkOf)).toBe(list);
		expect(S.move(list, 4, 1, landmarkOf)).toBe(list);
	});
	it("adds sections where asked, and headers and footers at the ends", () => {
		expect(ids(S.insertAt(list, 2, row("n"), landmarkOf))).toBe("HanbcF");
		expect(ids(S.insertAt(list, null, row("n"), landmarkOf))).toBe("HabcnF");
		expect(ids(S.insertAt(list, 0, row("n"), landmarkOf))).toBe("HnabcF");
		expect(ids(S.insertAt([row("a")], 1, row("H", "banner"), landmarkOf))).toBe("Ha");
	});
	it("copies a section with its own id and no link name", () => {
		const copy = S.duplicateOf(row("a", "none", { anchor: "services", props: { items: [1] } }));
		expect(copy.section_id).toMatch(/^s_[a-z2-7]{10}$/);
		expect(copy.anchor).toBe(null);
		expect(copy.props).toEqual({ items: [1] });
	});
	it("changes one value without touching the original", () => {
		const s = { props: { items: [{ title: "A" }, { title: "B" }] } };
		const next = S.setPath(s, ["props", "items", 1, "title"], "C");
		expect(next.props.items[1].title).toBe("C");
		expect(s.props.items[1].title).toBe("B");
		expect(next.props.items[0]).toBe(s.props.items[0]);
		expect("lead" in S.setPath({ lead: 1 }, ["lead"], undefined)).toBe(false);
		expect(S.pathText(["props", "items", 1, "title"])).toBe("props.items[1].title");
	});
	it("treats empty values as the server does", () => {
		expect(S.same({ a: "", b: false, c: {} }, {})).toBe(true);
		expect(S.same({ a: 0 }, {})).toBe(false);
		expect(S.same({ a: [1] }, { a: [1, 2] })).toBe(false);
	});
	it("finds the setting behind clicked text or a picture", () => {
		const props = { eyebrow: "Services", heading: "What we do", items: [{ title: "Accounting" }, { title: "Stock & orders", image: { asset: "abc" } }], body: "<p>Hello <b>there</b></p>" };
		expect(S.fieldFor(props, { text: "Stock & orders" })).toEqual(["items", 1, "title"]);
		expect(S.fieldFor(props, { text: "Hello there" })).toEqual(["body"]);
		expect(S.fieldFor(props, { image: true })).toEqual(["items", 1, "image"]);
		expect(S.fieldFor(props, { text: "not here" })).toBe(null);
	});
	it("describes how two versions differ", () => {
		const theirs = [list[0], list[2], row("a", "none", { props: { heading: "x" } }), row("z"), list[4]];
		const d = S.differences(list, theirs);
		expect(d.map((x) => `${x.name}: ${x.what}`)).toEqual(["a: different content", "c: only in your version", "z: only in their version", "Order of sections: different"]);
		expect(S.differences(list, list)).toEqual([]);
		expect(S.asText([row("a", "none", { props: { heading: "Mine", items: [{ title: "T" }] } })], theirs)).toBe("# a\nheading: Mine\nitems 1 title: T");
	});
});

describe("history", () => {
	it("joins quick typing in one field and separates other steps", () => {
		const h = new History();
		h.record("0", "f", 0);
		h.record("1", "f", 500);
		h.record("2", "g", 800);
		h.record("3", "g", 5000);
		expect(h.past).toEqual(["0", "2", "3"]);
		expect(h.undo("4")).toBe("3");
		expect(h.redo("3")).toBe("4");
		h.undo("4");
		h.record("new");
		expect(h.canRedo).toBe(false);
	});
});

describe("edits kept in the browser", () => {
	it("belong to one person and one page", () => {
		keep("a@x", "p1", { base_rev: 3, sections: [row("a")] });
		expect(kept("a@x", "p1").base_rev).toBe(3);
		expect(kept("b@x", "p1")).toBe(null);
		expect(kept("a@x", "p2")).toBe(null);
		forget("a@x", "p1");
		expect(kept("a@x", "p1")).toBe(null);
		expect(keep("a", "p", {}, { setItem() { throw new Error("full"); } })).toBe(false);
	});
});

describe("what still has to be rendered", () => {
	it("keeps an edit made while a render is on its way", () => {
		const r = new RenderScope();
		r.add("a");
		expect(r.take()).toEqual(["a"]);
		r.add("b");
		r.done();
		expect(r.take()).toEqual(["b"]);
	});
	it("hands over the sections of an overtaken or failed render", () => {
		const r = new RenderScope();
		r.add("a");
		r.take();
		r.add("b");
		expect(r.take()).toEqual(["a", "b"]);
		r.done(["b"]);
		expect(r.take()).toEqual(["b"]);
	});
	it("renders the whole page until that has arrived", () => {
		const r = new RenderScope();
		r.all();
		r.add("a");
		expect(r.take()).toBe(null);
		r.add("b");
		expect(r.take()).toBe(null);
		r.done();
		r.add("c");
		expect(r.take()).toEqual(["c"]);
	});
});
