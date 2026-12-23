<script setup>
import { computed } from "vue";
import StudioIcon from "./StudioIcon.vue";

const props = defineProps({
	variant: { type: String, default: "secondary" }, // primary | secondary | ghost
	to: { type: [String, Object], default: null },
	href: { type: String, default: null },
	icon: { type: String, default: null },
	iconRight: { type: String, default: null },
	disabled: { type: Boolean, default: false },
	size: { type: String, default: "md" }, // sm | md
	type: { type: String, default: "button" },
});

const tag = computed(() => (props.disabled ? "button" : props.to ? "router-link" : props.href ? "a" : "button"));
// Only the one that applies: an empty href on a router link would remove the address the link works out itself.
const address = computed(() => (tag.value === "router-link" ? { to: props.to } : tag.value === "a" ? { href: props.href } : {}));
</script>

<template>
	<component
		:is="tag"
		v-bind="address"
		:type="tag === 'button' ? type : undefined"
		:disabled="tag === 'button' ? disabled : undefined"
		:aria-disabled="disabled ? 'true' : undefined"
		:class="['stu-btn', `stu-btn--${variant}`, `stu-btn--${size}`]"
	>
		<StudioIcon v-if="icon" :name="icon" :size="size === 'sm' ? 15 : 17" />
		<span><slot /></span>
		<StudioIcon v-if="iconRight" :name="iconRight" :size="size === 'sm' ? 15 : 17" />
	</component>
</template>

<style scoped>
.stu-btn {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	gap: 8px;
	height: 40px;
	padding: 0 16px;
	border-radius: var(--stu-radius-control);
	border: 1px solid transparent;
	font: 600 14px/1 var(--stu-font-ui);
	text-decoration: none;
	cursor: pointer;
	white-space: nowrap;
	transition:
		background var(--stu-fast) ease,
		border-color var(--stu-fast) ease,
		color var(--stu-fast) ease,
		box-shadow var(--stu-fast) ease;
}
.stu-btn--sm {
	height: 32px;
	padding: 0 12px;
	font-size: 13px;
	gap: 6px;
}
.stu-btn--primary {
	background: var(--stu-action);
	color: #fff;
	box-shadow: 0 8px 18px -12px rgba(194, 13, 73, 0.9);
}
.stu-btn--primary:hover {
	background: var(--stu-action-hover);
}
.stu-btn--secondary {
	background: var(--stu-canvas);
	color: var(--stu-navy);
	border-color: var(--stu-border);
}
.stu-btn--secondary:hover {
	border-color: var(--stu-border-strong);
	background: #fbfcfd;
}
.stu-btn--ghost {
	background: transparent;
	color: var(--stu-navy);
}
.stu-btn--ghost:hover {
	background: var(--stu-frost);
}
.stu-btn[disabled],
.stu-btn[aria-disabled="true"] {
	cursor: not-allowed;
	background: #eef1f5;
	color: #66758c;
	border-color: var(--stu-border);
	box-shadow: none;
}
</style>
