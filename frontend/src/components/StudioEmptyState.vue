<script setup>
import StudioIcon from "./StudioIcon.vue";

defineProps({
	icon: { type: String, default: "Sparkles" },
	title: { type: String, required: true },
	tone: { type: String, default: "brand" }, // brand | lock
});
</script>

<template>
	<div class="stu-empty" :class="`stu-empty--${tone}`">
		<span class="stu-empty__icon"><StudioIcon :name="icon" :size="26" /></span>
		<h2 class="stu-empty__title">{{ title }}</h2>
		<div class="stu-empty__body"><slot /></div>
		<div v-if="$slots.actions" class="stu-empty__actions"><slot name="actions" /></div>
	</div>
</template>

<style scoped>
.stu-empty {
	display: flex;
	flex-direction: column;
	align-items: center;
	text-align: center;
	padding: 56px 24px 52px;
	max-width: 560px;
	margin: 0 auto;
}
.stu-empty__icon {
	width: 60px;
	height: 60px;
	display: grid;
	place-items: center;
	border-radius: 18px;
	background: var(--stu-tint);
	color: var(--stu-action);
	margin-bottom: 18px;
	box-shadow: inset 0 0 0 1px var(--stu-tint-strong);
}
.stu-empty--lock .stu-empty__icon {
	background: var(--stu-frost);
	color: var(--stu-text-2);
	box-shadow: inset 0 0 0 1px var(--stu-border);
}
.stu-empty__title {
	font-size: 22px;
	font-weight: 800;
}
.stu-empty__body {
	margin-top: 10px;
	color: var(--stu-text-2);
	font-size: 15px;
	line-height: 1.6;
}
.stu-empty__actions {
	margin-top: 22px;
	display: flex;
	gap: 10px;
	flex-wrap: wrap;
	justify-content: center;
}
</style>
