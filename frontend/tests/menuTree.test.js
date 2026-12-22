import { describe, expect, it } from "vitest";
import { act, blankItem, problems, toItems, toTree } from "@/lib/menuTree";
import * as S from "@/lib/editor/sections";

const items = [
	{ item_id: "a", label: "Services", link_type: "Heading" },
	{ item_id: "b", label: "ERP", link_type: "Page", page: "p1", parent_item_id: "a" },
	{ item_id: "c", label: "About", link_type: "Page", page: "p2" },
];
const show = (tree) => tree.map((n) => n.label + (n.children.length ? `(${n.children.map((c) => c.label)})` : "")).join(" ");
const keyOf = (tree, label) => tree.flatMap((n) => [n, ...n.children]).find((n) => n.label === label).key;

describe("editing a menu", () => {
	it("survives a round trip", () => {
		const back = toItems(toTree(items));
		expect(back.map((i) => [i.item_id, i.parent_item_id])).toEqual([["a", null], ["b", "a"], ["c", null]]);
	});
	it("moves items and changes their level", () => {
		const t = toTree(items);
		expect(show(act(t, keyOf(t, "About"), "up"))).toBe("About Services(ERP)");
		expect(show(act(t, keyOf(t, "About"), "in"))).toBe("Services(ERP,About)");
		expect(show(act(t, keyOf(t, "ERP"), "out"))).toBe("Services ERP About");
		expect(show(act(t, keyOf(t, "Services"), "remove"))).toBe("About");
		expect(act(t, keyOf(t, "Services"), "in")).toBe(t);
		expect(show(t)).toBe("Services(ERP) About");
	});
	it("names what is missing", () => {
		const n = blankItem();
		expect(n.item_id).toMatch(/^m_[a-z2-7]{10}$/);
		expect(Object.values(problems([n]))).toEqual(["Give this item a name."]);
		n.label = "Shop";
		expect(Object.values(problems([n]))).toEqual(["Choose the page it opens."]);
		n.link_type = "Heading";
		expect(problems([n])).toEqual({});
	});
});

describe("a shared header", () => {
	it("leaves its settings out of the page", () => {
		const row = { section_id: "s", component: "site.header", block: "b1", props: { cta: 1 }, style: {}, anchor: "top" };
		expect(S.forPage([row])[0]).toEqual({ section_id: "s", component: "site.header", block: "b1", anchor: "top" });
		expect(S.forPage([{ ...row, block: null }])[0].props).toEqual({ cta: 1 });
		expect(S.duplicateOf(row).block).toBe(null);
	});
});
