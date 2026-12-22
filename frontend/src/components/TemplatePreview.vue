<script setup>
/* A template's real pages, before anything is installed: page picker, three screen widths, and the links and
   animations of the template itself. The picker follows when someone uses a link inside the preview. */
import { computed, ref } from "vue";
import { pageOf, previewUrl } from "@/lib/templatePreview";
import StudioButton from "./StudioButton.vue";
import StudioDialog from "./StudioDialog.vue";
import StudioIcon from "./StudioIcon.vue";

const props = defineProps({ template: { type: Object, required: true } });
const emit = defineEmits(["close", "review"]);

const SIZES = [
	{ key: "desktop", label: "Desktop", width: null },
	{ key: "tablet", label: "Tablet", width: 768 },
	{ key: "phone", label: "Phone", width: 390 },
];
const size = ref(SIZES[0]);
const frame = ref(null);
const page = ref("home");
const src = ref(previewUrl(props.template.id));
const loading = ref(true);
const strayed = ref(false);
const pages = computed(() => (props.template.pages || []).map((p) => ({ key: p.key, title: p.title || p.key })));
const newTab = computed(() => previewUrl(props.template.id, page.value));

function show(key) {
	page.value = key;
	loading.value = true;
	strayed.value = false;
	const next = previewUrl(props.template.id, key);
	if (frame.value) frame.value.src = next;
	else src.value = next;
}
function onLoad() {
	loading.value = false;
	let current = null;
	try {
		current = pageOf(props.template.id, frame.value.contentWindow.location);
	} catch (e) {
		/* another website: not readable */
	}
	strayed.value = !current;
	if (current) page.value = current;
}
</script>

<template>
	<StudioDialog open :title="`Preview: ${template.name}`" subtitle="Sample content. Nothing is added to your site." width="min(1320px, calc(100vw - 32px))" @close="emit('close')">
		<div class="tv-bar">
			<label class="tv-page">
				<span>Page</span>
				<select :value="page" @change="show($event.target.value)">
					<option v-for="p in pages" :key="p.key" :value="p.key">{{ p.title }}</option>
				</select>
			</label>
			<div class="tv-sizes" role="group" aria-label="Screen size">
				<button v-for="s in SIZES" :key="s.key" type="button" :aria-pressed="size.key === s.key ? 'true' : 'false'" @click="size = s">{{ s.label }}</button>
			</div>
			<StudioButton size="sm" icon="ExternalLink" :href="newTab" target="_blank" rel="noopener">Open in a new tab</StudioButton>
		</div>
		<p v-if="strayed" class="tv-note" role="status">
			<StudioIcon name="Info" :size="15" />This link leads outside the template.
			<button type="button" @click="show(page)">Back to the template</button>
		</p>
		<div class="tv-stage" :aria-busy="loading ? 'true' : 'false'">
			<iframe
				ref="frame"
				:src="src"
				:title="`${template.name}, live preview`"
				:style="{ width: size.width ? `${size.width}px` : '100%' }"
				sandbox="allow-scripts allow-same-origin allow-popups"
				@load="onLoad"
			></iframe>
		</div>
		<template #footer>
			<StudioButton @click="emit('close')">Close</StudioButton>
			<StudioButton variant="primary" icon="PanelsTopLeft" @click="emit('review')">Review template</StudioButton>
		</template>
	</StudioDialog>
</template>

<style scoped>
.tv-bar {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 10px 16px;
	margin-bottom: 12px;
}
.tv-page {
	display: flex;
	align-items: center;
	gap: 8px;
	font-size: 14px;
	font-weight: 600;
}
.tv-page select {
	min-height: 36px;
	padding: 4px 10px;
	border: 1px solid var(--stu-border);
	border-radius: 9px;
	background: #fff;
	color: var(--stu-navy);
	font: inherit;
	font-weight: 500;
}
.tv-sizes {
	display: inline-flex;
	margin-right: auto;
	border: 1px solid var(--stu-border);
	border-radius: 9px;
	overflow: hidden;
}
.tv-sizes button {
	min-height: 36px;
	padding: 4px 14px;
	border: 0;
	background: #fff;
	color: var(--stu-navy);
	font: 600 13px/1.4 var(--stu-font-ui);
	cursor: pointer;
}
.tv-sizes button + button {
	border-left: 1px solid var(--stu-border);
}
.tv-sizes button[aria-pressed="true"] {
	background: var(--stu-navy);
	color: #fff;
}
.tv-stage {
	display: flex;
	justify-content: center;
	height: max(320px, calc(100vh - 330px));
	overflow: hidden;
	border: 1px solid var(--stu-border);
	border-radius: 12px;
	background: #e8ecf2;
}
.tv-stage iframe {
	max-width: 100%;
	height: 100%;
	border: 0;
	background: #fff;
}
.tv-note {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 6px;
	margin: 0 0 10px;
	font-size: 13.5px;
	color: var(--stu-text-2);
}
.tv-note button {
	padding: 0;
	border: 0;
	background: none;
	color: var(--stu-action);
	font: inherit;
	font-weight: 600;
	cursor: pointer;
}
@media (max-width: 640px) {
	/* the screen is the size: use all of it */
	.tv-sizes {
		display: none;
	}
	.tv-page {
		margin-right: auto;
	}
	.tv-stage {
		margin: 0 -22px;
		border-width: 1px 0;
		border-radius: 0;
	}
	.tv-stage iframe {
		width: 100% !important;
	}
}
</style>
