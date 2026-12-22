// Pure helpers for editing a page's list of sections. Every function returns new data and leaves its input alone.

export const SECTION_KEYS = [
	"section_id", "label", "component", "component_version", "variant", "anchor",
	"visibility", "hidden", "props", "style", "animation", "responsive", "block",
];
// A shared header or footer keeps these settings itself; the page only keeps the section's place.
export const BLOCK_KEYS = ["component", "component_version", "variant", "props", "style", "animation", "responsive"];
const OWN_KEYS = SECTION_KEYS.filter((k) => !["variant", "props", "style", "animation", "responsive"].includes(k));
const ALPHABET = "abcdefghijklmnopqrstuvwxyz234567";

export function newSectionId() {
	const bytes = globalThis.crypto.getRandomValues(new Uint8Array(10));
	return "s_" + Array.from(bytes, (b) => ALPHABET[b % 32]).join("");
}

export function clone(value) {
	return value === undefined ? undefined : JSON.parse(JSON.stringify(value));
}

/** Equal by content. Empty text, null, false and missing count as the same: the server stores them alike. */
export function same(a, b) {
	if (a === b) return true;
	const blank = (v) => v === undefined || v === null || v === "" || v === false;
	if (blank(a) || blank(b)) {
		const other = blank(a) ? b : a;
		return blank(other) || (typeof other === "object" && !Array.isArray(other) && Object.keys(other).length === 0);
	}
	if (typeof a !== "object" || typeof b !== "object" || Array.isArray(a) !== Array.isArray(b)) return false;
	if (Array.isArray(a)) return a.length === b.length && a.every((v, i) => same(v, b[i]));
	return [...new Set([...Object.keys(a), ...Object.keys(b)])].every((k) => same(a[k], b[k]));
}

/** What the server is sent for each section (display-only keys removed). */
export function forSaving(sections) {
	return sections.map((s) => Object.fromEntries(SECTION_KEYS.filter((k) => s[k] !== undefined).map((k) => [k, s[k]])));
}

/** What is saved with the page: sections that show a shared block go without the block's settings. */
export function forPage(sections) {
	return sections.map((s) => Object.fromEntries((s.block ? OWN_KEYS : SECTION_KEYS).filter((k) => s[k] !== undefined).map((k) => [k, s[k]])));
}

export function blockValues(section) {
	return Object.fromEntries(BLOCK_KEYS.map((k) => [k, section[k] ?? null]));
}

export function schemaKey(section) {
	return `${section.component}@${String(section.component_version || "").split(".")[0]}`;
}

// ---- values inside a section, addressed as ["props", "items", 0, "title"]

export function getPath(obj, path) {
	return path.reduce((o, k) => (o === null || o === undefined ? undefined : o[k]), obj);
}

export function setPath(obj, path, value) {
	if (!path.length) return value;
	const [key, ...rest] = path;
	const base = Array.isArray(obj) ? obj.slice() : { ...(obj || {}) };
	const next = setPath(base[key], rest, value);
	if (next === undefined && !Array.isArray(base)) delete base[key];
	else base[key] = next;
	return base;
}

/** The server's field paths look like props.items[0].title. */
export function pathText(path) {
	return path.map((k, i) => (typeof k === "number" ? `[${k}]` : `${i ? "." : ""}${k}`)).join("");
}

// ---- structure

/** Headers stay at the top and footers at the bottom, so other sections move only between them. */
export function movableRange(sections, landmarkOf) {
	let start = 0;
	let end = sections.length;
	while (start < end && landmarkOf(sections[start]) === "banner") start++;
	while (end > start && landmarkOf(sections[end - 1]) === "contentinfo") end--;
	return { start, end };
}

export function move(sections, from, to, landmarkOf) {
	const { start, end } = movableRange(sections, landmarkOf);
	const target = Math.max(start, Math.min(end - 1, to));
	if (from < start || from >= end || target === from) return sections;
	const next = sections.slice();
	const [row] = next.splice(from, 1);
	next.splice(target, 0, row);
	return next;
}

export function insertAt(sections, position, section, landmarkOf) {
	const { start, end } = movableRange(sections, landmarkOf);
	const landmark = landmarkOf(section);
	let at = position === null || position === undefined ? end : Math.max(start, Math.min(end, position));
	if (landmark === "banner") at = Math.min(at, start);
	if (landmark === "contentinfo") at = sections.length;
	const next = sections.slice();
	next.splice(at, 0, section);
	return next;
}

export function duplicateOf(section) {
	return { ...clone(section), section_id: newSectionId(), label: `${section.label || section.component_name || "Section"} copy`.slice(0, 120), anchor: null, block: null };
}

export function sectionFromSchema(schema, variant = null) {
	const d = clone(schema.defaults);
	return {
		section_id: newSectionId(),
		label: schema.name,
		component: schema.id,
		component_version: schema.version,
		variant: variant || d.variant || schema.variants[0].id,
		anchor: null,
		visibility: "All",
		hidden: false,
		props: d.props || {},
		style: d.style || {},
		animation: d.animation || {},
		responsive: {},
		component_name: schema.name,
		available: true,
	};
}

// ---- finding the field behind something clicked on the page

const plain = (v) => String(v).replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim().toLowerCase();

/** The path of the text setting that shows `text`, or of the first picture when `image`; null when none matches. */
export function fieldFor(props, { text = "", image = false } = {}) {
	const wanted = plain(text);
	let best = null;
	const consider = (path, score) => {
		if (!best || score > best.score) best = { path, score };
	};
	(function walk(value, path) {
		if (value === null || value === undefined) return;
		if (Array.isArray(value)) return value.forEach((v, i) => walk(v, [...path, i]));
		if (typeof value === "object") {
			if (image && (value.asset || value.src)) consider(path, 1);
			return Object.entries(value).forEach(([k, v]) => walk(v, [...path, k]));
		}
		if (image || typeof value !== "string" || !wanted) return;
		const have = plain(value);
		if (!have) return;
		if (have === wanted) consider(path, 1000);
		else if (have.length > 3 && wanted.includes(have)) consider(path, (500 * have.length) / wanted.length);
		else if (wanted.length > 3 && have.includes(wanted)) consider(path, (400 * wanted.length) / have.length);
	})(props, []);
	return best ? best.path : null;
}

// ---- comparing two versions of a page

const PARTS = { props: "content", variant: "layout", style: "style", animation: "motion", responsive: "phone settings", anchor: "link name", visibility: "visibility", hidden: "visibility", label: "name", component: "type", block: "shared setting" };

export function differences(mine, theirs) {
	const theirById = new Map(theirs.map((s) => [s.section_id, s]));
	const myIds = new Set(mine.map((s) => s.section_id));
	const out = [];
	const nameOf = (s) => s.label || s.component_name || s.component;
	for (const s of mine) {
		const other = theirById.get(s.section_id);
		if (!other) {
			out.push({ id: s.section_id, name: nameOf(s), what: "only in your version" });
			continue;
		}
		const parts = [...new Set(Object.keys(PARTS).filter((k) => !same(s[k], other[k])).map((k) => PARTS[k]))];
		if (parts.length) out.push({ id: s.section_id, name: nameOf(s), what: `different ${parts.join(", ")}` });
	}
	for (const s of theirs) if (!myIds.has(s.section_id)) out.push({ id: s.section_id, name: nameOf(s), what: "only in their version" });
	const order = (list, ids) => list.map((s) => s.section_id).filter((id) => ids.has(id)).join();
	const theirIds = new Set(theirs.map((s) => s.section_id));
	if (order(mine, theirIds) !== order(theirs, myIds)) out.push({ id: "order", name: "Order of sections", what: "different" });
	return out;
}

/** A readable copy of someone's own words, for "Copy my changes". */
export function asText(sections, theirs = []) {
	const theirById = new Map(theirs.map((s) => [s.section_id, s]));
	const lines = [];
	for (const s of sections) {
		const other = theirById.get(s.section_id);
		if (other && same(s.props, other.props)) continue;
		lines.push(`# ${s.label || s.component_name || s.component}`);
		(function walk(value, name) {
			if (typeof value === "string" && value.trim()) lines.push(`${name}: ${value}`);
			else if (Array.isArray(value)) value.forEach((v, i) => walk(v, `${name} ${i + 1}`));
			else if (value && typeof value === "object") Object.entries(value).forEach(([k, v]) => walk(v, name ? `${name} ${k.replace(/_/g, " ")}` : k.replace(/_/g, " ")));
		})(s.props, "");
		lines.push("");
	}
	return lines.join("\n").trim();
}
