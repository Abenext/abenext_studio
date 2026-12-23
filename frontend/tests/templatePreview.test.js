import { describe, expect, it } from "vitest";
import { pageOf, previewUrl } from "../src/lib/templatePreview";

describe("template preview addresses", () => {
	const at = (url) => new URL(url, "http://studio.localhost");
	it("follows links between the template's pages", () => {
		expect(pageOf("elevate", at(previewUrl("elevate", "work-detail") + "&record=x"))).toBe("work-detail");
		expect(pageOf("elevate", at("/studio-preview/template/elevate"))).toBe("home");
	});
	it("knows when a link left the template", () => {
		expect(pageOf("elevate", at("/login"))).toBeNull();
		expect(pageOf("elevate", at("/studio-preview/template/other?page=home"))).toBeNull();
		expect(pageOf("elevate", null)).toBeNull();
	});
});
