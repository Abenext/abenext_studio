<script setup>
defineProps({
	title: { type: String, default: null },
	subtitle: { type: String, default: null },
	padded: { type: Boolean, default: true },
	tag: { type: String, default: "section" },
});
</script>

<template>
	<component :is="tag" class="stu-card" :class="{ 'stu-card--flush': !padded }">
		<header v-if="title || $slots.actions" class="stu-card__head">
			<div>
				<h2 v-if="title" class="stu-card__title">{{ title }}</h2>
				<p v-if="subtitle" class="stu-card__sub">{{ subtitle }}</p>
			</div>
			<div v-if="$slots.actions" class="stu-card__actions"><slot name="actions" /></div>
		</header>
		<slot />
	</component>
</template>

<style scoped>
.stu-card {
	background: var(--stu-canvas);
	border: 1px solid var(--stu-border);
	border-radius: var(--stu-radius-card);
	padding: 22px 24px;
	box-shadow: var(--stu-shadow-sm);
	min-width: 0;
}
.stu-card--flush {
	padding: 0;
	overflow: hidden;
}
.stu-card__head {
	display: flex;
	align-items: flex-start;
	justify-content: space-between;
	gap: 16px;
	margin-bottom: 16px;
}
.stu-card--flush .stu-card__head {
	padding: 22px 24px 0;
}
.stu-card__title {
	font-size: var(--stu-text-lg);
	font-weight: 700;
}
.stu-card__sub {
	margin-top: 4px;
	color: var(--stu-text-2);
	font-size: var(--stu-text-sm);
}
.stu-card__actions {
	flex: none;
}
</style>
