// State of one page being edited: its sections, history, autosave and the canvas. The server decides what is
// valid and saved; this keeps the person's edits safe until it has.
import { computed, reactive, ref, shallowRef } from "vue";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { History } from "./history";
import { forget, keep, kept } from "./keep";
import { RenderScope } from "./scope";
import * as S from "./sections";

const SAVE_AFTER = 1500; // after the last edit
const SAVE_GAP = 5000; // between two automatic saves
const RENDER_AFTER = 150;

export function usePageEditor(name) {
	const loading = ref(true);
	const loadError = ref("");
	const data = shallowRef(null); // what open_page returned
	const page = shallowRef(null);
	const sections = shallowRef([]);
	const schemas = reactive({});
	const blocks = reactive({}); // shared header and footer as last known on the server, by name
	const selectedId = ref(null);
	const hoveredId = ref(null);
	const problems = ref({}); // section id -> [{path, message}]
	const status = ref("saved"); // saved | unsaved | saving | offline | failed | conflict
	const saveError = ref("");
	const conflict = shallowRef(null);
	const restorable = shallowRef(null);
	const record = ref(null);
	const canvasUrl = ref("");
	const announce = ref("");
	const historyTick = ref(0);
	const history = new History();

	let saved = []; // sections as last known on the server
	let rev = 0;
	let saveTimer = null;
	let renderTimer = null;
	let retryTimer = null;
	let lastSave = 0;
	let saving = null;
	let renderSeq = 0;
	const scope = new RenderScope();
	let known = {};
	let post = null; // sends a message to the canvas
	let playNext = null;
	let closed = false;

	const user = boot.user.name;
	const can = computed(() => (data.value ? data.value.can : {}));
	const selected = computed(() => sections.value.find((s) => s.section_id === selectedId.value) || null);
	const dirty = computed(() => !["saved"].includes(status.value));
	const canUndo = computed(() => historyTick.value >= 0 && history.canUndo);
	const canRedo = computed(() => historyTick.value >= 0 && history.canRedo);
	const schemaOf = (s) => (s ? schemas[S.schemaKey(s)] || null : null);
	const landmarkOf = (s) => (schemaOf(s)?.a11y || {}).landmark || "none";
	const range = computed(() => S.movableRange(sections.value, landmarkOf));
	const nameOf = (s) => s.label || s.component_name || s.component;

	// ---------------------------------------------------------------- loading

	function adopt(payload) {
		page.value = payload;
		saved = payload.sections;
		rev = payload.draft_rev;
		sections.value = payload.sections;
	}
	async function load() {
		loading.value = true;
		loadError.value = "";
		try {
			const r = await call("abenext_studio.api.editor.open_page", { name });
			if (closed) return;
			data.value = r;
			Object.assign(schemas, r.schemas);
			for (const k of Object.keys(blocks)) delete blocks[k];
			for (const b of r.blocks) blocks[b.name] = b;
			adopt(r.page);
			history.clear();
			historyTick.value++;
			known = {};
			problems.value = {};
			conflict.value = null;
			status.value = "saved";
			record.value = r.records.length ? r.records[0].name : null;
			canvasUrl.value = r.canvas_url;
			const mine = kept(user, name);
			restorable.value = mine && r.can.edit_content && S.differences(mine.sections, r.page.sections).length ? mine : null;
			if (mine && !restorable.value) forget(user, name);
			if (!sections.value.some((s) => s.section_id === selectedId.value)) selectedId.value = null;
		} catch (e) {
			loadError.value = e.message;
		} finally {
			loading.value = false;
		}
	}

	/** Someone saved a newer version and nothing here is unsaved: show theirs, keeping place and selection.
	 * `r` is what the server says is newest (api.presence.beat). Returns whose changes were taken over, or null. */
	async function catchUp(r) {
		const block = Object.entries(r.blocks || {}).find(([id, b]) => blocks[id] && b.rev > blocks[id].draft_rev);
		const newerPage = r.rev > rev;
		if (!newerPage && !block) return null;
		const quiet = () => status.value === "saved" && !saving && !closed && !restorable.value;
		if (!quiet()) return null; // saving tells them apart, as always
		const before = sections.value;
		const fresh = await call("abenext_studio.api.editor.open_page", { name });
		if (!quiet() || sections.value !== before) return null;
		data.value = fresh;
		Object.assign(schemas, fresh.schemas);
		for (const b of fresh.blocks) blocks[b.name] = b;
		adopt(fresh.page);
		history.clear(); // undoing further back would undo their work
		historyTick.value++;
		if (!sections.value.some((s) => s.section_id === selectedId.value)) selectedId.value = null;
		scope.all();
		render();
		return newerPage ? r.by : block[1].by;
	}

	// ---------------------------------------------------------------- changing

	/** `id`: the only section whose settings changed; without it, anything on the page may have. */
	function changed(id = null) {
		if (id === null) scope.all();
		else scope.add(id);
		historyTick.value++;
		if (S.same(S.forSaving(sections.value), S.forSaving(saved)) && !saving) {
			status.value = "saved";
			forget(user, name);
		} else {
			if (status.value !== "conflict") status.value = "unsaved";
			keep(user, name, { base_rev: rev, sections: S.forSaving(sections.value) });
			scheduleSave();
		}
		scheduleRender();
	}
	function commit(next, key = null, only = null) {
		if (next === sections.value || !can.value.edit_content) return;
		history.record(sections.value, key);
		sections.value = next;
		changed(only);
	}
	function patchSection(id, fn, key = null, structural = false) {
		commit(
			sections.value.map((s) => (s.section_id === id ? fn(s) : s)),
			key && `${id}:${key}`,
			structural ? null : id
		);
	}
	/** Change one value, for example ["props", "heading"]. */
	function setValue(id, path, value, { joins = true } = {}) {
		patchSection(id, (s) => S.setPath(s, path, value), joins ? S.pathText(path) : null);
	}
	function step(next, word) {
		if (!next) return;
		sections.value = next;
		if (!next.some((s) => s.section_id === selectedId.value)) selectedId.value = null;
		announce.value = word;
		changed();
	}
	const undo = () => step(history.undo(sections.value), "Undone");
	const redo = () => step(history.redo(sections.value), "Redone");

	function indexOf(id) {
		return sections.value.findIndex((s) => s.section_id === id);
	}
	function moveTo(id, to) {
		const from = indexOf(id);
		const next = S.move(sections.value, from, to, landmarkOf);
		if (next === sections.value) return false;
		commit(next);
		const at = next.findIndex((s) => s.section_id === id);
		announce.value = `${nameOf(next[at])} moved to position ${at + 1} of ${next.length}`;
		showInCanvas(id);
		return true;
	}
	const moveBy = (id, d) => moveTo(id, indexOf(id) + d);
	function duplicate(id) {
		const at = indexOf(id);
		const copy = S.duplicateOf(sections.value[at]);
		commit(S.insertAt(sections.value, at + 1, copy, landmarkOf));
		select(copy.section_id, { scroll: true });
		announce.value = `${nameOf(copy)} added`;
	}
	function toggleHidden(id) {
		const s = sections.value[indexOf(id)];
		patchSection(id, (x) => ({ ...x, hidden: !x.hidden }), null, true);
		announce.value = `${nameOf(s)} ${s.hidden ? "shown" : "hidden"}`;
	}
	function remove(id) {
		const at = indexOf(id);
		const s = sections.value[at];
		commit(sections.value.filter((x) => x.section_id !== id));
		const neighbour = sections.value[Math.min(at, sections.value.length - 1)];
		select(neighbour ? neighbour.section_id : null);
		announce.value = `${nameOf(s)} deleted. Use Undo to bring it back.`;
	}
	async function add(component, position = null) {
		const schema = await call("abenext_studio.api.components.get_component_schema", { component });
		schemas[S.schemaKey({ component: schema.id, component_version: schema.version })] = schema;
		const section = S.sectionFromSchema(schema);
		commit(S.insertAt(sections.value, position, section, landmarkOf));
		select(section.section_id, { scroll: true });
		announce.value = `${schema.name} added`;
		return section;
	}
	// ---- shared header and footer

	const AREAS = { banner: "Header", contentinfo: "Footer" };
	const areaOf = (s) => AREAS[landmarkOf(s)] || null;
	const sharedFor = (s) => Object.values(blocks).find((b) => b.area === areaOf(s)) || null;
	/** Show the website's shared header or footer here instead of the page's own. */
	function useShared(id) {
		const b = sharedFor(sections.value[indexOf(id)]);
		if (b) patchSection(id, (s) => ({ ...s, ...S.clone(b.values), label: b.title, component_name: (schemas[S.schemaKey(b.values)] || {}).name || s.component_name, block: b.name }));
	}
	/** Give this page its own copy, which starts as the shared one is now. */
	function useOwn(id) {
		const b = blocks[sections.value[indexOf(id)].block];
		patchSection(id, (s) => ({ ...s, ...S.clone(b ? b.values : {}), label: s.component_name, block: null }));
	}
	async function share(id) {
		if (!(await save())) throw new Error("Save this page first: a setting on it needs attention.");
		await call("abenext_studio.api.blocks.share_section", { page: name, base_rev: rev, section_id: id }, { http: "POST" });
		await load();
		selectedId.value = id;
	}

	function replay(id) {
		playNext = id;
		delete known[id];
		scope.add(id);
		render();
	}

	// ---------------------------------------------------------------- canvas

	function connect(fn) {
		post = fn;
	}
	function labels() {
		return Object.fromEntries(sections.value.map((s) => [s.section_id, nameOf(s) === s.component_name || !s.component_name ? nameOf(s) : `${nameOf(s)} · ${s.component_name}`]));
	}
	let scrollAfterRender = false;
	function showInCanvas(id, scroll = true) {
		scrollAfterRender = scroll;
		post && post({ type: "select", id, scroll, labels: labels() });
	}
	function select(id, { scroll = false } = {}) {
		selectedId.value = id;
		showInCanvas(id, scroll);
	}
	function hover(id) {
		hoveredId.value = id;
		post && post({ type: "hover", id });
	}
	function canvasReady(hashes) {
		known = { ...hashes };
		scope.reset();
		showInCanvas(selectedId.value, Boolean(selectedId.value));
		// the canvas shows the saved draft: bring it up to date with anything not saved yet
		if (!S.same(S.forSaving(sections.value), S.forSaving(saved))) {
			scope.all();
			render();
		}
	}
	function scheduleRender() {
		clearTimeout(renderTimer);
		renderTimer = setTimeout(render, RENDER_AFTER);
	}
	async function render() {
		clearTimeout(renderTimer);
		const seq = ++renderSeq;
		const play = playNext;
		playNext = null;
		const only = scope.take();
		try {
			const r = await call(
				"abenext_studio.api.editor.render_draft",
				{ name, sections: S.forSaving(sections.value), known, record: record.value, ...(only ? { only } : {}) },
				{ http: "POST" }
			);
			if (seq !== renderSeq || closed) {
				if (play && !playNext) playNext = play;
				return;
			}
			problems.value = r.problems;
			scope.done(Object.keys(r.problems)); // not rendered until they are fixed
			for (const s of r.sections) if (s.html !== undefined) known[s.id] = s.hash;
			const shown = new Set(r.sections.map((s) => s.id));
			for (const id of Object.keys(known)) if (!shown.has(id)) delete known[id];
			post && post({ type: "update", sections: r.sections, play });
			post && post({ type: "select", id: selectedId.value, scroll: scrollAfterRender, labels: labels() });
			scrollAfterRender = false;
		} catch (e) {
			// the save reports connection and permission problems; the canvas simply stays as it is
		}
	}
	async function reloadCanvas() {
		const r = await call("abenext_studio.api.editor.canvas_link", { name });
		canvasUrl.value = r.url + (record.value ? `&record=${encodeURIComponent(record.value)}` : "");
	}
	function showRecord(value) {
		record.value = value;
		scope.all();
		render();
	}

	// ---------------------------------------------------------------- saving

	function scheduleSave() {
		if (status.value === "conflict") return;
		clearTimeout(saveTimer);
		saveTimer = setTimeout(save, Math.max(SAVE_AFTER, lastSave + SAVE_GAP - Date.now()));
	}
	/** Take over what the server stored, except in sections edited again meanwhile. */
	function takeOver(sent, stored) {
		sections.value = sections.value.map((s) => (sent.get(s.section_id) === s && stored.has(s.section_id) ? stored.get(s.section_id) : s));
	}
	async function pushAll() {
		let sent = sections.value;
		for (const row of sent) {
			const b = blocks[row.block];
			if (!b || S.same(S.blockValues(row), b.values)) continue;
			const r = await call("abenext_studio.api.blocks.save_block", { name: b.name, base_rev: b.draft_rev, values: S.blockValues(row) }, { http: "POST" });
			blocks[b.name] = r;
			const stored = { ...row, ...r.values };
			const wasSent = new Map([[row.section_id, row]]);
			takeOver(wasSent, new Map([[row.section_id, stored]]));
			sent = sent.map((s) => (s === row ? stored : s));
			saved = saved.map((s) => (s.block === b.name ? { ...s, ...r.values } : s));
		}
		if (S.same(S.forPage(sent), S.forPage(saved))) return;
		const payload = await call("abenext_studio.api.pages.save_page", { name, base_rev: rev, changes: { sections: S.forPage(sent) } }, { http: "POST" });
		rev = payload.draft_rev;
		saved = payload.sections;
		page.value = payload;
		takeOver(new Map(sent.map((s) => [s.section_id, s])), new Map(payload.sections.map((s) => [s.section_id, s])));
	}
	async function save() {
		clearTimeout(saveTimer);
		clearTimeout(retryTimer);
		if (saving) {
			await saving;
			return dirty.value && status.value === "unsaved" ? save() : status.value === "saved";
		}
		if (status.value === "conflict" || status.value === "saved") return status.value === "saved";
		status.value = "saving";
		lastSave = Date.now();
		saving = pushAll()
			.then(() => {
				saveError.value = "";
				if (S.same(S.forSaving(sections.value), S.forSaving(saved))) {
					status.value = "saved";
					forget(user, name);
				} else {
					status.value = "unsaved";
					keep(user, name, { base_rev: rev, sections: S.forSaving(sections.value) });
					scheduleSave();
				}
				return status.value === "saved";
			})
			.catch((e) => {
				if (e.type === "conflict") {
					conflict.value = e.conflict || {};
					status.value = "conflict";
				} else if (e.type === "network") {
					status.value = "offline";
					retryTimer = setTimeout(save, 8000);
				} else {
					status.value = "failed";
					saveError.value = e.fieldErrors.length ? "Some settings need attention before this page can be saved." : e.message;
					if (e.fieldErrors.length) {
						const found = {};
						for (const p of e.fieldErrors) {
							// a shared block reports problems under its own name
							const shows = sections.value.find((s) => s.block === p.section_id);
							const id = shows ? shows.section_id : p.section_id;
							(found[id] = found[id] || []).push({ path: p.path, message: p.message });
						}
						problems.value = found;
					}
				}
				return false;
			})
			.finally(() => {
				saving = null;
			});
		return saving;
	}
	function restoreKept() {
		const mine = restorable.value;
		restorable.value = null;
		if (!mine) return;
		const names = new Map(sections.value.map((s) => [s.component, s.component_name]));
		commit(mine.sections.map((s) => ({ component_name: names.get(s.component) || s.component, available: true, ...s })));
	}
	function discardKept() {
		restorable.value = null;
		forget(user, name);
	}
	const online = () => status.value === "offline" && save();
	window.addEventListener("online", online);
	function close() {
		closed = true;
		clearTimeout(saveTimer);
		clearTimeout(renderTimer);
		clearTimeout(retryTimer);
		window.removeEventListener("online", online);
	}

	return {
		loading, loadError, data, page, sections, selected, selectedId, hoveredId, problems, status, saveError, conflict,
		restorable, record, canvasUrl, announce, can, dirty, canUndo, canRedo, range,
		load, catchUp, setValue, patchSection, undo, redo, moveTo, moveBy, duplicate, toggleHidden, remove, add, replay,
		connect, select, hover, canvasReady, reloadCanvas, showRecord, save, restoreKept, discardKept, close,
		schemaOf, landmarkOf, nameOf, indexOf, blocks, areaOf, sharedFor, useShared, useOwn, share,
	};
}
