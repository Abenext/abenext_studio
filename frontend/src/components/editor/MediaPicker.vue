<script setup>
// Choose an image from the media library, or upload one and use it straight away.
import { ref, watch } from "vue";
import { call } from "@/lib/api";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ open: Boolean });
const emit = defineEmits(["close", "pick"]);
const assets = ref([]);
const canUpload = ref(false);
const search = ref("");
const loading = ref(false);
const uploading = ref(false);
const error = ref("");
const input = ref(null);
let seq = 0;

async function load() {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const r = await call("abenext_studio.api.media.list_assets", { status: "active", search: search.value });
		if (mine !== seq) return;
		assets.value = r.assets;
		canUpload.value = r.can_upload;
	} catch (e) {
		error.value = e.message;
	} finally {
		if (mine === seq) loading.value = false;
	}
}
watch(
	() => props.open,
	(open) => {
		if (!open) return;
		search.value = "";
		load();
	}
);
async function upload(e) {
	const file = e.target.files[0];
	e.target.value = "";
	if (!file) return;
	uploading.value = true;
	error.value = "";
	try {
		const body = new FormData();
		body.append("file", file);
		const r = await call("abenext_studio.api.media.upload", body, { http: "POST" });
		if (r.created.length) emit("pick", r.created[0]);
		else error.value = r.failed.length ? r.failed[0].message : "The image couldn't be uploaded.";
	} catch (err) {
		error.value = err.message;
	} finally {
		uploading.value = false;
	}
}
</script>

<template>
	<StudioDialog :open="open" title="Choose an image" subtitle="From the media library" width="780px" @close="emit('close')">
		<div class="mp-bar">
			<input v-model="search" type="search" class="ed-input" placeholder="Search by name or description" aria-label="Search images" @input="load" />
			<StudioButton v-if="canUpload" icon="Upload" :disabled="uploading" @click="input.click()">{{ uploading ? "Uploading…" : "Upload" }}</StudioButton>
			<input ref="input" type="file" accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml,.svg" hidden @change="upload" />
		</div>
		<p v-if="error" class="ed-error" role="alert"><StudioIcon name="CircleAlert" :size="15" /> {{ error }}</p>
		<p v-else-if="!loading && !assets.length" class="mp-empty">{{ search ? "No image matches that search." : "The media library is empty. Upload the first image." }}</p>
		<ul class="mp-grid" :aria-busy="loading ? 'true' : undefined">
			<li v-for="a in assets" :key="a.name">
				<button type="button" @click="emit('pick', a)">
					<img :src="a.thumb" alt="" loading="lazy" />
					<span>{{ a.title }}</span>
					<small>{{ a.vector ? "SVG" : `${a.width} × ${a.height}` }}</small>
				</button>
			</li>
		</ul>
	</StudioDialog>
</template>

<style scoped>
.mp-bar { display: flex; gap: 10px; margin-bottom: 14px; }
.mp-bar .ed-input { flex: 1; }
.mp-empty { padding: 36px; text-align: center; color: var(--stu-text-2); }
.mp-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; margin: 0; padding: 0; list-style: none; }
.mp-grid button { display: grid; gap: 3px; width: 100%; padding: 6px 6px 10px; border: 1px solid var(--stu-border); border-radius: 11px; background: #fff; text-align: left; cursor: pointer; }
.mp-grid button:hover { border-color: var(--stu-action); }
.mp-grid img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: 7px; background: var(--stu-frost); }
.mp-grid span { overflow: hidden; padding: 4px 4px 0; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; font-size: 13px; }
.mp-grid small { padding: 0 4px; color: var(--stu-text-2); }
</style>
