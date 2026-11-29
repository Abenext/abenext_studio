import { describe, expect, it } from "vitest";
import { slugify, timeAgo } from "../src/lib/format";

describe("format", () => {
	it("slugifies titles like the server", () => {
		expect(slugify("About Us!")).toBe("about-us");
		expect(slugify("  --Hello   World--  ")).toBe("hello-world");
		expect(slugify("")).toBe("");
	});
	it("describes times relative to now", () => {
		const now = new Date("2026-11-29T10:00:00");
		expect(timeAgo("2026-11-29 09:59:50", now)).toBe("just now");
		expect(timeAgo("2026-11-29 09:58:00", now)).toBe("2 minutes ago");
		expect(timeAgo("2026-11-29 07:00:00", now)).toBe("3 hours ago");
		expect(timeAgo(null, now)).toBe("");
	});
});
