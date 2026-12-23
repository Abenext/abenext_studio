<script setup>
// Integrations: which ERPNext prices and stock the website may show.
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { missing } from "@/lib/erpProducts";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const data = ref(null);
const loadError = ref("");
const done = ref("");
const edit = reactive({ open: false, loading: false, choices: null, form: {}, busy: false, error: "" });
const count = computed(() => Object.keys(data.value.products).length);
const problem = computed(() => missing(edit.form));
const houses = computed(() => (edit.choices ? edit.choices.warehouses.filter((w) => w.company === edit.form.company) : []));
const badge = computed(() => (!data.value.available ? { label: "Needs ERPNext", tone: "neutral" } : data.value.settings.enabled ? { label: "On", tone: "success" } : { label: "Off", tone: "neutral" }));

async function load() {
	loadError.value = "";
	try {
		data.value = await call("abenext_studio.api.erp_products.get_state");
	} catch (e) {
		loadError.value = e.message;
	}
}
onMounted(load);
async function start() {
	Object.assign(edit, { open: true, loading: true, error: "", choices: null, form: { ...data.value.settings } });
	if (!edit.form.enabled) edit.form.enabled = true;
	done.value = "";
	try {
		edit.choices = await call("abenext_studio.api.erp_products.get_choices");
		if (!edit.form.company && edit.choices.companies.length === 1) edit.form.company = edit.choices.companies[0];
		if (!edit.form.price_list && edit.choices.price_lists.length === 1) edit.form.price_list = edit.choices.price_lists[0].name;
	} catch (e) {
		edit.error = e.message;
	} finally {
		edit.loading = false;
	}
}
function setCompany(v) {
	edit.form.company = v;
	edit.form.warehouse = "";
}
async function save() {
	Object.assign(edit, { busy: true, error: "" });
	try {
		data.value = await call("abenext_studio.api.erp_products.save_settings", { changes: edit.form }, { http: "POST" });
		edit.open = false;
		done.value = "Saved. Publish to apply it.";
	} catch (e) {
		edit.error = e.message;
	} finally {
		edit.busy = false;
	}
}
</script>

<template>
	<StudioCard>
		<div class="in-head"><span class="in-icon"><StudioIcon name="Package" :size="20" /></span><StudioBadge v-if="data" :tone="badge.tone" dot>{{ badge.label }}</StudioBadge></div>
		<h2 class="sc-h2">Products from ERPNext</h2>
		<p v-if="loadError" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ loadError }}</p>
		<template v-if="data">
			<p class="sc-text">Add ERPNext items as products. Prices and stock on the live website follow ERPNext within a minute. Visitors only see “In stock” or “Out of stock”, never quantities, costs or suppliers.</p>
			<template v-if="data.available">
				<ul v-if="data.settings.enabled" class="in-facts">
					<li><StudioIcon name="Info" :size="15" /><span>{{ data.settings.show_price ? `Prices from ${data.settings.price_list}` : "No prices" }}. {{ data.settings.show_stock ? `Stock of ${data.settings.warehouse || data.settings.company}` : "No stock" }}.</span></li>
					<li><StudioIcon name="Info" :size="15" /><span>{{ count === 1 ? "1 product is" : `${count} products are` }} connected. <RouterLink to="/content?collection=studio.product">Open Products</RouterLink></span></li>
				</ul>
				<div class="in-actions">
					<StudioButton v-if="data.can_set" @click="start">{{ data.settings.enabled ? "Change" : "Set up" }}</StudioButton>
					<span class="sc-small" role="status">{{ done }}</span>
				</div>
			</template>
			<p v-else class="sc-text">ERPNext isn't installed on this site, so products are written in Studio.</p>
		</template>

		<StudioDialog :open="edit.open" title="Products from ERPNext" width="520px" @close="edit.open = false">
			<p v-if="edit.loading" class="sc-text">Loading…</p>
			<form v-else-if="edit.choices" class="ep-form" @submit.prevent="save">
				<StudioField v-model="edit.form.enabled" label="Show prices and stock from ERPNext" type="toggle" />
				<template v-if="edit.form.enabled">
					<StudioField v-model="edit.form.show_price" label="Show prices" type="toggle" />
					<StudioField v-if="edit.form.show_price" v-model="edit.form.price_list" label="Price list" type="select" required :options="[{ value: '', label: 'Choose a price list' }, ...edit.choices.price_lists.map((p) => ({ value: p.name, label: `${p.name} (${p.currency})` }))]" hint="Its normal selling prices are shown to everyone. Taxes aren't added. Prices for one customer are never shown." />
					<StudioField v-if="edit.form.show_price" v-model="edit.form.show_unit" label="Show the unit, for example / Nos" type="toggle" />
					<StudioField v-model="edit.form.show_stock" label="Show “In stock” or “Out of stock”" type="toggle" />
					<template v-if="edit.form.show_stock">
						<StudioField :model-value="edit.form.company" label="Company" type="select" required :options="[{ value: '', label: 'Choose a company' }, ...edit.choices.companies.map((c) => ({ value: c, label: c }))]" @update:model-value="setCompany" />
						<StudioField v-if="edit.form.company" v-model="edit.form.warehouse" label="Warehouse" type="select" :options="[{ value: '', label: 'All warehouses of the company' }, ...houses.map((w) => ({ value: w.name, label: w.is_group ? `${w.name} (with all inside)` : w.name }))]" hint="Choose the one you sell from, so damaged or unfinished goods don't count. Reserved quantities are taken off." />
					</template>
				</template>
				<button type="submit" hidden></button>
			</form>
			<p v-if="edit.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ edit.error }}</p>
			<template #footer>
				<span v-if="edit.choices && edit.form.enabled && problem" class="sc-small">{{ problem }}</span>
				<StudioButton @click="edit.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="!edit.choices || edit.busy || Boolean(edit.form.enabled && problem)" @click="save">{{ edit.busy ? "Saving…" : "Save" }}</StudioButton>
			</template>
		</StudioDialog>
	</StudioCard>
</template>

<style scoped>
.in-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
.in-icon { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 10px; background: var(--stu-tint); color: var(--stu-action); }
.in-facts { display: grid; gap: 8px; margin: 14px 0 0; padding: 0; list-style: none; font-size: 13.5px; line-height: 1.45; color: var(--stu-text-2); }
.in-facts:empty { display: none; }
.in-facts li { display: flex; gap: 8px; overflow-wrap: anywhere; }
.in-facts li > :first-child { flex: none; margin-top: 2px; }
.in-facts .is-bad { color: var(--stu-warning); }
.in-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 18px; }
.ep-form { display: grid; gap: 16px; }
</style>
