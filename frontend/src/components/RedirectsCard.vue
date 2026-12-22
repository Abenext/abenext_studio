<script setup>
// Redirects: old addresses that send visitors to a new one. They go live with the next publication, like pages.
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { REDIRECT_STATE } from "@/lib/format";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ canDesign: { type: Boolean, default: false } });
const emit = defineEmits(["saved"]);

const API = "abenext_studio.api.redirects";
const TYPES = [
	{ value: "301", label: "Permanent (301): the page has moved for good" },
	{ value: "302", label: "Temporary (302): the old address will come back" },
];
const rows = ref([]);
const loading = ref(true);
const loadError = ref("");

async function load() {
	loadError.value = "";
	try {
		rows.value = await call(`${API}.list_redirects`);
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}
onMounted(load);

const form = reactive({ open: false, row: null, from_path: "", to_path: "", status_code: "301", enabled: true, busy: false, error: "", fromError: "", removing: false });
let timer = null;
let checkId = 0;

function open(row = null, preset = {}) {
	clearTimeout(timer);
	checkId += 1;
	Object.assign(form, {
		open: true,
		row,
		from_path: row ? row.from_path : preset.from_path || "",
		to_path: row ? row.to_path : preset.to_path || "",
		status_code: row ? row.status_code : "301",
		enabled: row ? row.enabled : true,
		busy: false,
		error: "",
		fromError: "",
		removing: false,
	});
	if (preset.from_path) nextTick(() => document.getElementById("rd-to")?.focus());
}
const title = computed(() => (form.row ? "Edit redirect" : "Add a redirect"));

function onFrom() {
	clearTimeout(timer);
	checkId += 1;
	form.fromError = "";
	if (!form.from_path.trim()) return;
	const id = checkId;
	timer = setTimeout(async () => {
		try {
			const params = { from_path: form.from_path };
			if (form.row) params.name = form.row.name;
			const r = await call(`${API}.check_address`, params);
			if (id === checkId) form.fromError = r.ok ? "" : r.message;
		} catch (e) {
			/* the save checks again */
		}
	}, 350);
}

function explain(e) {
	return e.type === "conflict" ? "Someone else changed this redirect in the meantime. Close this and open it again to see their version." : e.message;
}
async function save() {
	form.error = "";
	if (!form.from_path.trim() || !form.to_path.trim()) {
		form.error = "Enter both addresses.";
		return;
	}
	form.busy = true;
	const values = { from_path: form.from_path, to_path: form.to_path, status_code: form.status_code };
	try {
		if (form.row) {
			await call(`${API}.save_redirect`, { name: form.row.name, base_rev: form.row.draft_rev, changes: { ...values, enabled: form.enabled ? 1 : 0 } }, { http: "POST" });
		} else {
			await call(`${API}.create_redirect`, values, { http: "POST" });
		}
		form.open = false;
		emit("saved", "Redirect saved. Publish to make it live.");
	} catch (e) {
		form.error = explain(e);
	} finally {
		form.busy = false;
		load();
	}
}
async function remove() {
	form.busy = true;
	form.error = "";
	const wasLive = ["live", "changed", "off_pending"].includes(form.row.state);
	try {
		await call(`${API}.delete_redirect`, { name: form.row.name, base_rev: form.row.draft_rev }, { http: "POST" });
		form.open = false;
		emit("saved", wasLive ? "Redirect deleted. It stops working with the next publication." : "Redirect deleted.");
	} catch (e) {
		form.error = explain(e);
	} finally {
		form.busy = false;
		load();
	}
}
defineExpose({ open, load });
</script>

<template>
	<StudioCard :padded="false" class="rd">
		<div class="rd-head">
			<div>
				<h2>Redirects</h2>
				<p>Send visitors from an old address to a new one, so links and search results keep working after a page moves.</p>
			</div>
			<StudioButton v-if="props.canDesign" size="sm" icon="Plus" @click="open()">Add a redirect</StudioButton>
		</div>
		<div v-if="loadError" class="rd-error" role="alert">
			<StudioIcon name="CircleAlert" :size="16" />{{ loadError }}
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>
		<div v-else-if="loading" class="rd-loading" aria-busy="true"><span class="stu-skeleton" style="height: 18px"></span></div>
		<p v-else-if="!rows.length" class="rd-none">No redirects yet.</p>
		<ul v-else class="rd-list" aria-label="Redirects">
			<li v-for="r in rows" :key="r.name" :class="{ 'is-off': !r.enabled }">
				<div class="rd-paths">
					<span class="stu-mono">{{ r.from_path }}</span>
					<StudioIcon name="ArrowRight" :size="14" /><span class="stu-sr-only">goes to</span>
					<span class="stu-mono">{{ r.to_path }}</span>
				</div>
				<span class="rd-type">{{ r.status_code === "302" ? "Temporary" : "Permanent" }}</span>
				<StudioBadge :tone="REDIRECT_STATE[r.state].tone" dot>{{ REDIRECT_STATE[r.state].label }}</StudioBadge>
				<StudioButton v-if="props.canDesign" size="sm" variant="ghost" icon="Pencil" :aria-label="`Edit the redirect from ${r.from_path}`" @click="open(r)">Edit</StudioButton>
			</li>
		</ul>

		<StudioDialog :open="form.open" :title="title" subtitle="Changes reach visitors with the next publication." @close="form.open = false">
			<form id="rd-form" @submit.prevent="save">
				<StudioField
					id="rd-from"
					v-model="form.from_path"
					label="Old address"
					mono
					required
					placeholder="/old-page"
					hint="The part after the domain. Capitals, a trailing slash and .html don't matter."
					:error="form.fromError || null"
					@input="onFrom"
				/>
				<StudioField
					id="rd-to"
					v-model="form.to_path"
					label="New address"
					mono
					required
					placeholder="/new-page"
					hint="An address on this website, or a full address starting with https://"
				/>
				<StudioField v-model="form.status_code" label="Type" type="select" :options="TYPES" />
				<StudioField v-if="form.row" v-model="form.enabled" label="Active" type="toggle" />
				<p v-if="form.error" class="rd-form-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ form.error }}</p>
			</form>
			<template #footer>
				<template v-if="form.row">
					<StudioButton v-if="!form.removing" class="rd-delete" variant="ghost" icon="Trash2" :disabled="form.busy" @click="form.removing = true">Delete</StudioButton>
					<StudioButton v-else class="rd-delete" icon="Trash2" :disabled="form.busy" @click="remove">Confirm delete</StudioButton>
				</template>
				<StudioButton @click="form.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" type="submit" form="rd-form" :disabled="form.busy">{{ form.busy ? "Saving…" : "Save" }}</StudioButton>
			</template>
		</StudioDialog>
	</StudioCard>
</template>

<style scoped>
.rd {
	margin-top: 20px;
}
.rd-head {
	display: flex;
	align-items: flex-start;
	justify-content: space-between;
	gap: 16px;
	flex-wrap: wrap;
	padding: 18px 20px 14px;
	border-bottom: 1px solid var(--stu-border);
}
.rd-head > div {
	flex: 1 1 260px;
}
.rd-head h2 {
	font-size: 18px;
	font-weight: 800;
	color: var(--stu-navy);
}
.rd-head p {
	margin-top: 4px;
	font-size: 13.5px;
	color: var(--stu-text-2);
}
.rd-list {
	list-style: none;
	margin: 0;
	padding: 0;
}
.rd-list li {
	display: grid;
	grid-template-columns: minmax(0, 1fr) auto auto auto;
	gap: 14px;
	align-items: center;
	padding: 12px 20px;
	border-bottom: 1px solid var(--stu-border);
	font-size: 13.5px;
}
.rd-list li:last-child {
	border-bottom: 0;
}
.rd-paths {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 4px 8px;
	color: var(--stu-navy);
}
.rd-paths .stu-mono {
	overflow-wrap: anywhere;
}
.rd-paths :deep(svg) {
	flex: none;
	color: var(--stu-text-2);
}
.is-off .rd-paths {
	color: var(--stu-text-2);
}
.rd-type {
	color: var(--stu-text-2);
	font-size: 13px;
}
.rd-none,
.rd-loading {
	padding: 22px 20px;
	font-size: 14px;
	color: var(--stu-text-2);
}
.rd-error,
.rd-form-error {
	display: flex;
	gap: 8px;
	align-items: center;
	color: var(--stu-error);
	font-size: 13px;
	line-height: 1.45;
}
.rd-error {
	padding: 16px 20px;
}
.rd-form-error {
	margin-top: 14px;
	align-items: flex-start;
}
.rd-form-error :deep(svg) {
	flex: none;
	margin-top: 2px;
}
.rd-delete {
	margin-right: auto;
	color: var(--stu-error);
}
@media (max-width: 640px) {
	.rd-list li {
		grid-template-columns: auto auto 1fr;
		gap: 8px 12px;
	}
	.rd-paths {
		grid-column: 1 / -1;
	}
	.rd-list li :deep(.stu-btn) {
		justify-self: end;
	}
}
</style>
