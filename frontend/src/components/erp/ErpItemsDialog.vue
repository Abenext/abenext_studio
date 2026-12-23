<script setup>
// Choose ERPNext items and add them as products, a few at a time so a long list shows its progress.
import { computed, reactive, ref, watch } from "vue";
import { call } from "@/lib/api";
import { addedText, batches, stockLabel } from "@/lib/erpProducts";
import "@/styles/editor.css";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ open: Boolean });
const emit = defineEmits(["close", "added"]);
const find = reactive({ term: "", group: "", busy: false, error: "" });
const items = ref([]);
const groups = ref([]);
const more = ref(false);
const chosen = ref(new Map());
const approve = ref(false);
const run = reactive({ on: false, done: 0, total: 0, result: "", notes: [], failed: [], stop: false });
let seq = 0;
let timer = null;

async function load(next = false) {
	const mine = ++seq;
	Object.assign(find, { busy: true, error: "" });
	try {
		const r = await call("abenext_studio.api.erp_products.search_items", { term: find.term, group: find.group, start: next ? items.value.length : 0 });
		if (mine !== seq) return;
		items.value = next ? [...items.value, ...r.items] : r.items;
		if (r.groups.length) groups.value = r.groups;
		more.value = r.more;
	} catch (e) {
		if (mine === seq) find.error = e.message;
	} finally {
		if (mine === seq) find.busy = false;
	}
}
function soon() {
	clearTimeout(timer);
	timer = setTimeout(load, 300);
}
watch(
	() => props.open,
	(open) => {
		if (!open) return;
		chosen.value = new Map();
		Object.assign(find, { term: "", group: "" });
		Object.assign(run, { on: false, result: "", notes: [], failed: [], stop: false });
		load();
	}
);
const free = computed(() => items.value.filter((i) => !i.added));
const allOn = computed(() => free.value.length > 0 && free.value.every((i) => chosen.value.has(i.code)));
function toggle(i) {
	const next = new Map(chosen.value);
	if (!next.delete(i.code)) next.set(i.code, i.name);
	chosen.value = next;
}
function toggleAll() {
	const next = new Map(chosen.value);
	for (const i of free.value) allOn.value ? next.delete(i.code) : next.set(i.code, i.name);
	chosen.value = next;
}
async function add() {
	const codes = [...chosen.value.keys()];
	const names = new Map(chosen.value);
	Object.assign(run, { on: true, done: 0, total: codes.length, result: "", notes: [], failed: [], stop: false });
	let added = 0;
	try {
		for (const part of batches(codes)) {
			if (run.stop) break;
			const r = await call("abenext_studio.api.erp_products.add_items", { codes: part, approve: approve.value ? 1 : 0 }, { http: "POST" });
			added += r.added;
			run.done += part.length;
			run.notes.push(...r.notes.map((n) => ({ ...n, name: names.get(n.name) || n.name })));
			run.failed.push(...r.failed.map((n) => ({ ...n, name: names.get(n.name) || n.name })));
		}
	} catch (e) {
		run.failed.push({ name: "The rest", message: e.message });
	}
	run.on = false;
	run.result = addedText(added, run.done, run.failed.length);
	chosen.value = new Map();
	emit("added");
	load();
}
function close() {
	run.stop = true;
	emit("close");
}
</script>

<template>
	<StudioDialog :open="open" title="Add products from ERPNext" width="820px" @close="close">
		<div class="ei-bar">
			<input v-model="find.term" type="search" dir="auto" class="ed-input" placeholder="Search by name or item code" aria-label="Search items" @input="soon" />
			<select v-model="find.group" class="ed-input" aria-label="Item group" @change="load()">
				<option value="">All item groups</option>
				<option v-for="g in groups" :key="g" :value="g">{{ g }}</option>
			</select>
		</div>
		<p v-if="find.error" class="ed-error" role="alert"><StudioIcon name="CircleAlert" :size="15" /> {{ find.error }}</p>
		<div v-if="run.result || run.on" class="ei-result" role="status">
			<p v-if="run.on">Adding {{ Math.min(run.done + 1, run.total) }} of {{ run.total }}…</p>
			<template v-else>
				<p><b>{{ run.result }}</b></p>
				<ul v-if="run.notes.length || run.failed.length"><li v-for="(n, i) in [...run.failed, ...run.notes]" :key="i"><b>{{ n.name }}</b>: {{ n.message }}</li></ul>
			</template>
		</div>
		<div class="ei-wrap" :aria-busy="find.busy ? 'true' : undefined">
			<table v-if="items.length" class="ei-table">
				<caption class="stu-sr-only">Items for sale in ERPNext</caption>
				<thead><tr>
					<th scope="col"><input type="checkbox" :checked="allOn" :disabled="!free.length || run.on" aria-label="Choose all shown" @change="toggleAll" /></th>
					<th scope="col">Item</th><th scope="col">Group</th><th scope="col">Price</th><th scope="col">Stock</th>
				</tr></thead>
				<tbody>
					<tr v-for="i in items" :key="i.code" :class="{ 'is-added': i.added }">
						<td><input :id="`ei-${i.code}`" type="checkbox" :checked="chosen.has(i.code)" :disabled="i.added || run.on" @change="toggle(i)" /></td>
						<td><label :for="`ei-${i.code}`"><b dir="auto">{{ i.name }}</b><small>{{ i.code }}</small></label></td>
						<td>{{ i.group }}</td>
						<td class="ei-price">{{ i.price || "–" }}</td>
						<td><StudioBadge v-if="i.added" tone="success">Added</StudioBadge><template v-else>{{ stockLabel(i.stock) || "–" }}</template></td>
					</tr>
				</tbody>
			</table>
			<p v-else-if="!find.busy && !find.error" class="ei-none">{{ find.term || find.group ? "No item matches." : "There are no items for sale in ERPNext yet." }}</p>
			<StudioButton v-if="more" size="sm" :disabled="find.busy" @click="load(true)">Show more</StudioButton>
		</div>
		<label class="ei-approve"><input v-model="approve" type="checkbox" :disabled="run.on" /><span>Approve them right away, so they go live with the next publication. Otherwise they start as drafts.</span></label>
		<template #footer>
			<StudioButton @click="close">Close</StudioButton>
			<StudioButton variant="primary" :disabled="!chosen.size || run.on" @click="add">{{ run.on ? "Adding…" : chosen.size ? `Add ${chosen.size} product${chosen.size === 1 ? "" : "s"}` : "Add products" }}</StudioButton>
		</template>
	</StudioDialog>
</template>

<style scoped>
.ei-bar { display: grid; grid-template-columns: 1fr 220px; gap: 10px; margin-bottom: 12px; }
.ei-wrap { max-height: 420px; overflow: auto; border: 1px solid var(--stu-border); border-radius: 12px; }
.ei-wrap > :deep(.stu-btn) { margin: 12px; }
.ei-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.ei-table th { position: sticky; top: 0; z-index: 1; padding: 10px 12px; background: var(--stu-surface-2, #f6f7fa); text-align: start; font-size: 12.5px; font-weight: 700; color: var(--stu-text-2); }
.ei-table td { padding: 10px 12px; border-top: 1px solid var(--stu-border); vertical-align: middle; }
.ei-table td:first-child, .ei-table th:first-child { width: 44px; }
.ei-table input { width: 18px; height: 18px; }
.ei-table label { display: grid; cursor: pointer; }
.ei-table small { color: var(--stu-text-2); font-size: 12.5px; overflow-wrap: anywhere; }
.ei-price { white-space: nowrap; }
.is-added { color: var(--stu-text-2); }
.ei-none { padding: 28px; text-align: center; color: var(--stu-text-2); }
.ei-approve { display: flex; align-items: flex-start; gap: 10px; margin-top: 14px; font-size: 14px; line-height: 1.5; }
.ei-approve input { flex: none; width: 18px; height: 18px; margin-top: 2px; }
.ei-result { margin-bottom: 12px; padding: 12px 14px; border-radius: 10px; background: var(--stu-info-bg); font-size: 14px; }
.ei-result p { margin: 0; }
.ei-result ul { max-height: 130px; overflow: auto; margin: 8px 0 0; padding-inline-start: 18px; }
@media (max-width: 640px) {
	.ei-bar { grid-template-columns: 1fr; }
	.ei-table th:nth-child(3), .ei-table td:nth-child(3) { display: none; }
	.ei-table td, .ei-table th { padding: 10px 8px; }
	.ei-price { white-space: normal; }
}
</style>
