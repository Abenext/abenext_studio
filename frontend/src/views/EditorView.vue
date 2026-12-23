<script setup>
import { computed, onBeforeUnmount, onMounted, provide, reactive, ref } from "vue";
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRouter } from "vue-router";
import { call } from "@/lib/api";
import { copyText } from "@/lib/clipboard";
import { fieldFor, asText, differences, pathText } from "@/lib/editor/sections";
import { usePageEditor } from "@/lib/editor/usePageEditor";
import { describe, usePresence } from "@/lib/presence";
import { rememberPage } from "@/lib/editor/lastPage";
import "@/styles/editor.css";
import { can as allowed } from "@/lib/boot";
import LicenceBanner from "@/components/LicenceBanner.vue";
import ComponentLibrary from "@/components/ComponentLibrary.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioIcon from "@/components/StudioIcon.vue";
import EditorCanvas from "@/components/editor/EditorCanvas.vue";
import MediaPicker from "@/components/editor/MediaPicker.vue";
import SectionInspector from "@/components/editor/SectionInspector.vue";
import StructurePanel from "@/components/editor/StructurePanel.vue";

const props = defineProps({ page: { type: String, required: true } });
const router = useRouter();
const ed = usePageEditor(props.page);

const DEVICES = [
	{ key: "desktop", label: "Desktop", icon: "Monitor", width: 1440 },
	{ key: "tablet", label: "Tablet", icon: "Tablet", width: 1024 },
	{ key: "portrait", label: "Tablet, upright", icon: "Tablet", width: 768 },
	{ key: "phone", label: "Phone", icon: "Smartphone", width: 390 },
];
const small = window.matchMedia("(max-width: 767.98px)");
const wide = window.matchMedia("(min-width: 1280px)");
const isPhone = ref(small.matches);
const isWide = ref(wide.matches);
const device = ref(small.matches ? "phone" : "desktop");
const fit = ref(true);
const designer = ref(true);
const left = ref(wide.matches);
const right = ref(wide.matches);
const onSmall = (e) => {
	isPhone.value = e.matches;
	if (e.matches) device.value = "phone";
};
const onWide = (e) => {
	isWide.value = e.matches;
	left.value = right.value = e.matches;
};
const current = computed(() => DEVICES.find((d) => d.key === device.value));
// Layout and style need room, so phones edit content only.
const design = computed(() => Boolean(ed.can.value.design) && designer.value && !isPhone.value);

function panel(side) {
	const open = side === "left" ? left : right;
	open.value = !open.value;
	if (!isWide.value && open.value) (side === "left" ? right : left).value = false;
}
function showInspector() {
	right.value = true;
	if (!isWide.value) left.value = false;
}

// ---------------------------------------------------------------- who else is here
const caughtUp = ref("");
let caughtTimer = null;
const { people, used } = usePresence(
	() => ({ place: ed.page.value ? `page:${props.page}` : null, spot: ed.selectedId.value, block: ed.selected.value && ed.selected.value.block }),
	async (r) => {
		const by = await ed.catchUp(r).catch(() => null);
		if (!by) return;
		caughtUp.value = r.by_me && by === r.by ? "You saved this page somewhere else. You now see that version." : `${by} saved changes. You now see the newest version.`;
		clearTimeout(caughtTimer);
		caughtTimer = setTimeout(() => (caughtUp.value = ""), 12000);
	}
);
const company = computed(() =>
	describe(people.value, {
		spot: ed.selectedId.value,
		spotName: (id) => {
			const s = ed.sections.value.find((x) => x.section_id === id);
			return s ? ed.nameOf(s) : "";
		},
		blocks: ed.sections.value.map((s) => s.block).filter(Boolean),
	})
);

// ---------------------------------------------------------------- shared with the form controls
const focusPath = ref(null);
const picker = reactive({ open: false, use: null });
const problems = computed(() => ed.problems.value[ed.selectedId.value] || []);
provide("pageEditor", {
	icons: computed(() => (ed.data.value ? ed.data.value.icons : {})),
	pages: computed(() => (ed.data.value ? ed.data.value.pages : [])),
	collections: computed(() => (ed.data.value ? ed.data.value.collections : [])),
	ownAnchors: computed(() => ed.sections.value.map((s) => s.anchor).filter(Boolean)),
	assetCache: new Map(),
	focusPath,
	change: (path, value, opts) => ed.setValue(ed.selectedId.value, path, value, opts),
	problemAt: (path) => (problems.value.find((p) => p.path === pathText(path)) || {}).message || null,
	hasProblemUnder: (path) => problems.value.some((p) => p.path === pathText(path) || p.path.startsWith(pathText(path) + ".")),
	pickImage(use) {
		Object.assign(picker, { open: true, use });
	},
});
function picked(asset) {
	picker.open = false;
	picker.use && picker.use(asset);
}

// ---------------------------------------------------------------- selecting on the page
function onCanvasSelect({ id, text, image }) {
	used();
	ed.select(id);
	showInspector();
	const s = ed.selected.value;
	const path = s && fieldFor(s.props, { text, image });
	focusPath.value = path ? ["props", ...path] : null;
}

// ---------------------------------------------------------------- adding and deleting
const library = reactive({ open: false, busy: null, error: "" });
async function addSection(component) {
	Object.assign(library, { busy: component, error: "" });
	try {
		const at = ed.indexOf(ed.selectedId.value);
		await ed.add(component, at < 0 ? null : at + 1);
		library.open = false;
		showInspector();
	} catch (e) {
		library.error = e.message;
	} finally {
		library.busy = null;
	}
}
const afterName = computed(() => (ed.selected.value ? ed.nameOf(ed.selected.value) : null));
const removing = ref(null);
const removingSection = computed(() => ed.sections.value.find((s) => s.section_id === removing.value) || null);
function confirmRemove() {
	ed.remove(removing.value);
	removing.value = null;
}

// ---------------------------------------------------------------- one header or footer for every page
const sharing = reactive({ id: null, plan: null, busy: false, error: "" });
const changing = computed(() => (sharing.plan ? sharing.plan.pages.filter((p) => p.state === "different") : []));
async function openShare(id) {
	Object.assign(sharing, { id, plan: null, busy: false, error: "" });
	try {
		if (!(await ed.save())) throw new Error("This page has a setting that needs attention first.");
		sharing.plan = await call("abenext_studio.api.blocks.sharing_plan", { page: props.page, section_id: id });
	} catch (e) {
		sharing.error = e.message;
	}
}
async function confirmShare() {
	Object.assign(sharing, { busy: true, error: "" });
	try {
		await ed.share(sharing.id);
		sharing.id = null;
	} catch (e) {
		sharing.error = e.message;
	} finally {
		sharing.busy = false;
	}
}

// ---------------------------------------------------------------- status
const STATUS = {
	saved: { icon: "CircleCheck", text: "Saved", tone: "ok" },
	unsaved: { icon: "Pencil", text: "Unsaved changes", tone: "" },
	saving: { icon: "RefreshCw", text: "Saving…", tone: "" },
	offline: { icon: "CloudOff", text: "Offline. Changes are kept on this device", tone: "warn" },
	failed: { icon: "CircleAlert", text: "Couldn’t save", tone: "bad" },
	conflict: { icon: "TriangleAlert", text: "Someone else changed this page", tone: "bad" },
};
const chip = computed(() => STATUS[ed.status.value]);
const attention = computed(() => {
	const ids = Object.keys(ed.problems.value);
	return ed.sections.value.filter((s) => ids.includes(s.section_id));
});
function goToProblem() {
	const s = attention.value[0];
	if (!s) return;
	ed.select(s.section_id, { scroll: true });
	showInspector();
	const first = ed.problems.value[s.section_id].find((p) => /^props\./.test(p.path));
	focusPath.value = first ? first.path.split(/\.|\[|\]/).filter(Boolean).map((k) => (/^\d+$/.test(k) ? Number(k) : k)) : null;
}

// ---------------------------------------------------------------- conflict
const showDiff = ref(false);
const copied = ref(false);
const theirs = ref(null);
const diff = computed(() => (theirs.value ? differences(ed.sections.value, theirs.value) : []));
async function loadTheirs() {
	if (!theirs.value) theirs.value = (await call("abenext_studio.api.pages.get_page", { name: props.page })).sections;
}
async function compare() {
	await loadTheirs();
	showDiff.value = !showDiff.value;
}
async function copyMine() {
	await loadTheirs();
	await copyText(asText(ed.sections.value, theirs.value));
	copied.value = true;
}
async function reloadTheirs() {
	ed.discardKept();
	theirs.value = null;
	showDiff.value = copied.value = false;
	await ed.load();
}

// ---------------------------------------------------------------- leaving, previewing, publishing
const leaving = reactive({ open: false, go: null });
async function guard(to) {
	if (!ed.dirty.value || leaving.go) return true;
	if (await ed.save()) return true;
	leaving.go = to.fullPath;
	leaving.open = true;
	return false;
}
onBeforeRouteLeave(guard);
onBeforeRouteUpdate(guard);
function leaveAnyway() {
	leaving.open = false;
	router.push(leaving.go);
}
function stay() {
	Object.assign(leaving, { open: false, go: null });
}
function beforeUnload(e) {
	if (!ed.dirty.value) return;
	ed.save();
	e.preventDefault();
	e.returnValue = "";
}
const previewError = ref("");
async function preview() {
	previewError.value = "";
	const tab = window.open("", "_blank");
	try {
		if (ed.dirty.value) await ed.save();
		const r = await call("abenext_studio.api.pages.get_preview_link", { name: props.page });
		if (tab) tab.location = r.url;
	} catch (e) {
		if (tab) tab.close();
		previewError.value = e.message;
	}
}
function openPage(name) {
	if (name !== props.page) router.push(`/editor/${encodeURIComponent(name)}`);
}

// ---------------------------------------------------------------- keyboard
function shortcut(name) {
	if (name === "save") ed.save();
	else if (name === "undo") ed.undo();
	else if (name === "redo") ed.redo();
}
function onKey(e) {
	if (e.key === "Escape" && !isWide.value && !document.querySelector(".stu-dlg")) {
		left.value = right.value = false;
		return;
	}
	if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
	const k = e.key.toLowerCase();
	const name = k === "s" ? "save" : k === "z" ? (e.shiftKey ? "redo" : "undo") : k === "y" ? "redo" : null;
	if (!name) return;
	e.preventDefault();
	shortcut(name);
}

onMounted(async () => {
	small.addEventListener("change", onSmall);
	wide.addEventListener("change", onWide);
	window.addEventListener("keydown", onKey);
	window.addEventListener("beforeunload", beforeUnload);
	await ed.load();
	if (ed.page.value) {
		rememberPage(props.page);
		document.title = `${ed.page.value.title} · Visual editor · Abenext Studio`;
	}
});
onBeforeUnmount(() => {
	small.removeEventListener("change", onSmall);
	wide.removeEventListener("change", onWide);
	window.removeEventListener("keydown", onKey);
	window.removeEventListener("beforeunload", beforeUnload);
	clearTimeout(caughtTimer);
	ed.close();
});
</script>

<template>
	<div class="ev">
		<header class="ev-bar">
			<div class="ev-bar__left">
				<router-link class="ed-tool" to="/pages" aria-label="Back to Pages" title="Back to Pages"><StudioIcon name="ArrowLeft" :size="18" /></router-link>
				<template v-if="ed.data.value">
					<label class="ev-page">
						<span class="stu-sr-only">Page</span>
						<select :value="page" @change="openPage($event.target.value)">
							<option v-for="p in ed.data.value.pages" :key="p.name" :value="p.name">{{ p.title }}</option>
						</select>
						<StudioIcon name="ChevronDown" :size="15" />
					</label>
					<span class="ev-chip" :class="chip.tone && `is-${chip.tone}`" role="status"><StudioIcon :name="chip.icon" :size="14" /><span>{{ chip.text }}</span></span>
				</template>
			</div>
			<div v-if="ed.data.value" class="ev-bar__mid">
				<div v-if="ed.can.value.design && !isPhone" class="ev-seg" role="group" aria-label="Editing mode">
					<button type="button" :aria-pressed="!designer ? 'true' : 'false'" @click="designer = false">Content</button>
					<button type="button" :aria-pressed="designer ? 'true' : 'false'" @click="designer = true">Designer</button>
				</div>
				<div class="ev-seg ev-devices" role="group" aria-label="Screen size">
					<button v-for="d in DEVICES" :key="d.key" type="button" :class="`is-${d.key}`" :title="`${d.label}, ${d.width} px`" :aria-label="`${d.label}, ${d.width} pixels`" :aria-pressed="device === d.key ? 'true' : 'false'" @click="device = d.key"><StudioIcon :name="d.icon" :size="17" /></button>
				</div>
				<div class="ev-seg ev-zoom" role="group" aria-label="Zoom">
					<button type="button" :aria-pressed="fit ? 'true' : 'false'" @click="fit = true">Fit</button>
					<button type="button" :aria-pressed="!fit ? 'true' : 'false'" @click="fit = false">100%</button>
				</div>
			</div>
			<div v-if="ed.data.value" class="ev-bar__right">
				<button type="button" class="ed-tool" aria-label="Undo" title="Undo (Ctrl + Z)" :disabled="!ed.canUndo.value" @click="ed.undo()"><StudioIcon name="Undo2" :size="18" /></button>
				<button type="button" class="ed-tool" aria-label="Redo" title="Redo (Ctrl + Shift + Z)" :disabled="!ed.canRedo.value" @click="ed.redo()"><StudioIcon name="Redo2" :size="18" /></button>
				<StudioButton class="ev-preview" icon="Eye" @click="preview">Preview</StudioButton>
				<StudioButton to="/publish" variant="primary">{{ ed.can.value.publish ? "Publish" : "Review" }}</StudioButton>
			</div>
		</header>

		<div v-if="ed.loadError.value" class="ev-fail" role="alert">
			<h1>This page couldn't be opened</h1>
			<p>{{ ed.loadError.value }}</p>
			<div class="ed-row"><StudioButton variant="primary" @click="ed.load()">Try again</StudioButton><StudioButton to="/pages">Back to Pages</StudioButton></div>
		</div>
		<div v-else-if="!ed.data.value" class="ev-body" aria-busy="true"><div class="ev-side"></div><div class="ev-load"><span class="stu-skeleton"></span></div><div class="ev-side"></div></div>

		<template v-else>
			<div class="ev-notices" aria-live="polite">
				<LicenceBanner />
				<div v-if="!ed.can.value.edit_content && !allowed('edit_content')" class="ev-notice"><StudioIcon name="Lock" :size="16" /><span>You can look at this page. Editing it needs the Content Editor or Website Designer role.</span></div>
				<div v-if="company" class="ev-notice is-info"><StudioIcon name="Users" :size="16" /><span>{{ company }}</span></div>
				<div v-if="caughtUp" class="ev-notice is-info"><StudioIcon name="RefreshCw" :size="16" /><span>{{ caughtUp }}</span></div>
				<div v-if="ed.restorable.value" class="ev-notice">
					<StudioIcon name="History" :size="16" />
					<span>This device has changes to this page that weren't saved.<template v-if="ed.restorable.value.base_rev !== ed.page.value.draft_rev"> The page has been saved since then, so check the result.</template></span>
					<StudioButton size="sm" variant="primary" @click="ed.restoreKept()">Bring them back</StudioButton>
					<StudioButton size="sm" @click="ed.discardKept()">Discard</StudioButton>
				</div>
				<div v-if="ed.status.value === 'conflict'" class="ev-notice is-bad">
					<StudioIcon name="TriangleAlert" :size="16" />
					<div>
						<b>{{ (ed.conflict.value && ed.conflict.value.modified_by_name) || "Someone" }} saved a newer version of {{ ed.conflict.value && ed.conflict.value.doctype === "Studio Block" ? "the shared header or footer" : "this page" }}.</b> Your changes are still here but aren't saved. Copy what you need, then open the newer version.
						<ul v-if="showDiff" class="ev-diff"><li v-for="d in diff" :key="d.id"><b>{{ d.name }}</b>: {{ d.what }}</li><li v-if="!diff.length">The sections are the same.</li></ul>
					</div>
					<StudioButton size="sm" @click="compare">{{ showDiff ? "Hide" : "Compare" }}</StudioButton>
					<StudioButton size="sm" icon="Copy" @click="copyMine">{{ copied ? "Copied" : "Copy my changes" }}</StudioButton>
					<StudioButton size="sm" variant="primary" @click="reloadTheirs">Open the newer version</StudioButton>
				</div>
				<div v-if="ed.status.value === 'failed'" class="ev-notice is-bad">
					<StudioIcon name="CircleAlert" :size="16" /><span>{{ ed.saveError.value }}</span>
					<StudioButton v-if="attention.length" size="sm" @click="goToProblem">Show me</StudioButton>
					<StudioButton size="sm" @click="ed.save()">Try again</StudioButton>
				</div>
				<div v-if="previewError" class="ev-notice is-bad"><StudioIcon name="CircleAlert" :size="16" /><span>{{ previewError }}</span></div>
			</div>

			<div class="ev-body" :class="{ 'is-wide': isWide }">
				<aside v-show="left" id="ev-left" class="ev-side ev-side--left" aria-label="Page structure">
					<StructurePanel :ed="ed" :people="people" :design="design" @add="library.open = true" @delete="(id) => (removing = id)" @chosen="showInspector" />
				</aside>
				<main id="stu-main" class="ev-main" tabindex="-1">
					<EditorCanvas :ed="ed" :width="current.width" :label="current.label" :fit="fit" @select="onCanvasSelect" @shortcut="shortcut" />
				</main>
				<aside v-show="right" id="ev-right" class="ev-side ev-side--right" aria-label="Section settings">
					<SectionInspector :ed="ed" :design="design" :focus-path="focusPath" @focused="focusPath = null" @share="openShare" />
					<p v-if="isPhone && ed.can.value.design" class="ev-larger">Layout, style and motion are available on a larger screen.</p>
				</aside>
			</div>

			<footer class="ev-foot">
				<button type="button" :aria-expanded="left ? 'true' : 'false'" aria-controls="ev-left" @click="panel('left')"><StudioIcon name="PanelLeft" :size="16" />Structure</button>
				<label v-if="ed.data.value.records.length" class="ev-record">Shown with
					<select :value="ed.record.value" @change="ed.showRecord($event.target.value)"><option v-for="r in ed.data.value.records" :key="r.name" :value="r.name">{{ r.title }}</option></select>
				</label>
				<button type="button" :aria-expanded="right ? 'true' : 'false'" aria-controls="ev-right" @click="panel('right')">Settings<StudioIcon name="PanelRight" :size="16" /></button>
			</footer>
		</template>

		<p class="stu-sr-only" aria-live="polite">{{ ed.announce.value }}</p>

		<ComponentLibrary :open="library.open" :page-title="ed.page.value ? ed.page.value.title : ''" :busy-id="library.busy" :error="library.error" @close="library.open = false" @add="addSection">
			<p v-if="afterName" class="ev-after">Goes below “{{ afterName }}”.</p>
		</ComponentLibrary>
		<MediaPicker :open="picker.open" @close="picker.open = false" @pick="picked" />
		<StudioDialog :open="!!removing" title="Delete this section?" width="440px" @close="removing = null">
			<p v-if="removingSection">“{{ ed.nameOf(removingSection) }}” and its content are removed from this draft. The live website doesn't change until you publish, and Undo brings the section back while the editor is open.</p>
			<p v-if="removingSection && removingSection.block" class="ev-linked">Only this page loses it. Other pages keep the shared one.</p>
			<p v-if="removingSection && removingSection.anchor" class="ev-linked">Links to #{{ removingSection.anchor }} will open the top of the page instead.</p>
			<template #footer>
				<StudioButton @click="removing = null">Keep it</StudioButton>
				<StudioButton variant="primary" icon="Trash2" @click="confirmRemove">Delete section</StudioButton>
			</template>
		</StudioDialog>
		<StudioDialog :open="!!sharing.id" :title="sharing.plan ? `Use this ${sharing.plan.area.toLowerCase()} on every page?` : 'Use on every page?'" width="480px" @close="sharing.id = null">
			<p v-if="sharing.error" class="ed-error" role="alert">{{ sharing.error }}</p>
			<template v-if="sharing.plan">
				<p>Every page with a {{ sharing.plan.area.toLowerCase() }} will show this one. From then on you edit it once, from any page.</p>
				<template v-if="changing.length">
					<p class="ev-linked">{{ changing.length === 1 ? "One page has a different one now, which will be replaced:" : "These pages have a different one now, which will be replaced:" }}</p>
					<ul class="ev-diff"><li v-for="p in changing" :key="p.name">{{ p.title }}</li></ul>
				</template>
				<p class="ev-linked">Each page's current version is saved first, and you can restore it from Pages. The live website doesn't change until you publish.</p>
			</template>
			<template #footer>
				<StudioButton @click="sharing.id = null">Cancel</StudioButton>
				<StudioButton variant="primary" icon="Layers" :disabled="!sharing.plan || sharing.busy" @click="confirmShare">{{ sharing.busy ? "Working…" : "Use on every page" }}</StudioButton>
			</template>
		</StudioDialog>
		<StudioDialog :open="leaving.open" title="Your changes aren't saved" width="460px" @close="stay">
			<p>{{ ed.status.value === "conflict" ? "Someone else saved a newer version of this page." : ed.status.value === "offline" ? "The server can't be reached right now." : ed.saveError.value }}</p>
			<p class="ev-linked">If you leave, your changes stay on this device. Studio offers them when you open this page again.</p>
			<template #footer>
				<StudioButton @click="leaveAnyway">Leave</StudioButton>
				<StudioButton variant="primary" @click="stay">Keep editing</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.ev { display: flex; flex-direction: column; height: 100vh; height: 100dvh; overflow: hidden; background: var(--stu-canvas); }
.ev-bar { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 14px; flex: none; min-height: 60px; padding: 8px 16px; border-bottom: 1px solid var(--stu-border); }
.ev-bar__left, .ev-bar__mid, .ev-bar__right { display: flex; align-items: center; gap: 10px; min-width: 0; }
.ev-bar__right { justify-content: flex-end; gap: 6px; }
.ev-preview { margin: 0 4px; }
.ev-page { position: relative; display: flex; align-items: center; min-width: 0; }
.ev-page select { max-width: 200px; padding: 7px 28px 7px 8px; border: 1px solid transparent; border-radius: 8px; background: none; appearance: none; font: 700 15px/1.3 var(--stu-font-ui); color: var(--stu-navy); text-overflow: ellipsis; cursor: pointer; }
.ev-page select:hover { background: var(--stu-frost); }
.ev-page :deep(svg) { position: absolute; right: 8px; pointer-events: none; }
.ev-chip { display: inline-flex; align-items: center; gap: 6px; min-width: 0; padding: 5px 10px; border-radius: 999px; background: var(--stu-info-bg); color: var(--stu-info); font-size: 12.5px; font-weight: 600; }
.ev-chip span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ev-chip :deep(svg) { flex: none; }
.ev-chip.is-ok { background: var(--stu-success-bg); color: var(--stu-success); }
.ev-chip.is-warn { background: var(--stu-warning-bg); color: var(--stu-warning); }
.ev-chip.is-bad { background: var(--stu-error-bg); color: var(--stu-error); }
.ev-seg { display: flex; padding: 3px; border-radius: 10px; background: var(--stu-info-bg); }
.ev-seg button { display: grid; place-items: center; height: 34px; padding: 0 12px; border: 0; border-radius: 8px; background: none; color: var(--stu-text-2); font: 500 13px/1 var(--stu-font-ui); cursor: pointer; }
.ev-seg button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); font-weight: 600; box-shadow: var(--stu-shadow-sm); }
.ev-devices .is-tablet :deep(svg) { transform: rotate(90deg); }
.ev-body { position: relative; display: flex; flex: 1; min-height: 0; }
.ev-main { display: grid; flex: 1; min-width: 0; outline: none; }
.ev-side { width: 256px; flex: none; overflow-y: auto; background: #fff; }
.ev-side--left { border-right: 1px solid var(--stu-border); }
.ev-side--right { width: 336px; border-left: 1px solid var(--stu-border); }
.ev-load { flex: 1; padding: 40px; background: #e9edf3; }
.ev-load .stu-skeleton { display: block; height: 70%; border-radius: 12px; }
.ev-notice { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 9px 18px; border-bottom: 1px solid var(--stu-border); background: var(--stu-warning-bg); color: #5c3600; font-size: 13.5px; }
.ev-notice > span, .ev-notice > div { flex: 1; min-width: 220px; }
.ev-notice > :deep(svg) { flex: none; }
.ev-notice.is-info { background: var(--stu-info-bg); color: var(--stu-text); }
.ev-notice.is-bad { background: var(--stu-error-bg); color: #7a1710; }
.ev-diff { margin: 8px 0 2px; padding-left: 18px; }
.ev-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex: none; height: 38px; padding: 0 10px; border-top: 1px solid var(--stu-border); font-size: 12.5px; color: var(--stu-text-2); }
.ev-foot button { display: flex; align-items: center; gap: 7px; height: 30px; padding: 0 10px; border: 0; border-radius: 7px; background: none; color: var(--stu-text-2); font-weight: 500; cursor: pointer; }
.ev-foot button:hover, .ev-foot button[aria-expanded="true"] { background: var(--stu-frost); color: var(--stu-navy); }
.ev-record { display: flex; align-items: center; gap: 8px; min-width: 0; }
.ev-record select { max-width: 260px; min-width: 0; padding: 4px 8px; border: 1px solid var(--stu-border); border-radius: 7px; background: #fff; font: inherit; color: var(--stu-navy); }
.ev-larger { padding: 0 18px 28px; color: var(--stu-text-2); font-size: 13px; }
.ev-fail { display: grid; gap: 14px; place-content: center; flex: 1; padding: 24px; }
.ev-fail h1 { font-size: 24px; }
.ev-linked { margin-top: 10px; color: var(--stu-text-2); }
.ev-after { margin-bottom: 14px; color: var(--stu-text-2); font-size: 13px; }
@media (max-width: 1279.98px) {
	.ev-side { position: absolute; z-index: 10; top: 0; bottom: 0; width: min(300px, 88vw); box-shadow: var(--stu-shadow-float); }
	.ev-side--left { left: 0; }
	.ev-side--right { right: 0; width: min(360px, 92vw); }
	.ev-zoom { display: none; }
}
@media (max-width: 1023.98px) {
	.ev-bar { grid-template-columns: minmax(0, 1fr) auto; }
	.ev-bar__mid { grid-row: 2; grid-column: 1 / -1; justify-content: center; }
}
@media (max-width: 767.98px) {
	.ev-bar { padding: 6px 10px; gap: 6px; }
	.ev-bar__mid { display: none; }
	.ev-chip span { display: none; }
	.ev-chip { padding: 7px; }
	.ev-bar__left { gap: 4px; }
	.ev-bar__right { gap: 2px; }
	.ev-page { flex: 1; }
	.ev-page select { width: 100%; max-width: none; padding: 7px 22px 7px 4px; }
	.ev-page :deep(svg) { right: 4px; }
	.ev-preview :deep(span) { display: none; }
	.ev-preview { padding: 0 11px; margin: 0; }
	.ev-side, .ev-side--right { top: auto; left: 0; right: 0; width: 100%; height: 62%; border: 0; border-top: 1px solid var(--stu-border); border-radius: 16px 16px 0 0; }
	.ev-body :deep(.cv) { padding: 8px 8px 10px; }
}
</style>
