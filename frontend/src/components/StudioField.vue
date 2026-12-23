<script setup>
// Labelled form control with hint, character counter, lock note and an error announced to screen readers.
import { computed } from "vue";
import StudioIcon from "./StudioIcon.vue";

const props = defineProps({
	modelValue: { type: [String, Number, Boolean], default: "" },
	label: { type: String, required: true },
	type: { type: String, default: "text" }, // text | textarea | select | toggle
	options: { type: Array, default: () => [] }, // [{value, label}]
	hint: { type: String, default: null },
	error: { type: String, default: null },
	success: { type: String, default: null },
	maxlength: { type: Number, default: null },
	recommended: { type: Number, default: null },
	disabled: { type: Boolean, default: false },
	lockedReason: { type: String, default: null },
	mono: { type: Boolean, default: false },
	required: { type: Boolean, default: false },
	placeholder: { type: String, default: null },
	min: { type: Number, default: null },
	max: { type: Number, default: null },
	step: { type: Number, default: null },
	id: { type: String, default: () => `stu-f-${Math.random().toString(36).slice(2, 8)}` },
});
const emit = defineEmits(["update:modelValue", "input"]);

const length = computed(() => String(props.modelValue || "").length);
const describedBy = computed(() =>
	[props.hint && `${props.id}-hint`, (props.error || props.success) && `${props.id}-msg`, props.lockedReason && `${props.id}-lock`]
		.filter(Boolean)
		.join(" ") || undefined
);
function update(v) {
	emit("update:modelValue", v);
	emit("input", v);
}
</script>

<template>
	<div class="stu-field" :class="{ 'has-error': error, 'is-disabled': disabled || lockedReason }">
		<div class="stu-field__top">
			<label :for="id">{{ label }}<span v-if="required" class="stu-field__req" aria-hidden="true"> *</span></label>
			<span
				v-if="recommended && type !== 'toggle'"
				class="stu-field__count"
				:class="{ 'is-over': length > recommended }"
				aria-hidden="true"
				>{{ length }}/{{ recommended }}</span
			>
		</div>
		<textarea
			v-if="type === 'textarea'"
			:id="id"
			class="stu-field__control"
			:class="{ 'stu-mono': mono }"
			rows="3"
			dir="auto"
			:value="modelValue"
			:maxlength="maxlength || undefined"
			:disabled="disabled || !!lockedReason"
			:aria-invalid="error ? 'true' : undefined"
			:aria-describedby="describedBy"
			:placeholder="placeholder || undefined"
			@input="update($event.target.value)"
		></textarea>
		<select
			v-else-if="type === 'select'"
			:id="id"
			class="stu-field__control"
			:value="modelValue"
			:disabled="disabled || !!lockedReason"
			:aria-describedby="describedBy"
			@change="update($event.target.value)"
		>
			<option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option>
		</select>
		<label v-else-if="type === 'toggle'" class="stu-toggle">
			<input
				:id="id"
				type="checkbox"
				:checked="!!modelValue"
				:disabled="disabled || !!lockedReason"
				:aria-describedby="describedBy"
				@change="update($event.target.checked)"
			/>
			<span class="stu-toggle__track" aria-hidden="true"><i></i></span>
			<span class="stu-toggle__text">{{ modelValue ? "On" : "Off" }}</span>
		</label>
		<input
			v-else
			:id="id"
			class="stu-field__control"
			:class="{ 'stu-mono': mono }"
			:type="type"
			:dir="type === 'text' ? 'auto' : undefined"
			:value="modelValue"
			:maxlength="maxlength || undefined"
			:disabled="disabled || !!lockedReason"
			:aria-invalid="error ? 'true' : undefined"
			:aria-describedby="describedBy"
			:required="required || undefined"
			:placeholder="placeholder || undefined"
			:min="min ?? undefined"
			:max="max ?? undefined"
			:step="step ?? undefined"
			autocomplete="off"
			@input="update($event.target.value)"
		/>
		<p v-if="hint" :id="`${id}-hint`" class="stu-field__hint">{{ hint }}</p>
		<p v-if="lockedReason" :id="`${id}-lock`" class="stu-field__lock"><StudioIcon name="Lock" :size="13" />{{ lockedReason }}</p>
		<p v-if="error" :id="`${id}-msg`" class="stu-field__error" role="alert"><StudioIcon name="CircleAlert" :size="14" />{{ error }}</p>
		<p v-else-if="success" :id="`${id}-msg`" class="stu-field__ok"><StudioIcon name="Check" :size="14" />{{ success }}</p>
	</div>
</template>

<style scoped>
.stu-field + .stu-field {
	margin-top: 16px;
}
.stu-field__top {
	display: flex;
	justify-content: space-between;
	align-items: baseline;
	margin-bottom: 6px;
}
.stu-field__top label {
	font: 600 13px/1.3 var(--stu-font-ui);
	color: var(--stu-navy);
}
.stu-field__req {
	color: var(--stu-action);
}
.stu-field__count {
	font: 500 12px/1 var(--stu-font-mono);
	color: var(--stu-text-2);
}
.stu-field__count.is-over {
	color: var(--stu-warning);
}
.stu-field__control {
	width: 100%;
	min-height: 40px;
	padding: 9px 12px;
	border: 1px solid var(--stu-border-strong);
	border-radius: var(--stu-radius-control);
	background: var(--stu-canvas);
	color: var(--stu-navy);
	font: 400 14px/1.45 var(--stu-font-ui);
	transition:
		border-color var(--stu-fast) ease,
		box-shadow var(--stu-fast) ease;
}
.stu-field__control:hover:not(:disabled) {
	border-color: #94a3b8;
}
.stu-field__control:focus {
	outline: none;
	border-color: var(--stu-brand);
	box-shadow: 0 0 0 3px rgba(242, 17, 92, 0.16);
}
.stu-field__control:disabled {
	background: var(--stu-frost);
	color: #4b5a70;
	cursor: not-allowed;
}
textarea.stu-field__control {
	resize: vertical;
}
.has-error .stu-field__control {
	border-color: var(--stu-error);
}
.stu-field__hint,
.stu-field__lock,
.stu-field__error,
.stu-field__ok {
	margin-top: 6px;
	font-size: 12.5px;
	line-height: 1.45;
	display: flex;
	gap: 6px;
	align-items: flex-start;
}
.stu-field__hint,
.stu-field__lock {
	color: var(--stu-text-2);
}
.stu-field__error {
	color: var(--stu-error);
}
.stu-field__ok {
	color: var(--stu-success);
}
.stu-field__lock :deep(svg),
.stu-field__error :deep(svg),
.stu-field__ok :deep(svg) {
	flex: none;
	margin-top: 2px;
}
.stu-toggle {
	display: inline-flex;
	align-items: center;
	gap: 10px;
	cursor: pointer;
}
.stu-toggle input {
	position: absolute;
	opacity: 0;
	width: 1px;
	height: 1px;
}
.stu-toggle__track {
	width: 38px;
	height: 22px;
	border-radius: 999px;
	background: #cbd5e1;
	position: relative;
	transition: background var(--stu-fast) ease;
}
.stu-toggle__track i {
	position: absolute;
	top: 3px;
	left: 3px;
	width: 16px;
	height: 16px;
	border-radius: 50%;
	background: #fff;
	box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
	transition: transform var(--stu-fast) var(--stu-ease);
}
.stu-toggle input:checked + .stu-toggle__track {
	background: var(--stu-action);
}
.stu-toggle input:checked + .stu-toggle__track i {
	transform: translateX(16px);
}
.stu-toggle input:focus-visible + .stu-toggle__track {
	box-shadow: var(--stu-focus);
}
.stu-toggle__text {
	font-size: 13px;
	color: var(--stu-text-2);
}
</style>
