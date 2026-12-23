// Unsaved edits are also kept in this browser, so losing the connection or closing the tab doesn't lose them.
const PREFIX = "abenext-studio:unsaved:";
const MAX_AGE = 14 * 24 * 3600 * 1000;

const keyFor = (user, page) => `${PREFIX}${user}:${page}`;

export function keep(user, page, data, storage = globalThis.localStorage) {
	try {
		storage.setItem(keyFor(user, page), JSON.stringify({ ...data, at: Date.now() }));
		return true;
	} catch (e) {
		return false; // storage is full or switched off
	}
}
export function kept(user, page, storage = globalThis.localStorage) {
	try {
		const data = JSON.parse(storage.getItem(keyFor(user, page)) || "null");
		if (!data || !Array.isArray(data.sections)) return null;
		if (Date.now() - data.at > MAX_AGE) {
			forget(user, page, storage);
			return null;
		}
		return data;
	} catch (e) {
		return null;
	}
}
export function forget(user, page, storage = globalThis.localStorage) {
	try {
		storage.removeItem(keyFor(user, page));
	} catch (e) {
		/* storage unavailable */
	}
}
