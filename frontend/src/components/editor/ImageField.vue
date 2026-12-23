<script setup>
import { computed, inject, ref, watch } from "vue";
import { call } from "@/lib/api";
import StudioButton from "@/components/StudioButton.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ modelValue: { type: Object, default: null }, label: { type: String, required: true }, id: { type: String, required: true }, required: Boolean, error: { type: String, default: null }, errorAt: { type: Function, required: true } });
const emit = defineEmits(["update:modelValue"]);
const { pickImage, assetCache } = inject("pageEditor");
const value = computed(() => props.modelValue || {});
const asset = ref(null);
const missing = ref(false);

watch(
	() => value.value.asset,
	async (name) => {
		asset.value = name ? assetCache.get(name) || null : null;
		missing.value = false;
		if (!name || asset.value) return;
		try {
			const a = await call("abenext_studio.api.media.get_asset", { name });
			assetCache.set(name, a);
			if (value.value.asset === name) asset.value = a;
		} catch (e) {
			missing.value = true;
		}
	},
	{ immediate: true }
);
const thumb = computed(() => (asset.value ? asset.value.thumb : value.value.src || null));
const title = computed(() => (asset.value ? asset.value.title : missing.value ? "This image is no longer in the media library" : value.value.src ? "Sample image" : "No image"));

function choose() {
	pickImage((a) => {
		assetCache.set(a.name, a);
		emit("update:modelValue", { asset: a.name });
	});
}
function set(key, v) {
	const next = { ...value.value };
	if (v === "" || v === false) delete next[key];
	else next[key] = v;
	emit("update:modelValue", next);
}
</script>

<template>
	<fieldset class="ed-group">
		<legend class="ed-label">{{ label }}</legend>
		<div class="ed-image">
			<img v-if="thumb" :src="thumb" alt="" />
			<span v-else class="ed-image__none"><StudioIcon name="Image" :size="24" /></span>
		</div>
		<p class="ed-hint">{{ title }}</p>
		<div class="ed-row">
			<StudioButton :id="id" size="sm" icon="Image" @click="choose">{{ value.asset || value.src ? "Replace" : "Choose image" }}</StudioButton>
			<StudioButton v-if="(value.asset || value.src) && !required" size="sm" variant="ghost" @click="emit('update:modelValue', undefined)">Remove</StudioButton>
		</div>
		<p v-if="error || errorAt('asset') || errorAt('src')" class="ed-error" role="alert">{{ error || errorAt("asset") || errorAt("src") }}</p>
		<template v-if="value.asset || value.src">
			<StudioField label="Only decoration" type="toggle" :model-value="!!value.decorative" hint="Screen readers skip a decorative image." @update:model-value="(v) => set('decorative', v)" />
			<StudioField v-if="!value.decorative" label="Description" type="textarea" :maxlength="250" :model-value="value.alt || ''" :placeholder="asset && asset.alt ? asset.alt : null" :error="errorAt('alt')"
				:hint="asset && asset.alt ? 'Leave empty to use the media library’s description.' : 'Say what the image shows, for people who can’t see it.'" @update:model-value="(v) => set('alt', v)" />
		</template>
	</fieldset>
</template>

<style scoped>
.ed-image { overflow: hidden; border: 1px solid var(--stu-border); border-radius: 10px; background: var(--stu-frost); }
.ed-image img { display: block; width: 100%; max-height: 170px; object-fit: contain; }
.ed-image__none { display: grid; place-items: center; height: 96px; color: var(--stu-text-3); }
</style>
