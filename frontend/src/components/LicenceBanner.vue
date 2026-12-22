<script setup>
import { computed, onMounted } from "vue";
import { useRoute } from "vue-router";
import { call } from "@/lib/api";
import { boot, can } from "@/lib/boot";
import { banner } from "@/lib/licence";
import StudioButton from "./StudioButton.vue";
import StudioIcon from "./StudioIcon.vue";

const route = useRoute();
const info = computed(() => (route.name === "licence" ? null : banner(boot.licence, can("administer"))));

// Sites without a running scheduler renew their entitlement when someone opens Studio.
onMounted(async () => {
	if (!boot.licence || !boot.licence.needs_refresh) return;
	try {
		boot.licence = await call("abenext_studio.api.licence.refresh_if_due", {}, { http: "POST" });
	} catch (e) {
		/* the stored entitlement still applies */
	}
});
</script>

<template>
	<div v-if="info" class="lb" :class="`is-${info.tone}`" role="status">
		<StudioIcon :name="info.tone === 'info' ? 'KeyRound' : 'TriangleAlert'" :size="18" />
		<p><b>{{ info.title }}</b> {{ info.text }}</p>
		<StudioButton v-if="info.action" size="sm" to="/licence">{{ info.action }}</StudioButton>
	</div>
</template>

<style scoped>
.lb {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 10px 14px;
	padding: 12px 32px;
	font-size: 14px;
	line-height: 1.5;
	border-bottom: 1px solid var(--stu-border);
}
.lb p {
	flex: 1 1 260px;
	color: var(--stu-navy);
}
.lb :deep(svg) {
	flex: none;
}
.lb.is-warning {
	background: var(--stu-warning-bg);
	color: var(--stu-warning);
}
.lb.is-error {
	background: var(--stu-error-bg);
	color: var(--stu-error);
}
.lb.is-info {
	background: var(--stu-tint);
	color: var(--stu-action);
}
@media (max-width: 900px) {
	.lb {
		padding: 12px 16px;
	}
}
</style>
