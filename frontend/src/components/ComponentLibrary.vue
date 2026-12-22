<script setup>
// "Add a section": the installed components, with real thumbnails rendered by the page engine.
import { computed, ref, watch } from "vue";
import { call } from "@/lib/api";
import StudioButton from "./StudioButton.vue";
import StudioDialog from "./StudioDialog.vue";
import StudioIcon from "./StudioIcon.vue";

const props = defineProps({
	open: { type: Boolean, default: false },
	pageTitle: { type: String, default: "" },
	busyId: { type: String, default: null },
	error: { type: String, default: "" },
});
const emit = defineEmits(["close", "add"]);

const library = ref(null);
const loadError = ref("");
const category = ref("all");

async function load() {
	loadError.value = "";
	try {
		library.value = await call("abenext_studio.api.components.list_components");
	} catch (e) {
		loadError.value = e.message;
	}
}
watch(
	() => props.open,
	(open) => {
		if (open && !library.value) load();
	},
	{ immediate: true }
);

const categories = computed(() => {
	if (!library.value) return [];
	const seen = new Map();
	for (const c of library.value.components) seen.set(c.category, c.category_label);
	return [{ key: "all", label: "All" }, ...[...seen].map(([key, label]) => ({ key, label }))];
});
const shown = computed(() =>
	!library.value ? [] : library.value.components.filter((c) => category.value === "all" || c.category === category.value)
);
</script>

<template>
	<StudioDialog
		variant="drawer-left"
		:open="open"
		title="Add a section"
		:subtitle="pageTitle ? `Curated blocks with responsive layouts and supported motion. Adding to “${pageTitle}”.` : 'Curated blocks with responsive layouts and supported motion.'"
		@close="emit('close')"
	>
		<p class="lib-eyebrow">Component library</p>
		<slot />
		<div v-if="loadError" class="lib-error" role="alert">
			<StudioIcon name="CircleAlert" :size="16" />{{ loadError }}
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>
		<template v-else-if="library">
			<div class="lib-filters" role="group" aria-label="Filter by category">
				<button
					v-for="c in categories"
					:key="c.key"
					type="button"
					class="lib-chip"
					:aria-pressed="category === c.key ? 'true' : 'false'"
					@click="category = c.key"
				>
					{{ c.label }}
				</button>
			</div>
			<p v-if="error" class="lib-error" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ error }}</p>
			<ul class="lib-grid" role="list">
				<li v-for="c in shown" :key="c.id" class="lib-card">
					<div class="lib-thumb">
						<img v-if="c.preview_url" :src="c.preview_url" alt="" loading="lazy" />
						<span v-else class="lib-thumb__none"><StudioIcon name="Layers" :size="22" /></span>
					</div>
					<div class="lib-meta">
						<div>
							<b>{{ c.name }}</b>
							<p>{{ c.description }}</p>
							<span class="lib-variants">{{ c.variants.length }} layout{{ c.variants.length === 1 ? "" : "s" }} · v{{ c.version }}</span>
						</div>
						<button
							type="button"
							class="lib-add"
							:aria-label="`Add ${c.name}`"
							:disabled="!!busyId"
							@click="emit('add', c.id)"
						>
							<StudioIcon :name="busyId === c.id ? 'History' : 'Plus'" :size="18" />
						</button>
					</div>
				</li>
			</ul>
		</template>
		<div v-else aria-busy="true" class="lib-grid">
			<span v-for="n in 4" :key="n" class="stu-skeleton" style="height: 220px; border-radius: 14px"></span>
		</div>
	</StudioDialog>
</template>

<style scoped>
.lib-eyebrow {
	margin: -4px 0 14px;
	font: 700 11.5px/1 var(--stu-font-ui);
	letter-spacing: 0.14em;
	text-transform: uppercase;
	color: var(--stu-action);
}
.lib-filters {
	display: flex;
	flex-wrap: wrap;
	gap: 6px;
	margin-bottom: 16px;
}
.lib-chip {
	border: 1px solid var(--stu-border);
	background: #fff;
	color: var(--stu-text-2);
	border-radius: 999px;
	padding: 6px 12px;
	font: 600 13px/1 var(--stu-font-ui);
	cursor: pointer;
}
.lib-chip:hover {
	color: var(--stu-navy);
	border-color: var(--stu-border-strong, #cbd5e1);
}
.lib-chip[aria-pressed="true"] {
	background: var(--stu-navy);
	border-color: var(--stu-navy);
	color: #fff;
}
.lib-grid {
	display: grid;
	grid-template-columns: repeat(2, minmax(0, 1fr));
	gap: 16px;
	list-style: none;
	margin: 0;
	padding: 0;
}
.lib-card {
	display: flex;
	flex-direction: column;
	border: 1px solid var(--stu-border);
	border-radius: 14px;
	background: #fff;
	overflow: hidden;
	transition: border-color var(--stu-fast) ease, box-shadow var(--stu-fast) ease;
}
.lib-card:hover,
.lib-card:focus-within {
	border-color: var(--stu-action);
	box-shadow: 0 10px 24px -18px rgba(0, 11, 32, 0.5);
}
.lib-thumb {
	margin: 10px 10px 0;
	aspect-ratio: 16 / 10;
	border-radius: 10px;
	overflow: hidden;
	background: #f1f4f8;
}
.lib-thumb img {
	width: 100%;
	height: 100%;
	object-fit: cover;
	object-position: top center;
}
.lib-thumb__none {
	display: grid;
	place-items: center;
	height: 100%;
	color: var(--stu-text-2);
}
.lib-meta {
	display: flex;
	gap: 10px;
	align-items: flex-start;
	justify-content: space-between;
	padding: 12px 14px 14px;
}
.lib-meta b {
	font: 700 15px/1.3 var(--stu-font-ui);
	color: var(--stu-navy);
}
.lib-meta p {
	margin-top: 4px;
	font-size: 12.5px;
	line-height: 1.45;
	color: var(--stu-text-2);
	display: -webkit-box;
	-webkit-line-clamp: 2;
	-webkit-box-orient: vertical;
	overflow: hidden;
}
.lib-variants {
	display: block;
	margin-top: 6px;
	font-size: 12px;
	color: var(--stu-text-2);
}
.lib-add {
	flex: none;
	display: grid;
	place-items: center;
	width: 34px;
	height: 34px;
	border-radius: 9px;
	border: 1px solid var(--stu-border);
	background: #fff;
	color: var(--stu-navy);
	cursor: pointer;
}
.lib-add:hover:not(:disabled) {
	background: var(--stu-action);
	border-color: var(--stu-action);
	color: #fff;
}
.lib-add:disabled {
	opacity: 0.5;
	cursor: progress;
}
.lib-error {
	display: flex;
	gap: 8px;
	align-items: center;
	margin-bottom: 14px;
	padding: 10px 12px;
	border-radius: 10px;
	background: var(--stu-error-bg);
	color: var(--stu-error);
	font-size: 13px;
}
@media (max-width: 520px) {
	.lib-grid {
		grid-template-columns: minmax(0, 1fr);
	}
}
</style>
