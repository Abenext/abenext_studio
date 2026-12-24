import { describe, expect, it } from "vitest";
import { needsAttention, pick } from "../src/lib/customers";

const list = [
	{ name: "Bloom", site: "bloom.example.com", customer: { person: "Amira", email: "a@bloom.test" }, notes: [{ tone: "warning" }] },
	{ name: "Oak", site: "oak.example.com", customer: null, notes: [{ tone: "info" }] },
];
const names = (options) => pick(list, options).map((w) => w.name);

describe("customers", () => {
	it("counts only errors and warnings as something to do", () => {
		expect(list.map(needsAttention)).toEqual([true, false]);
		expect(names({ only: "attention" })).toEqual(["Bloom"]);
	});
	it("finds a website by name, address or customer", () => {
		expect(names({})).toEqual(["Bloom", "Oak"]);
		expect(names({ search: "OAK.example" })).toEqual(["Oak"]);
		expect(names({ search: "amira bloom" })).toEqual(["Bloom"]);
		expect(names({ search: "nobody" })).toEqual([]);
	});
});
