<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import { AREAS } from "@/lib/areas";
import { can } from "@/lib/boot";
import { findNavItem } from "@/lib/nav";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const route = useRoute();
const item = computed(() => findNavItem(route.meta.area));
const area = computed(() => AREAS[route.meta.area]);
const allowed = computed(() => !item.value.capability || can(item.value.capability));

const ROLE_FOR = {
	edit_content: "Content Editor or Website Designer",
	design: "Website Designer",
	publish: "Website Publisher",
	manage_media: "Media Manager",
	manage_templates: "Website Designer",
	manage_integrations: "Studio Administrator",
};
</script>

<template>
	<div>
		<header class="area-head">
			<p class="stu-eyebrow">{{ route.meta.group }}</p>
			<div class="area-head__row">
				<h1>{{ area.title }}</h1>
				<StudioBadge v-if="allowed" tone="neutral" dot>Not available yet</StudioBadge>
				<StudioBadge v-else tone="neutral"><StudioIcon name="Lock" :size="13" />No access</StudioBadge>
			</div>
			<p class="area-lead">{{ area.lead }}</p>
		</header>

		<StudioCard class="area-card">
			<StudioEmptyState v-if="!allowed" icon="Lock" tone="lock" title="You don't have access to this area">
				<p>
					{{ area.title }} needs the <b>{{ ROLE_FOR[item.capability] }}</b> role. Ask your Studio Administrator if you need
					it.
				</p>
				<template #actions>
					<StudioButton to="/access" icon="ShieldCheck">See your access</StudioButton>
				</template>
			</StudioEmptyState>
			<StudioEmptyState v-else :icon="item.icon" :title="`${area.title} is on its way`">
				<p>This part of Studio is still being built. When it's ready you'll be able to:</p>
				<ul class="area-points">
					<li v-for="p in area.points" :key="p"><StudioIcon name="Check" :size="15" :stroke-width="2.4" />{{ p }}</li>
				</ul>
				<p class="area-plan">Planned for <span class="stu-mono">{{ item.milestone }}</span></p>
				<template #actions>
					<StudioButton to="/" icon="LayoutDashboard">Back to overview</StudioButton>
				</template>
			</StudioEmptyState>
		</StudioCard>
	</div>
</template>

<style scoped>
.area-head__row {
	margin-top: 12px;
	display: flex;
	align-items: center;
	gap: 14px;
	flex-wrap: wrap;
}
.area-head h1 {
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.area-lead {
	margin-top: 8px;
	font-size: 16px;
	color: var(--stu-text-2);
	max-width: 640px;
}
.area-card {
	margin-top: 28px;
}
.area-points {
	list-style: none;
	margin: 16px auto 0;
	padding: 0;
	display: inline-flex;
	flex-direction: column;
	gap: 9px;
	text-align: left;
}
.area-points li {
	display: flex;
	gap: 10px;
	align-items: flex-start;
	color: var(--stu-navy);
	font-size: 14.5px;
}
.area-points :deep(svg) {
	flex: none;
	margin-top: 3px;
	color: var(--stu-success);
}
.area-plan {
	margin-top: 18px;
	font-size: 13px;
}
</style>
