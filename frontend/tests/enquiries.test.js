import { describe, expect, it } from "vitest";
import { phoneLink, replyLink, toneOf, totalOf } from "../src/lib/enquiries";

describe("enquiries", () => {
	it("prepares a reply that quotes the message and can't add other mail headers", () => {
		const link = replyLink({ full_name: "Sara", email: "sara@example.com?bcc=x@example.com", message: "Hi & hello\nBye" }, "Bakery");
		const url = new URL(link);
		expect(decodeURIComponent(url.pathname)).toBe("sara@example.com?bcc=x@example.com");
		expect([...url.searchParams.keys()]).toEqual(["subject", "body"]);
		expect(url.searchParams.get("body")).toContain("> Hi & hello\r\n> Bye");
	});
	it("dials numbers and leaves spam out of the total", () => {
		expect(phoneLink("+92 (300) 123-4567")).toBe("tel:+923001234567");
		expect(totalOf({ New: 1, Contacted: 2, Closed: 3, Spam: 9 })).toBe(6);
		expect(toneOf("Unknown")).toBe("neutral");
	});
});
