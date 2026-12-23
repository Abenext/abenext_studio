<script setup>
// The page's sections in order. Everything the mouse can do here also works from the keyboard.
import { computed, nextTick, ref } from "vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ ed: { type: Object, required: true }, design: Boolean, people: { type: Array, default: () => [] } });
const emit = defineEmits(["add", "delete", "chosen"]);
const ed = props.ed;
const list = ref(null);
const dragging = ref(null);
const dropAt = ref(null); // position in the list the dragged section would take

const rows = computed(() =>
	ed.sections.value.map((s, i) => {
		const landmark = ed.landmarkOf(s);
		const { start, end } = ed.range.value;
		return { s, i, fixed: i < start || i >= end, landmark, bad: !s.available || (ed.problems.value[s.section_id] || []).length > 0 };
	})
);
// Sections still called after their component also show their own heading, so four "Icon cards" can be told apart.
function headingOf(s) {
	if (s.label && s.label !== s.component_name) return "";
	const text = s.props.heading || s.props.title || s.props.eyebrow;
	return typeof text === "string" ? text : "";
}
const peopleIn = (id) => props.people.filter((p) => p.here && !p.me && p.spot === id).map((p) => p.name);
const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => Array.from(w)[0]).join("").toUpperCase();
const selectedRow = computed(() => rows.value.find((r) => r.s.section_id === ed.selectedId.value) || null);

function choose(id) {
	ed.select(id, { scroll: true });
	emit("chosen", id);
}
async function focusRow(id) {
	await nextTick();
	const el = list.value && list.value.querySelector(`[data-id="${id}"]`);
	el && el.focus();
}
function onKey(e, row) {
	const id = row.s.section_id;
	if (e.key === "ArrowUp" || e.key === "ArrowDown") {
		e.preventDefault();
		const d = e.key === "ArrowUp" ? -1 : 1;
		if (e.altKey) {
			if (props.design && ed.moveBy(id, d)) focusRow(id);
			return;
		}
		const next = rows.value[row.i + d];
		if (next) {
			ed.select(next.s.section_id, { scroll: true });
			focusRow(next.s.section_id);
		}
	} else if (e.key === "Delete" && props.design) {
		e.preventDefault();
		emit("delete", id);
	}
}
function dragStart(e, row) {
	dragging.value = row.s.section_id;
	e.dataTransfer.effectAllowed = "move";
	e.dataTransfer.setData("text/plain", row.s.section_id);
}
function dragOver(e, row) {
	if (!dragging.value) return;
	const { start, end } = ed.range.value;
	const box = e.currentTarget.getBoundingClientRect();
	const at = Math.max(start, Math.min(end, row.i + (e.clientY > box.top + box.height / 2 ? 1 : 0)));
	e.preventDefault();
	dropAt.value = at;
}
function drop() {
	const from = ed.indexOf(dragging.value);
	const at = dropAt.value;
	if (dragging.value && at !== null) ed.moveTo(dragging.value, at > from ? at - 1 : at);
	dragEnd();
}
function dragEnd() {
	dragging.value = null;
	dropAt.value = null;
}
</script>

<template>
	<div class="sp">
		<p class="ed-eyebrow">Page structure</p>
		<h2>{{ ed.page.value.title }}</h2>
		<ul v-if="rows.length" ref="list" class="sp-list" aria-label="Sections of this page" @drop.prevent="drop" @dragleave.self="dropAt = null">
			<li
				v-for="row in rows"
				:key="row.s.section_id"
				:class="{ 'is-on': row.s.section_id === ed.selectedId.value, 'is-hover': row.s.section_id === ed.hoveredId.value, 'is-hidden': row.s.hidden, 'is-drag': dragging === row.s.section_id, 'drop-before': dropAt === row.i, 'drop-after': dropAt === rows.length && row.i === rows.length - 1 }"
				:draggable="design && !row.fixed ? 'true' : undefined"
				@dragstart="dragStart($event, row)"
				@dragover="dragOver($event, row)"
				@dragend="dragEnd"
				@mouseenter="ed.hover(row.s.section_id)"
				@mouseleave="ed.hover(null)"
			>
				<button type="button" class="sp-row" :data-id="row.s.section_id" :aria-current="row.s.section_id === ed.selectedId.value ? 'true' : undefined" @click="choose(row.s.section_id)" @keydown="onKey($event, row)">
					<StudioIcon :name="row.fixed ? 'PanelsTopLeft' : 'GripVertical'" :size="16" class="sp-grip" />
					<span class="sp-text"><span class="sp-name">{{ ed.nameOf(row.s) }}</span><small v-if="headingOf(row.s)">{{ headingOf(row.s) }}</small></span>
					<span v-for="who in peopleIn(row.s.section_id)" :key="who" class="sp-who" :title="`${who} is here`"><span aria-hidden="true">{{ initials(who) }}</span><span class="stu-sr-only">{{ who }} is here</span></span>
					<span v-if="row.s.block" class="sp-shared" title="Shared by all pages that use it"><StudioIcon name="Layers" :size="15" /><span class="stu-sr-only">shared by all pages</span></span>
					<StudioIcon v-if="row.bad" name="CircleAlert" :size="15" class="ed-bad" />
					<span v-if="row.bad" class="stu-sr-only">needs attention</span>
					<template v-if="row.s.hidden"><StudioIcon name="EyeOff" :size="15" /><span class="stu-sr-only">hidden</span></template>
				</button>
			</li>
		</ul>
		<p v-else class="ed-hint">This page has no sections yet.</p>

		<template v-if="design">
			<div v-if="selectedRow" class="sp-tools" role="group" :aria-label="`Actions for ${ed.nameOf(selectedRow.s)}`">
				<button type="button" class="ed-tool" title="Move up (Alt + ↑)" aria-label="Move up" :disabled="selectedRow.fixed || selectedRow.i <= ed.range.value.start" @click="ed.moveBy(selectedRow.s.section_id, -1)"><StudioIcon name="ArrowUp" :size="17" /></button>
				<button type="button" class="ed-tool" title="Move down (Alt + ↓)" aria-label="Move down" :disabled="selectedRow.fixed || selectedRow.i >= ed.range.value.end - 1" @click="ed.moveBy(selectedRow.s.section_id, 1)"><StudioIcon name="ArrowDown" :size="17" /></button>
				<button type="button" class="ed-tool" title="Duplicate" aria-label="Duplicate" :disabled="selectedRow.fixed" @click="ed.duplicate(selectedRow.s.section_id)"><StudioIcon name="Copy" :size="17" /></button>
				<button type="button" class="ed-tool" :title="selectedRow.s.hidden ? 'Show' : 'Hide'" :aria-label="selectedRow.s.hidden ? 'Show section' : 'Hide section'" @click="ed.toggleHidden(selectedRow.s.section_id)"><StudioIcon :name="selectedRow.s.hidden ? 'Eye' : 'EyeOff'" :size="17" /></button>
				<button type="button" class="ed-tool" title="Delete" aria-label="Delete section" @click="emit('delete', selectedRow.s.section_id)"><StudioIcon name="Trash2" :size="17" /></button>
			</div>
			<StudioButton class="sp-add" icon="Plus" @click="emit('add')">Add section</StudioButton>
			<p class="sp-tip"><StudioIcon name="Info" :size="16" /><span>Drag sections to reorder, or use Alt + ↑ and ↓. Click the page to select.</span></p>
		</template>
		<p v-else class="sp-tip"><StudioIcon name="Info" :size="16" /><span>Click a section or some text on the page to edit it.</span></p>
	</div>
</template>

<style scoped>
.sp { padding: 20px 16px; }
h2 { margin: 6px 0 14px; font-size: 19px; font-weight: 800; overflow-wrap: anywhere; }
.sp-list { display: grid; gap: 2px; margin: 0 0 14px; padding: 0; list-style: none; }
.sp-list li { position: relative; border: 1px solid transparent; border-radius: 9px; }
.sp-list li.is-hover { background: var(--stu-frost); }
.sp-list li.is-on { border-color: var(--stu-tint-strong); background: var(--stu-tint); }
.sp-list li.is-on .sp-row { color: var(--stu-action); font-weight: 600; }
.sp-list li.is-drag { opacity: 0.45; }
.sp-list li.is-hidden .sp-name { color: var(--stu-text-3); text-decoration: line-through; }
.drop-before::before, .drop-after::after { content: ""; position: absolute; left: 4px; right: 4px; height: 3px; border-radius: 3px; background: var(--stu-brand); }
.drop-before::before { top: -3px; }
.drop-after::after { bottom: -3px; }
.sp-row { display: flex; align-items: center; gap: 9px; width: 100%; min-height: 38px; padding: 0 10px; border: 0; background: none; color: var(--stu-text-2); font-size: 14px; text-align: left; cursor: pointer; }
.sp-list li[draggable="true"] .sp-grip { cursor: grab; }
.sp-row :deep(svg) { flex: none; }
.sp-grip { color: var(--stu-text-3); }
.sp-text { display: grid; flex: 1; min-width: 0; padding: 5px 0; line-height: 1.3; }
.sp-text small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; font-weight: 400; color: var(--stu-text-2); }
.sp-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sp-tools { display: flex; justify-content: space-between; margin-bottom: 12px; padding: 4px; border: 1px solid var(--stu-border); border-radius: 10px; }
.sp-add { width: 100%; }
.sp-tip { display: flex; gap: 9px; margin-top: 16px; padding: 12px; border-radius: 10px; background: var(--stu-frost); color: var(--stu-text-2); font-size: 12.5px; }
.sp-tip :deep(svg) { flex: none; margin-top: 1px; }
.sp-shared { display: grid; color: var(--stu-text-3); }
.ed-bad { color: var(--stu-error); }
.sp-who { display: grid; place-items: center; flex: none; width: 24px; height: 24px; border-radius: 50%; background: var(--stu-info); color: #fff; font-size: 10.5px; font-weight: 700; }
</style>
