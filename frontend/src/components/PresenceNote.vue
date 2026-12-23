<script setup>
// Says who else is editing the same thing, and offers a newer version once someone has saved one.
import { computed, ref, watch } from "vue";
import { describe, usePresence } from "@/lib/presence";
import "@/styles/editor.css";
import StudioButton from "@/components/StudioButton.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({
	place: { type: String, default: null },
	what: { type: String, required: true },
	rev: { type: Number, default: 0 }, // the version on screen
	busy: Boolean, // saving right now
	dirty: Boolean,
});
const emit = defineEmits(["reload"]);
const newer = ref(null);
const { people } = usePresence(
	() => ({ place: props.place }),
	(r, place) => {
		if (place === props.place && !props.busy) newer.value = r.rev > props.rev ? r : null;
	}
);
watch(() => [props.place, props.rev], () => (newer.value = null));
const text = computed(() => describe(people.value, { what: props.what }));
</script>

<template>
	<div aria-live="polite">
		<p v-if="newer" class="ed-note"><StudioIcon name="RefreshCw" :size="16" /><span>{{ newer.by_me ? "You" : newer.by }} saved a newer version of {{ what }}{{ newer.by_me ? " somewhere else" : "" }}. {{ dirty ? "Opening it replaces your unsaved changes." : "Open it before you change anything." }} <StudioButton size="sm" @click="emit('reload')">Open the newer version</StudioButton></span></p>
		<p v-if="text" class="ed-note"><StudioIcon name="Users" :size="16" /><span>{{ text }}</span></p>
	</div>
</template>
