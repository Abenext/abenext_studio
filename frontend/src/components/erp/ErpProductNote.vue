<script setup>
// In a product's form: the ERPNext item behind it, what visitors see now, and updating or disconnecting it.
import { reactive, ref, watch } from "vue";
import { call } from "@/lib/api";
import { stockLabel } from "@/lib/erpProducts";
import "@/styles/editor.css";
import StudioButton from "@/components/StudioButton.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ product: { type: String, required: true }, canEdit: Boolean, dirty: Boolean });
const emit = defineEmits(["changed", "disconnected"]);
const info = ref(null);
const state = reactive({ busy: "", text: "", error: "" });

async function load() {
	info.value = null;
	try {
		info.value = await call("abenext_studio.api.erp_products.describe", { product: props.product });
	} catch (e) {
		state.error = e.message;
	}
}
watch(() => props.product, () => {
	Object.assign(state, { busy: "", text: "", error: "" });
	load();
}, { immediate: true });
async function run(what, fn) {
	Object.assign(state, { busy: what, text: "", error: "" });
	try {
		await fn();
	} catch (e) {
		state.error = e.message;
	} finally {
		state.busy = "";
	}
}
const update = () => run("update", async () => {
	const r = await call("abenext_studio.api.erp_products.refresh_products", { names: [props.product] }, { http: "POST" });
	if (r.failed.length) throw new Error(r.failed[0].message);
	state.text = r.changed.length ? `Updated: ${r.changed[0].fields.join(", ")}.` : "Nothing new in ERPNext.";
	if (r.changed.length) emit("changed");
});
const disconnect = () => run("disconnect", async () => {
	await call("abenext_studio.api.erp_products.disconnect", { product: props.product }, { http: "POST" });
	info.value = null;
	emit("disconnected");
});
</script>

<template>
	<div v-if="info" class="en">
		<p class="en-title"><StudioIcon name="Package" :size="16" /><span>From ERPNext item <a :href="`/app/item/${encodeURIComponent(info.item_code)}`" target="_blank" rel="noopener">{{ info.item_code }}</a></span></p>
		<p v-if="info.gone" class="en-bad">This item is disabled or deleted in ERPNext. The website shows it as out of stock and without a price.</p>
		<p v-else-if="!info.hidden && !info.enabled">Prices and stock are switched off. A Studio Administrator can set them up under Integrations.</p>
		<p v-else-if="!info.hidden">Visitors see now: <b>{{ [info.price, stockLabel(info.stock)].filter(Boolean).join(" · ") || "no price or stock" }}</b>. A price you write below replaces the one from ERPNext.</p>
		<div v-if="canEdit" class="en-row">
			<StudioButton v-if="!info.gone && !info.hidden" size="sm" icon="RefreshCw" :disabled="Boolean(state.busy) || dirty" @click="update">{{ state.busy === "update" ? "Checking…" : "Update texts from ERPNext" }}</StudioButton>
			<StudioButton size="sm" variant="ghost" :disabled="Boolean(state.busy)" @click="disconnect">Disconnect</StudioButton>
			<span role="status">{{ state.text }}</span>
		</div>
		<p v-if="state.error" class="ed-error" role="alert">{{ state.error }}</p>
	</div>
</template>

<style scoped>
.en { display: grid; gap: 8px; margin-bottom: 16px; padding: 12px 14px; border: 1px solid var(--stu-border); border-radius: 12px; font-size: 13.5px; line-height: 1.5; }
.en p { margin: 0; }
.en-title { display: flex; align-items: center; gap: 8px; font-weight: 600; overflow-wrap: anywhere; }
.en-title svg { flex: none; }
.en-bad { color: var(--stu-error); }
.en-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
</style>
