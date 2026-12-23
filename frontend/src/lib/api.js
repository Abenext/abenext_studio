// Small wrapper around Frappe's REST method calls. Errors come back as StudioApiError with the
// server's message, so screens can show what actually went wrong.

export class StudioApiError extends Error {
	constructor(message, { status = 0, type = "error", conflict = null, title = null, fieldErrors = [], report = null } = {}) {
		super(message);
		this.name = "StudioApiError";
		this.status = status;
		this.type = type; // "permission" | "auth" | "network" | "conflict" | "validation" | "error"
		this.conflict = conflict; // server state when someone else saved first (HTTP 409)
		this.title = title;
		this.fieldErrors = fieldErrors; // [{section_id, idx, label, path, message}] for section settings
		this.report = report; // pre-publish check results when publishing was refused
	}
}

function serverTitle(data) {
	try {
		if (data && data._server_messages) {
			const first = JSON.parse(JSON.parse(data._server_messages)[0]);
			return first.title || null;
		}
	} catch (e) {
		/* no title */
	}
	return null;
}

const ENTITIES = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&apos;": "'", "&#34;": '"' };
export function decodeEntities(text) {
	return String(text).replace(/&(?:amp|lt|gt|quot|apos|#39|#34);/g, (m) => ENTITIES[m]);
}

function serverMessage(data) {
	try {
		if (data && data._server_messages) {
			const msgs = JSON.parse(data._server_messages).map((m) => JSON.parse(m).message);
			if (msgs.length) return decodeEntities(msgs.join(" ").replace(/<br\s*\/?>/g, " ").replace(/<[^>]+>/g, ""));
		}
	} catch (e) {
		/* fall through */
	}
	return (data && (data.exception || data.message)) || null;
}

export async function call(method, params = {}, { http = "GET", keepalive = false, fetchImpl = globalThis.fetch } = {}) {
	let url = `/api/method/${method}`;
	const init = {
		method: http,
		credentials: "same-origin",
		...(keepalive ? { keepalive } : {}), // still sent when the tab closes
		headers: { Accept: "application/json", "X-Frappe-CSRF-Token": globalThis.csrf_token || "" },
	};
	if (http === "GET") {
		const qs = new URLSearchParams(params).toString();
		if (qs) url += `?${qs}`;
	} else if (typeof FormData !== "undefined" && params instanceof FormData) {
		init.body = params; // file uploads: the browser sets the multipart boundary
	} else {
		init.headers["Content-Type"] = "application/json";
		init.body = JSON.stringify(params);
	}
	let res;
	try {
		res = await fetchImpl(url, init);
	} catch (e) {
		throw new StudioApiError("We couldn't reach the server. Check your connection and try again.", { type: "network" });
	}
	let data = null;
	try {
		data = await res.json();
	} catch (e) {
		/* non-JSON error page */
	}
	if (!res.ok) {
		const type =
			res.status === 409
				? "conflict"
				: res.status === 403
					? "permission"
					: res.status === 402
						? "licence"
					: res.status === 401
						? "auth"
						: res.status === 417
							? "validation"
							: "error";
		const fallback =
			type === "permission"
				? "You don't have permission to do this in Abenext Studio."
				: type === "auth"
					? "Your session has ended. Please log in again."
					: "Something went wrong on the server.";
		throw new StudioApiError(serverMessage(data) || fallback, {
			status: res.status,
			type,
			conflict: (data && data.studio_conflict) || null,
			title: serverTitle(data),
			fieldErrors: (data && data.studio_errors) || [],
			report: (data && data.studio_publish_report) || null,
		});
	}
	return data ? data.message : null;
}
