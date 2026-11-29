<script setup>
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
</script>

<template>
	<StudioCard>
		<StudioEmptyState icon="CircleAlert" tone="lock" title="We couldn't find that page">
			<p>The address may be mistyped, or this part of Studio may have moved.</p>
			<template #actions>
				<StudioButton to="/" variant="primary" icon="LayoutDashboard">Go to overview</StudioButton>
			</template>
		</StudioEmptyState>
	</StudioCard>
</template>
