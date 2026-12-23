<script setup>
import StudioButton from "@/components/StudioButton.vue";
import StudioIcon from "@/components/StudioIcon.vue";
defineProps({ label: { type: String, required: true }, hint: { type: String, default: null }, image: { type: Object, default: null }, dark: Boolean, square: Boolean, disabled: Boolean });
const emit = defineEmits(["choose", "remove"]);
</script>

<template>
	<div class="bi">
		<span class="bi-label">{{ label }}</span>
		<div class="bi-box" :class="{ 'is-dark': dark, 'is-square': square }">
			<img v-if="image" :src="image.thumb" :alt="image.alt || image.title" />
			<StudioIcon v-else name="Image" :size="22" />
		</div>
		<div class="bi-row">
			<StudioButton size="sm" :disabled="disabled" :aria-label="`${image ? 'Replace' : 'Choose'}: ${label}`" @click="emit('choose')">{{ image ? "Replace" : "Choose" }}</StudioButton>
			<StudioButton v-if="image && !disabled" size="sm" variant="ghost" :aria-label="`Remove: ${label}`" @click="emit('remove')">Remove</StudioButton>
		</div>
		<p v-if="hint" class="ed-hint">{{ hint }}</p>
	</div>
</template>

<style scoped>
.bi { display: grid; gap: 8px; align-content: start; min-width: 0; }
.bi-label { font: 600 13px/1.3 var(--stu-font-ui); }
.bi-box { display: grid; place-items: center; height: 96px; padding: 14px; border: 1px solid var(--stu-border); border-radius: 10px; background: #fff; color: var(--stu-text-3); }
.bi-box.is-dark { background: var(--stu-navy); }
.bi-box img { max-width: 100%; max-height: 66px; object-fit: contain; }
.bi-row { display: flex; flex-wrap: wrap; gap: 6px; }
</style>
