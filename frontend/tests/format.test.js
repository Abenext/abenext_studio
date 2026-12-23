import { describe, expect, it } from "vitest";
import { serverDate, slugify, timeAgo, REDIRECT_STATE } from "../src/lib/format";

describe("format", () => {
	it("slugifies titles like the server", () => {
		expect(slugify("About Us!")).toBe("about-us");
		expect(slugify("  --Hello   World--  ")).toBe("hello-world");
		expect(slugify("")).toBe("");
	});
	it("reads the site's times in the site's time zone, not the browser's", () => {
		expect(serverDate("2026-12-24 03:30:18.879843", "Asia/Karachi").toISOString()).toBe("2026-12-23T22:30:18.879Z");
		expect(serverDate("2026-07-01 12:00:00", "America/New_York").toISOString()).toBe("2026-07-01T16:00:00.000Z");
		expect(serverDate("2026-12-24T03:30:18+05:00", "America/New_York").toISOString()).toBe("2026-12-23T22:30:18.000Z");
		expect(timeAgo("2026-12-23 17:30:00", new Date("2026-12-23T22:35:00Z"), "America/New_York")).toBe("5 minutes ago");
		expect(serverDate("2026-12-24 03:30:18", "Not/AZone").getTime()).toBe(new Date("2026-12-24T03:30:18").getTime());
	});
	it("describes times relative to now", () => {
		const now = new Date("2026-11-29T10:00:00");
		expect(timeAgo("2026-11-29 09:59:50", now)).toBe("just now");
		expect(timeAgo("2026-11-29 09:58:00", now)).toBe("2 minutes ago");
		expect(timeAgo("2026-11-29 07:00:00", now)).toBe("3 hours ago");
		expect(timeAgo(null, now)).toBe("");
	});
});

describe("redirect states", () => {
	it("has a label and tone for every state the server sends", () => {
		for (const state of ["live", "new", "changed", "off", "off_pending"]) {
			expect(REDIRECT_STATE[state].label, state).toBeTruthy();
			expect(REDIRECT_STATE[state].tone, state).toBeTruthy();
		}
	});
});
