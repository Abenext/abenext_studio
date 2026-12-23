<script setup>
import { computed, inject, ref } from "vue";
import StudioButton from "@/components/StudioButton.vue";
import SiteIcon from "./SiteIcon.vue";

const props = defineProps({ modelValue: { type: String, default: "" }, label: { type: String, required: true }, id: { type: String, required: true }, required: Boolean });
const emit = defineEmits(["update:modelValue"]);
const { icons } = inject("pageEditor");
const open = ref(false);
const search = ref("");
const shown = computed(() => {
	const q = search.value.trim().toLowerCase().replace(/\s+/g, "-");
	return Object.keys(icons.value).filter((n) => !q || n.includes(q)).sort();
});
const nice = (n) => n.replace(/-/g, " ");
function choose(n) {
	emit("update:modelValue", n);
	open.value = false;
}
</script>

<template>
	<div class="ed-icon">
		<span class="ed-label" :id="`${id}-l`">{{ label }}</span>
		<div class="ed-icon__row">
			<span class="ed-icon__now"><SiteIcon v-if="modelValue" :name="modelValue" :size="20" /></span>
			<span class="ed-icon__name">{{ modelValue ? nice(modelValue) : "No icon" }}</span>
			<StudioButton :id="id" size="sm" :aria-expanded="open ? 'true' : 'false'" :aria-describedby="`${id}-l`" @click="open = !open">{{ open ? "Close" : modelValue ? "Change" : "Choose" }}</StudioButton>
			<StudioButton v-if="modelValue && !required" size="sm" variant="ghost" @click="choose('')">Remove</StudioButton>
		</div>
		<div v-if="open" class="ed-icon__pick">
			<input v-model="search" type="search" class="ed-input" placeholder="Search icons" :aria-label="`Search icons for ${label}`" />
			<div class="ed-icon__grid" role="group" :aria-label="`Icons for ${label}`">
				<button v-for="n in shown" :key="n" type="button" :title="nice(n)" :aria-label="nice(n)" :aria-pressed="n === modelValue ? 'true' : 'false'" @click="choose(n)">
					<SiteIcon :name="n" :size="20" />
				</button>
			</div>
			<p v-if="!shown.length" class="ed-hint">No icon has that name.</p>
		</div>
	</div>
</template>

<style scoped>
.ed-icon__row { display: flex; align-items: center; gap: 8px; }
.ed-icon__now { display: grid; place-items: center; width: 34px; height: 34px; flex: none; border: 1px solid var(--stu-border); border-radius: 8px; background: var(--stu-frost); }
.ed-icon__name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px; color: var(--stu-text-2); }
.ed-icon__pick { display: grid; gap: 8px; margin-top: 8px; padding: 10px; border: 1px solid var(--stu-border); border-radius: 10px; }
.ed-icon__grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(36px, 1fr)); gap: 4px; max-height: 190px; overflow-y: auto; }
.ed-icon__grid button { display: grid; place-items: center; height: 36px; border: 1px solid transparent; border-radius: 8px; background: none; color: var(--stu-navy); cursor: pointer; }
.ed-icon__grid button:hover { background: var(--stu-frost); }
.ed-icon__grid button[aria-pressed="true"] { border-color: var(--stu-action); background: var(--stu-tint); }
</style>
