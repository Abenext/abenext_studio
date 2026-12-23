import { describe, expect, it } from "vitest";
import { addedText, batches, missing, stockLabel } from "@/lib/erpProducts";

describe("ERPNext products", () => {
	it("sends items in small groups", () => {
		expect(batches([1, 2, 3, 4, 5], 2)).toEqual([[1, 2], [3, 4], [5]]);
		expect(batches([])).toEqual([]);
	});
	it("says what's missing", () => {
		expect(missing({ show_price: false, show_stock: false })).toMatch(/what to show/);
		expect(missing({ show_price: true })).toMatch(/price list/);
		expect(missing({ show_price: false, show_stock: true })).toMatch(/company/);
		expect(missing({ show_price: true, price_list: "Retail", show_stock: true, company: "Oasis" })).toBe("");
	});
	it("counts what happened", () => {
		expect(addedText(1, 1, 0)).toBe("1 product added.");
		expect(addedText(3, 5, 1)).toBe("3 products added. 1 was already there.");
	});
	it("never shows a quantity", () => expect([stockLabel("in"), stockLabel("out"), stockLabel(null)]).toEqual(["In stock", "Out of stock", ""]));
});
