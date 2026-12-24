import { reactive } from "vue";
import { call } from "./api";

// Server-provided state. Starts from the payload embedded in /studio (no extra request on first paint)
// and can be refreshed from the API. The shell never invents permissions or status.
const empty = {
	user: { name: "", full_name: "", initials: "?", image: null },
	roles: [],
	capabilities: {},
	environment: {},
	enquiries_new: 0,
	reviews_open: 0,
	customers: false,
	website: { exists: false, data_model_available: false },
	licence: { state: "read_only", reason: null, message: null, activated: false, needs_refresh: false },
};

export const boot = reactive({ ...empty, ...(globalThis.studio_boot || {}) });

export async function refreshBoot() {
	const fresh = await call("abenext_studio.api.shell.get_boot");
	Object.assign(boot, fresh);
	return boot;
}

export function can(capability) {
	return Boolean(boot.capabilities && boot.capabilities[capability]);
}
