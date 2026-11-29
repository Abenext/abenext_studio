import { describe, expect, it } from "vitest";
import { call, StudioApiError } from "../src/lib/api";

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
