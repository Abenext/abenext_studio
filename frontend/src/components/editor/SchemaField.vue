<script setup>
// The right control for one setting, chosen from the component's own description of it.
import { computed, inject } from "vue";
import StudioField from "@/components/StudioField.vue";
import { pathText } from "@/lib/editor/sections";
import ChoiceField from "./ChoiceField.vue";
import IconField from "./IconField.vue";
import ImageField from "./ImageField.vue";
import LinkField from "./LinkField.vue";
import ListField from "./ListField.vue";
import RichTextField from "./RichTextField.vue";

const props = defineProps({
	node: { type: Object, required: true },
	name: { type: String, required: true },
	path: { type: Array, required: true }, // from the section: ["props", "heading"]
	defs: { type: Object, required: true },
	value: { default: undefined },
	fallback: { default: undefined }, // shown when nothing is set
	required: { type: Boolean, default: false },
});
const { change, problemAt, collections } = inject("pageEditor");

function resolve(node) {
	const ref = node.$ref;
	if (ref && ref.startsWith("#/$defs/")) {
		const { $ref, ...own } = node;
		return { ...props.defs[ref.slice(8)], ...own };
	}
	return node;
}
const n = computed(() => resolve(props.node));
const id = computed(() => `ed-${pathText(props.path).replace(/[^\w]+/g, "-")}`);
const label = computed(() => n.value.title || props.name.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase()));
const hint = computed(() => n.value["x-help"] || n.value.description || null);
const error = computed(() => problemAt(props.path));
const errorAt = (key) => problemAt([...props.path, key]);
const kind = computed(() => {
	const x = n.value;
	if (x.$ref === "studio://image") return "image";
	if (x.$ref === "studio://link") return "link";
	if (x.$ref === "studio://icon") return "icon";
	if (x.$ref === "studio://rich-text") return "rich";
	if (x["x-widget"] === "collection") return "collection";
	if (x.enum) return "choice";
	if (x.type === "array") return "list";
	if (x.type === "object") return "group";
	if (x.type === "boolean") return "toggle";
	if (x.type === "integer" || x.type === "number") return "number";
	return x["x-widget"] === "textarea" || (x.maxLength || 0) > 160 ? "textarea" : "text";
});
const shown = computed(() => (props.value !== undefined && props.value !== null ? props.value : props.fallback !== undefined ? props.fallback : n.value.default));
const set = (v, opts) => change(props.path, v, opts);
function setNumber(v) {
	if (v === "" || v === null) return set(undefined);
	const num = Number(v);
	if (!Number.isNaN(num)) set(n.value.type === "integer" ? Math.round(num) : num);
}
const collectionOptions = computed(() => {
	const list = collections.value.map((c) => ({ value: c.key, label: c.label }));
	return props.required ? list : [{ value: "", label: "None" }, ...list];
});
</script>

<template>
	<div class="ed-field" :data-ed-path="pathText(path)">
		<ImageField v-if="kind === 'image'" :id="id" :model-value="value" :label="label" :required="required" :error="error" :error-at="errorAt" @update:model-value="(v) => set(v)" />
		<LinkField v-else-if="kind === 'link'" :id="id" :model-value="value" :label="label" :error-at="errorAt" @update:model-value="(v) => set(v)" />
		<template v-else-if="kind === 'icon'">
			<IconField :id="id" :model-value="value || ''" :label="label" :required="required" @update:model-value="(v) => set(v || undefined, { joins: false })" />
			<p v-if="error" class="ed-error" role="alert">{{ error }}</p>
		</template>
		<RichTextField v-else-if="kind === 'rich'" :id="id" :model-value="value || ''" :label="label" :hint="hint" :error="error" @update:model-value="(v) => set(v)" />
		<ListField v-else-if="kind === 'list'" :id="id" :model-value="value || []" :node="n" :item="resolve(n.items)" :label="label" :path="path" :defs="defs" :error="error" @update:model-value="(v) => set(v, { joins: false })" />
		<fieldset v-else-if="kind === 'group'" class="ed-group ed-box">
			<legend class="ed-label">{{ label }}</legend>
			<SchemaField v-for="(sub, key) in n.properties" :key="key" :node="sub" :name="key" :path="[...path, key]" :defs="defs" :value="value ? value[key] : undefined" :required="(n.required || []).includes(key)" />
		</fieldset>
		<ChoiceField v-else-if="kind === 'choice'" :id="id" :model-value="shown" :options="n.enum" :label="label" :hint="hint" :error="error" :empty="!required && n.default === undefined && fallback === undefined" @update:model-value="(v) => set(v, { joins: false })" />
		<StudioField v-else-if="kind === 'collection'" :id="id" type="select" :label="label" :hint="hint" :error="error" :model-value="value || ''" :options="collectionOptions" @update:model-value="(v) => set(v || undefined, { joins: false })" />
		<StudioField v-else-if="kind === 'toggle'" :id="id" type="toggle" :label="label" :hint="hint" :error="error" :model-value="!!shown" @update:model-value="(v) => set(v, { joins: false })" />
		<StudioField v-else-if="kind === 'number'" :id="id" type="number" :label="label" :hint="hint" :error="error" :model-value="shown ?? ''" :min="n.minimum" :max="n.maximum" :step="n.type === 'integer' ? 1 : null" @update:model-value="setNumber" />
		<StudioField v-else :id="id" :type="kind" :label="label" :hint="hint" :error="error" :required="required" :maxlength="n.maxLength" :recommended="n.maxLength && String(value || '').length > n.maxLength * 0.8 ? n.maxLength : null" :model-value="shown ?? ''" @update:model-value="(v) => set(v)" />
	</div>
</template>
