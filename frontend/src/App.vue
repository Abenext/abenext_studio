<script setup>
import { useRoute } from "vue-router";
import AppShell from "./components/AppShell.vue";
const route = useRoute();
</script>

<template>
	<router-view v-if="route.meta.full" v-slot="{ Component }">
		<component :is="Component" :key="route.path" />
	</router-view>
	<AppShell v-else-if="route.matched.length" />
</template>
