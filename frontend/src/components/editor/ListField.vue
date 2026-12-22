<script setup>
// An ordered list of texts or of small groups of settings. One item is open at a time.
import { computed, inject, nextTick, ref, watch } from "vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioIcon from "@/components/StudioIcon.vue";
import SchemaField from "./SchemaField.vue";

const props = defineProps({ modelValue: { type: Array, default: () => [] }, node: { type: Object, required: true }, item: { type: Object, required: true }, label: { type: String, required: true }, path: { type: Array, required: true }, defs: { type: Object, required: true }, id: { type: String, required: true }, error: { type: String, default: null } });
const emit = defineEmits(["update:modelValue"]);
const { focusPath, hasProblemUnder } = inject("pageEditor");
const items = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const open = ref(-1);
const list = ref(null);
const max = computed(() => props.node.maxItems || 12);
const min = computed(() => props.node.minItems || 0);
const isGroup = computed(() => props.item.type === "object");

// opening the item that contains a field someone clicked on the page
watch(
	focusPath,
	(p) => {
		if (p && props.path.every((k, i) => p[i] === k) && typeof p[props.path.length] === "number") open.value = p[props.path.length];
	},
	{ immediate: true }
);
function title(it, i) {
	if (typeof it === "string") return it || `Item ${i + 1}`;
	for (const key of ["title", "heading", "label", "name", "question", "text", "value"]) if (it && typeof it[key] === "string" && it[key].trim()) return it[key];
	const first = Object.values(it || {}).find((v) => typeof v === "string" && v.trim());
	return first || `Item ${i + 1}`;
}
function blank() {
	if (!isGroup.value) return props.item.type === "string" ? "" : null;
	const out = {};
	for (const [k, sub] of Object.entries(props.item.properties || {})) if (sub.default !== undefined) out[k] = sub.default;
	return out;
}
function add() {
	if (items.value.length >= max.value) return;
	emit("update:modelValue", [...items.value, blank()]);
	open.value = items.value.length;
	nextTick(() => {
		const row = list.value && list.value.lastElementChild;
		const el = row && row.querySelector(".ed-list__body input, .ed-list__body textarea");
		el && el.focus();
	});
}
function remove(i) {
	emit("update:modelValue", items.value.filter((_x, k) => k !== i));
	open.value = -1;
}
function move(i, d) {
	const j = i + d;
	if (j < 0 || j >= items.value.length) return;
	const next = items.value.slice();
	[next[i], next[j]] = [next[j], next[i]];
	emit("update:modelValue", next);
	if (open.value === i) open.value = j;
	else if (open.value === j) open.value = i;
}
</script>

<template>
	<fieldset class="ed-group ed-list">
		<legend class="ed-label">{{ label }} <small>{{ items.length }} of {{ max }}</small></legend>
		<ol v-if="items.length" ref="list">
			<li v-for="(it, i) in items" :key="i" :class="{ 'is-open': open === i }">
				<div class="ed-list__head">
					<button type="button" class="ed-list__title" :aria-expanded="open === i ? 'true' : 'false'" @click="open = open === i ? -1 : i">
						<StudioIcon name="ChevronDown" :size="15" />
						<span>{{ title(it, i) }}</span>
						<StudioIcon v-if="hasProblemUnder([...path, i])" name="CircleAlert" :size="15" class="ed-bad" />
					</button>
					<button type="button" class="ed-tool" :disabled="i === 0" :aria-label="`Move ${title(it, i)} up`" @click="move(i, -1)"><StudioIcon name="ArrowUp" :size="15" /></button>
					<button type="button" class="ed-tool" :disabled="i === items.length - 1" :aria-label="`Move ${title(it, i)} down`" @click="move(i, 1)"><StudioIcon name="ArrowDown" :size="15" /></button>
					<button type="button" class="ed-tool" :disabled="items.length <= min" :aria-label="`Remove ${title(it, i)}`" @click="remove(i)"><StudioIcon name="Trash2" :size="15" /></button>
				</div>
				<div v-if="open === i" class="ed-list__body">
					<template v-if="isGroup">
						<SchemaField v-for="(sub, key) in item.properties" :key="key" :node="sub" :name="key" :path="[...path, i, key]" :defs="defs" :value="it ? it[key] : undefined" :required="(item.required || []).includes(key)" />
					</template>
					<SchemaField v-else :node="item" name="Text" :path="[...path, i]" :defs="defs" :value="it" />
				</div>
			</li>
		</ol>
		<p v-else class="ed-hint">Nothing added yet.</p>
		<StudioButton :id="id" size="sm" icon="Plus" :disabled="items.length >= max" @click="add">Add</StudioButton>
		<p v-if="error" class="ed-error" role="alert">{{ error }}</p>
	</fieldset>
</template>

<style scoped>
.ed-list ol { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
.ed-list li { border: 1px solid var(--stu-border); border-radius: 9px; background: #fff; }
.ed-list li.is-open { border-color: var(--stu-border-strong); }
.ed-list__head { display: flex; align-items: center; padding: 3px; }
.ed-list__title { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; height: 32px; padding: 0 6px; border: 0; background: none; color: var(--stu-navy); font: 500 13px/1.2 var(--stu-font-ui); text-align: left; cursor: pointer; }
.ed-list__title span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ed-list__title :deep(svg) { flex: none; transition: transform var(--stu-fast) ease; }
.ed-list__title[aria-expanded="false"] > :deep(svg:first-child) { transform: rotate(-90deg); }
.ed-list__body { display: grid; gap: 14px; padding: 8px 12px 14px; border-top: 1px solid var(--stu-border); }
.ed-bad { color: var(--stu-error); }
legend small { margin-left: 6px; font-weight: 500; color: var(--stu-text-3); }
</style>
