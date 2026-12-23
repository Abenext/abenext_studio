<script setup>
import { computed } from "vue";
import StudioField from "@/components/StudioField.vue";

const props = defineProps({ modelValue: { default: null }, options: { type: Array, required: true }, label: { type: String, required: true }, id: { type: String, required: true }, hint: { type: String, default: null }, error: { type: String, default: null }, empty: Boolean });
const emit = defineEmits(["update:modelValue"]);
const NICE = { alt: "Soft", tint: "Tinted", default: "Default", "none": "None" };
const nice = (v) => NICE[v] || String(v).replace(/[-_]/g, " ").replace(/^./, (c) => c.toUpperCase());
const buttons = computed(() => !props.empty && props.options.length <= 4 && props.options.reduce((n, o) => n + nice(o).length + 3, 0) <= 38);
const list = computed(() => [...(props.empty ? [{ value: "", label: "None" }] : []), ...props.options.map((o) => ({ value: o, label: nice(o) }))]);
function pick(v) {
	const original = props.options.find((o) => String(o) === String(v));
	emit("update:modelValue", v === "" ? undefined : original);
}
</script>

<template>
	<fieldset v-if="buttons" class="ed-choice">
		<legend class="ed-label">{{ label }}</legend>
		<div class="ed-choice__row">
			<label v-for="o in options" :key="o" :class="{ 'is-on': o === modelValue }">
				<input type="radio" :name="id" :value="o" :checked="o === modelValue" @change="pick(o)" /><span>{{ nice(o) }}</span>
			</label>
		</div>
		<p v-if="hint" class="ed-hint">{{ hint }}</p>
		<p v-if="error" class="ed-error" role="alert">{{ error }}</p>
	</fieldset>
	<StudioField v-else :id="id" type="select" :label="label" :hint="hint" :error="error" :options="list" :model-value="modelValue ?? ''" @update:model-value="pick" />
</template>

<style scoped>
.ed-choice { min-width: 0; margin: 0; padding: 0; border: 0; }
.ed-choice__row { display: flex; padding: 3px; border-radius: 9px; background: var(--stu-info-bg); }
label { position: relative; flex: 1; display: grid; place-items: center; min-height: 32px; padding: 0 8px; border-radius: 7px; font: 500 13px/1.2 var(--stu-font-ui); color: var(--stu-text-2); text-align: center; cursor: pointer; }
label.is-on { background: #fff; color: var(--stu-navy); font-weight: 600; box-shadow: var(--stu-shadow-sm); }
input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
label:focus-within { box-shadow: var(--stu-focus); }
</style>
