// The page someone edited last, so "Visual editor" in the menu opens where they left off.
const KEY = "abenext-studio:last-page";
export function rememberPage(name) {
	try {
		localStorage.setItem(KEY, name);
	} catch (e) {
		/* storage unavailable */
	}
}
export function lastPage() {
	try {
		return localStorage.getItem(KEY);
	} catch (e) {
		return null;
	}
}
