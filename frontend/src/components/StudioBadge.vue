<script setup>
defineProps({
	tone: { type: String, default: "neutral" }, // neutral | success | warning | error | brand | info
	dot: { type: Boolean, default: false },
});
</script>

<template>
	<span class="stu-badge" :class="`stu-badge--${tone}`"><i v-if="dot" class="stu-badge__dot" aria-hidden="true"></i><slot /></span>
</template>

<style scoped>
.stu-badge {
	display: inline-flex;
	align-items: center;
	gap: 6px;
	height: 24px;
	padding: 0 9px;
	border-radius: 6px;
	font: 600 12px/1 var(--stu-font-ui);
	white-space: nowrap;
}
.stu-badge__dot {
	width: 6px;
	height: 6px;
	border-radius: 50%;
	background: currentColor;
}
.stu-badge--neutral {
	background: var(--stu-frost);
	color: var(--stu-text-2);
	border: 1px solid var(--stu-border);
}
.stu-badge--success {
	background: var(--stu-success-bg);
	color: var(--stu-success);
}
.stu-badge--warning {
	background: var(--stu-warning-bg);
	color: var(--stu-warning);
}
.stu-badge--error {
	background: var(--stu-error-bg);
	color: var(--stu-error);
}
.stu-badge--brand {
	background: var(--stu-tint);
	color: var(--stu-action);
}
.stu-badge--info {
	background: var(--stu-info-bg);
	color: var(--stu-info);
}
</style>
