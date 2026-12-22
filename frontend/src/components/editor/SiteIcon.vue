<script setup>
// One of the website's own icons (the server's curated set), drawn from its shape data.
import { computed, h, inject } from "vue";
const props = defineProps({ name: { type: String, default: "" }, size: { type: Number, default: 18 } });
const { icons } = inject("pageEditor");
const nodes = computed(() => icons.value[props.name] || []);
const Shape = () =>
	h(
		"svg",
		{ width: props.size, height: props.size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 1.9, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", focusable: "false" },
		nodes.value.map(([tag, attrs]) => h(tag, attrs))
	);
</script>

<template><Shape /></template>
