<script setup>
// "Visual editor" in the menu: continue with the last page, or start with the home page.
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { lastPage } from "@/lib/editor/lastPage";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";

const router = useRouter();
const error = ref("");
const none = ref(!boot.website.exists);
async function go() {
	error.value = "";
	try {
		const pages = await call("abenext_studio.api.pages.list_pages");
		const page = pages.find((p) => p.name === lastPage()) || pages[0]; // the home page comes first
		if (page) router.replace(`/editor/${encodeURIComponent(page.name)}`);
		else none.value = true;
	} catch (e) {
		error.value = e.message;
	}
}
onMounted(() => none.value || go());
</script>

<template>
	<StudioCard>
		<StudioEmptyState v-if="none" icon="PanelsTopLeft" title="There is no page to edit yet">
			Create a website from a template first, then edit its pages here.
			<template #actions><StudioButton to="/templates" variant="primary" icon="LayoutGrid">Explore templates</StudioButton></template>
		</StudioEmptyState>
		<StudioEmptyState v-else-if="error" icon="CircleAlert" title="The editor couldn't open">
			{{ error }}
			<template #actions><StudioButton @click="go">Try again</StudioButton></template>
		</StudioEmptyState>
		<span v-else class="stu-skeleton" style="display: block; height: 220px; border-radius: 14px" aria-busy="true"></span>
	</StudioCard>
</template>
