<script setup>
import { ref, watch } from "vue";
import { cleanHex } from "@/lib/branding";

const props = defineProps({ modelValue: { type: String, required: true }, label: { type: String, required: true }, hint: { type: String, default: null }, disabled: Boolean, small: Boolean });
const emit = defineEmits(["update:modelValue"]);
const id = `cf-${Math.random().toString(36).slice(2, 8)}`;
const text = ref(props.modelValue);
const wrong = ref(false);
watch(
	() => props.modelValue,
	(v) => {
		text.value = v;
		wrong.value = false;
	}
);
function typed() {
	const hex = cleanHex(text.value);
	wrong.value = !hex;
	if (hex && hex !== props.modelValue) emit("update:modelValue", hex);
}
</script>

<template>
	<div class="cf" :class="{ 'is-small': small }">
		<label :for="id">{{ label }}</label>
		<div class="cf-row" :class="{ 'is-wrong': wrong }">
			<input type="color" :value="cleanHex(modelValue) || '#000000'" :aria-label="`${label}: choose a colour`" :disabled="disabled" @input="emit('update:modelValue', $event.target.value)" />
			<input :id="id" v-model="text" type="text" maxlength="7" spellcheck="false" :disabled="disabled" :aria-invalid="wrong ? 'true' : undefined" :aria-describedby="hint || wrong ? `${id}-h` : undefined" @change="typed" @keydown.enter="typed" />
		</div>
		<p v-if="wrong || hint" :id="`${id}-h`" :class="wrong ? 'ed-error' : 'ed-hint'">{{ wrong ? "Enter a colour like #1d4ed8." : hint }}</p>
	</div>
</template>

<style scoped>
.cf { min-width: 0; }
label { display: block; margin-bottom: 6px; font: 600 13px/1.3 var(--stu-font-ui); }
.is-small label { font-weight: 500; font-size: 12.5px; color: var(--stu-text-2); }
.cf-row { display: flex; align-items: center; gap: 4px; padding: 4px; border: 1px solid var(--stu-border-strong); border-radius: var(--stu-radius-control); background: #fff; }
.cf-row:focus-within { border-color: var(--stu-brand); box-shadow: 0 0 0 3px rgba(242, 17, 92, 0.16); }
.cf-row.is-wrong { border-color: var(--stu-error); }
input[type="color"] { flex: none; width: 44px; height: 32px; padding: 0; border: 1px solid var(--stu-border); border-radius: 6px; background: none; cursor: pointer; }
input[type="color"]::-webkit-color-swatch-wrapper { padding: 0; }
input[type="color"]::-webkit-color-swatch { border: 0; border-radius: 5px; }
.is-small input[type="color"] { width: 32px; height: 26px; }
input[type="text"] { flex: 1; width: 100%; min-width: 0; border: 0; outline: none; background: none; font: 500 13px/1 var(--stu-font-mono); color: var(--stu-navy); }
.ed-hint, .ed-error { margin-top: 6px; }
</style>
