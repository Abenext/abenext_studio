import { describe, expect, it } from "vitest";
import { call, decodeEntities, StudioApiError } from "../src/lib/api";

function fakeFetch(status, body) {
	return async () => ({ ok: status < 400, status, json: async () => body });
}

describe("api.call", () => {
	it("returns the message on success", async () => {
		const res = await call("x.y", {}, { fetchImpl: fakeFetch(200, { message: { ok: 1 } }) });
		expect(res).toEqual({ ok: 1 });
	});

	it("maps 403 to a permission error with the server's message", async () => {
		const body = { _server_messages: JSON.stringify([JSON.stringify({ message: "<b>No</b> access" })]) };
		const err = await call("x.y", {}, { fetchImpl: fakeFetch(403, body) }).catch((e) => e);
		expect(err).toBeInstanceOf(StudioApiError);
		expect(err.type).toBe("permission");
		expect(err.message).toBe("No access");
	});

	it("reports network failures clearly", async () => {
		const err = await call("x.y", {}, {
			fetchImpl: async () => {
				throw new TypeError("Failed to fetch");
			},
		}).catch((e) => e);
		expect(err.type).toBe("network");
	});

	it("sends POST bodies as JSON with the CSRF header", async () => {
		globalThis.csrf_token = "tok";
		let seen;
		await call("x.y", { a: 1 }, {
			http: "POST",
			fetchImpl: async (url, init) => {
				seen = { url, init };
				return { ok: true, status: 200, json: async () => ({ message: null }) };
			},
		});
		expect(seen.init.headers["X-Frappe-CSRF-Token"]).toBe("tok");
		expect(JSON.parse(seen.init.body)).toEqual({ a: 1 });
	});
});

describe("api.call conflicts", () => {
	it("exposes the server's current state on 409", async () => {
		const body = {
			studio_conflict: { current_rev: 7, modified_by_name: "Ayesha Khan", current: { title: "Theirs" } },
			_server_messages: JSON.stringify([JSON.stringify({ message: "Ayesha Khan changed this", title: "Someone else saved a newer version" })]),
		};
		const err = await call("x.y", {}, { fetchImpl: async () => ({ ok: false, status: 409, json: async () => body }) }).catch((e) => e);
		expect(err.type).toBe("conflict");
		expect(err.conflict.current_rev).toBe(7);
		expect(err.title).toBe("Someone else saved a newer version");
	});
	it("treats 417 as a validation error", async () => {
		const err = await call("x.y", {}, { fetchImpl: async () => ({ ok: false, status: 417, json: async () => ({}) }) }).catch((e) => e);
		expect(err.type).toBe("validation");
	});
});

describe("section validation errors", () => {
	it("decodes entities and keeps field errors", async () => {
		const body = {
			_server_messages: JSON.stringify([JSON.stringify({ message: "Section 1 (Hero): props.heading: isn&apos;t valid", title: "Some section settings aren&apos;t valid" })]),
			studio_errors: [{ section_id: "s_abc", idx: 1, path: "props.heading", message: "is required." }],
		};
		const fetchImpl = async () => ({ ok: false, status: 417, json: async () => body });
		const err = await call("x", {}, { http: "POST", fetchImpl }).catch((e) => e);
		expect(err.message).toBe("Section 1 (Hero): props.heading: isn't valid");
		expect(err.type).toBe("validation");
		expect(err.fieldErrors[0].path).toBe("props.heading");
		expect(decodeEntities("a &amp; b &lt;c&gt;")).toBe("a & b <c>");
	});
});
