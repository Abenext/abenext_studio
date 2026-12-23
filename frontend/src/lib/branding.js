// Helpers for the Branding screen: groups and plain names for colours, and which preset a theme matches.
export const COLOR_GROUPS = [
	{ label: "Brand and buttons", keys: { brand: "Main colour", "brand-on": "Text on the main colour", action: "Button", "action-hover": "Button, pointer over", "action-active": "Button, pressed", "action-on": "Button text", "action-disabled": "Button, not available", "action-disabled-on": "Its text" } },
	{ label: "Text and links", keys: { ink: "Text", "ink-muted": "Quieter text", "ink-subtle": "Captions", "ink-inverse": "Text on dark", link: "Link", "link-hover": "Link, pointer over" } },
	{ label: "Backgrounds", keys: { surface: "Page", "surface-alt": "Soft", "surface-tint": "Tinted", "surface-dark": "Dark", "surface-dark-elevated": "Dark, raised" } },
	{ label: "Lines and focus", keys: { border: "Line", "border-strong": "Stronger line", "border-interactive": "Form field line", "border-dark": "Line on dark", "focus-ring": "Keyboard focus", "focus-ring-on-dark": "Keyboard focus on dark" } },
	{ label: "Messages", keys: { success: "Success", "success-tint": "Success background", warning: "Warning", "warning-tint": "Warning background", error: "Error", "error-tint": "Error background", info: "Note", "info-tint": "Note background" } },
];
const NAMES = Object.assign({}, ...COLOR_GROUPS.map((g) => g.keys));
export const colorName = (key) => NAMES[key] || key;

export const PRESET_NAMES = {
	scale: { compact: "Compact", regular: "Regular", large: "Large" },
	corners: { square: "Square", soft: "Soft", rounded: "Rounded", round: "Round" },
	density: { compact: "Tight", regular: "Regular", spacious: "Spacious" },
};
const WHERE = { scale: ["type", "scale"], corners: ["shape", "radius"], density: ["space", "section"] };

const sorted = (v) => (v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])])) : v);
export const sameData = (a, b) => JSON.stringify(sorted(a)) === JSON.stringify(sorted(b));

/** The preset these tokens use, or null when their values are their own. */
export function presetOf(kind, tokens, presets) {
	const [group, key] = WHERE[kind];
	return Object.keys(presets[kind]).find((p) => sameData(presets[kind][p], tokens[group][key])) || null;
}
export function applyPreset(kind, name, tokens, presets) {
	const [group, key] = WHERE[kind];
	return { ...tokens, [group]: { ...tokens[group], [key]: JSON.parse(JSON.stringify(presets[kind][name])) } };
}

export const firstFont = (families) => String(families || "").split(",")[0].trim().replace(/^['"]|['"]$/g, "");
/** Accepts #abc, abc123 and #ABC123; null when it isn't a colour. */
export function cleanHex(text) {
	const m = String(text || "").trim().toLowerCase().match(/^#?([0-9a-f]{6}|[0-9a-f]{3})$/);
	if (!m) return null;
	return "#" + (m[1].length === 3 ? [...m[1]].map((c) => c + c).join("") : m[1]);
}

const WEIGHTS = { 100: "Thin", 200: "Extra light", 300: "Light", 400: "Regular", 500: "Medium", 600: "Semibold", 700: "Bold", 800: "Extra bold", 900: "Black" };
/** "Bold", "Regular italic" or "All weights from 100 to 900" for a font file. */
export function weightName(weight, style) {
	const [from, to] = String(weight).split(" ");
	const name = to ? `All weights from ${from} to ${to}` : WEIGHTS[from] || `Weight ${from}`;
	return style === "italic" ? `${name}, italic` : name;
}
