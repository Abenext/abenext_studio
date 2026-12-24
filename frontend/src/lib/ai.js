// Writing help: what the AI suggests, and what the person takes over. The rules are on the server (engine/ai.py).
import { ref } from "vue";
import { call } from "./api";
import { getPath, same, setPath } from "./editor/sections";

const state = ref(null);
let asked = null;

/** Whether writing help is set up, asked once and shared by every screen. */
export function useAi() {
	if (!asked)
		asked = call("abenext_studio.api.ai.get_state")
			.then((s) => (state.value = s))
			.catch(() => (asked = null)); // the button stays away; the next screen asks again
	return state;
}
export function setAi(s) {
	state.value = s;
	asked = Promise.resolve(s);
}

export const TASKS = [
	{ value: "write", label: "Write from my notes" },
	{ value: "improve", label: "Improve what's there" },
	{ value: "shorten", label: "Make it shorter" },
	{ value: "translate", label: "Translate" },
];
export const taskOptions = (language) => TASKS.map((t) => (t.value === "translate" ? { ...t, label: `Translate into ${language}` } : t));

/** Suggestions with something to check, or too long, start without a tick. */
export function withTicks(texts) {
	return texts.map((t) => ({ ...t, take: !t.too_long && !t.doubts.length }));
}

/** The words of simple HTML, one block per line, to read next to each other. */
export function readable(text, rich) {
	if (!rich || !text) return text || "";
	const doc = new DOMParser().parseFromString(text.replace(/<\/(p|h[1-6]|li|ul|ol|blockquote)>|<br\s*\/?>/gi, "$&\n"), "text/html");
	return doc.body.textContent.replace(/\n\s*\n+/g, "\n").trim();
}

/** A section with the chosen texts. A text that changed in the meantime is left alone. */
export function applyToSection(section, texts) {
	return texts.reduce((s, t) => (same(getPath(s.props, t.key), t.before) ? setPath(s, ["props", ...t.key], t.after) : s), section);
}

export function applyToForm(form, texts) {
	for (const t of texts) if (same(form[t.key[0]], t.before)) form[t.key[0]] = t.after;
}
