<script setup>
// A link: to a page of this website (and a section on it), to a section of this page, or to a web address.
import { computed, inject } from "vue";
import StudioField from "@/components/StudioField.vue";

const props = defineProps({ modelValue: { type: Object, default: null }, label: { type: String, required: true }, id: { type: String, required: true }, errorAt: { type: Function, required: true } });
const emit = defineEmits(["update:modelValue"]);
const { pages, ownAnchors } = inject("pageEditor");

const value = computed(() => props.modelValue || {});
const kind = computed(() => value.value.type || "none");
const KINDS = [
	{ value: "none", label: "No link" },
	{ value: "page", label: "A page of this website" },
	{ value: "anchor", label: "A section of this page" },
	{ value: "url", label: "Web address, email or phone" },
];
const pageOptions = computed(() => [{ value: "", label: "Choose a page" }, ...pages.value.map((p) => ({ value: p.name, label: `${p.title} (${p.route})` }))]);
const target = computed(() => pages.value.find((p) => p.name === value.value.page));
const withCurrent = (list, current) => (current && !list.includes(current) ? [...list, current] : list);
const pageAnchors = computed(() => [{ value: "", label: "Top of the page" }, ...withCurrent((target.value && target.value.anchors) || [], value.value.anchor).map((a) => ({ value: a, label: `#${a}` }))]);
const anchors = computed(() => [{ value: "", label: "Choose a section" }, ...withCurrent(ownAnchors.value, (value.value.anchor || "").replace(/^#/, "")).map((a) => ({ value: a, label: `#${a}` }))]);

function setKind(type) {
	const keep = value.value.new_tab ? { new_tab: true } : {};
	emit("update:modelValue", type === "none" ? { type } : { type, ...keep });
}
function set(key, v) {
	const next = { ...value.value };
	if (v === "" || v === false) delete next[key];
	else next[key] = v;
	if (key === "page") delete next.anchor;
	emit("update:modelValue", next);
}
</script>

<template>
	<fieldset class="ed-group">
		<legend class="ed-label">{{ label }}</legend>
		<StudioField :id="id" label="Goes to" type="select" :model-value="kind" :options="KINDS" @update:model-value="setKind" />
		<template v-if="kind === 'page'">
			<StudioField label="Page" type="select" :model-value="value.page || ''" :options="pageOptions" :error="errorAt('page')" @update:model-value="(v) => set('page', v)" />
			<StudioField v-if="pageAnchors.length > 1" label="Section" type="select" :model-value="value.anchor || ''" :options="pageAnchors" :error="errorAt('anchor')" @update:model-value="(v) => set('anchor', v)" />
		</template>
		<StudioField v-else-if="kind === 'anchor'" label="Section" type="select" :model-value="(value.anchor || '').replace(/^#/, '')" :options="anchors" :error="errorAt('anchor')"
			hint="Give a section a link name in its Layout tab to list it here." @update:model-value="(v) => set('anchor', v)" />
		<StudioField v-else-if="kind === 'url'" label="Address" :model-value="value.url || ''" placeholder="https://, mailto: or tel:" :error="errorAt('url')" @update:model-value="(v) => set('url', v.trim())" />
		<StudioField v-if="kind === 'page' || kind === 'url'" label="Open in a new tab" type="toggle" :model-value="!!value.new_tab" @update:model-value="(v) => set('new_tab', v)" />
	</fieldset>
</template>
