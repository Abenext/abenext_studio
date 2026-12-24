<script setup>
// Content: the website's collections (services, industries, case studies…) and their records.
// Records are saved with the revision the editor loaded, so two people can't overwrite each other.
// Only Approved records are published; Draft records show in previews with a "Draft" label.
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { call } from "@/lib/api";
import { batches } from "@/lib/erpProducts";
import { fileSize, timeAgo } from "@/lib/format";
import StudioBadge from "@/components/StudioBadge.vue";
import PresenceNote from "@/components/PresenceNote.vue";
import { applyToForm } from "@/lib/ai";
import WriteHelp from "@/components/ai/WriteHelp.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import ErpItemsDialog from "@/components/erp/ErpItemsDialog.vue";
import ErpProductNote from "@/components/erp/ErpProductNote.vue";
import StudioListField from "@/components/StudioListField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const STATUS_TONE = { Draft: "neutral", Approved: "success", Archived: "warning" };
const STATUSES = ["Draft", "Approved", "Archived"];

const overview = ref(null);
const loading = ref(true);
const loadError = ref("");
const notice = ref("");
const current = ref(useRoute().query.collection || null); // collection key
const list = ref(null);
const listLoading = ref(false);
const filter = reactive({ status: "all", search: "" });

function flash(msg) {
	notice.value = msg;
	setTimeout(() => {
		if (notice.value === msg) notice.value = "";
	}, 6000);
}

async function load() {
	loading.value = true;
	loadError.value = "";
	try {
		overview.value = await call("abenext_studio.api.content.get_collections");
		if (!current.value || !overview.value.collections.some((c) => c.key === current.value)) {
			current.value = overview.value.collections.length ? overview.value.collections[0].key : null;
		}
		if (current.value) await loadRecords();
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}
onMounted(load);

/* ---------------- products from ERPNext ---------------- */
const erp = reactive({ state: null, open: false, busy: false });
async function loadErp() {
	erp.state = await call("abenext_studio.api.erp_products.get_state").catch(() => null);
}
onMounted(loadErp);
const erpHere = computed(() => Boolean(erp.state && erp.state.available && current.value === "studio.product"));
const erpCount = computed(() => (erp.state ? Object.keys(erp.state.products).length : 0));
async function erpAdded() {
	await Promise.all([load(), loadErp()]);
}
async function updateAll() {
	erp.busy = true;
	let changed = 0;
	const failed = [];
	try {
		for (const names of batches(Object.keys(erp.state.products))) {
			const r = await call("abenext_studio.api.erp_products.refresh_products", { names }, { http: "POST" });
			changed += r.changed.length;
			failed.push(...r.failed);
		}
		await loadRecords();
		flash(`${changed ? `${changed} product${changed === 1 ? " has" : "s have"} new texts or pictures. Publish to show them.` : "All texts and pictures are up to date."}${failed.length ? ` ${failed.length} couldn't be updated: ${failed[0].message}` : ""}`);
	} catch (e) {
		flash(e.message);
	} finally {
		erp.busy = false;
	}
}

function total(c) {
	return (c.counts.Draft || 0) + (c.counts.Approved || 0) + (c.counts.Archived || 0);
}
const collection = computed(() => (overview.value ? overview.value.collections.find((c) => c.key === current.value) : null));

async function loadRecords() {
	if (!current.value) return;
	listLoading.value = true;
	try {
		list.value = await call("abenext_studio.api.content.list_records", { key: current.value, status: filter.status, search: filter.search });
	} catch (e) {
		loadError.value = e.message;
	} finally {
		listLoading.value = false;
	}
}
function pick(key) {
	current.value = key;
	filter.status = "all";
	filter.search = "";
	list.value = null;
	loadRecords();
}
let searchTimer = null;
function onSearch(v) {
	filter.search = v;
	clearTimeout(searchTimer);
	searchTimer = setTimeout(loadRecords, 300);
}

/* ---------------- install ---------------- */
const install = reactive({ busy: false, error: "" });
async function installStandard() {
	install.busy = true;
	install.error = "";
	try {
		const r = await call("abenext_studio.api.content.install_standard_collections", {}, { http: "POST" });
		overview.value = r;
		current.value = r.collections.length ? r.collections[0].key : null;
		await loadRecords();
		flash("Standard collections added: Services, Industries and Case studies.");
	} catch (e) {
		install.error = e.message;
	} finally {
		install.busy = false;
	}
}

/* ---------------- detail page ---------------- */
const detailPage = reactive({ open: false, route: "", busy: false, error: "" });
function askDetailPage() {
	const c = collection.value;
	const base = c.plural_label.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
	Object.assign(detailPage, { open: true, route: `/${base}/{slug}`, busy: false, error: "" });
}
async function createDetailPage() {
	detailPage.busy = true;
	detailPage.error = "";
	try {
		await call("abenext_studio.api.content.create_detail_page", { key: current.value, route: detailPage.route }, { http: "POST" });
		detailPage.open = false;
		await load();
		flash("Detail page created as a draft. Include it in the website from Pages when you're ready.");
	} catch (e) {
		detailPage.error = e.message;
	} finally {
		detailPage.busy = false;
	}
}

/* ---------------- editor ---------------- */
const editor = reactive({ open: false, record: null, form: {}, saving: false, error: "", conflict: false, links: {} });

function blankForm(c) {
	const f = { title: "", slug: "", studio_status: "Draft", sort_order: 0, is_sample: false };
	for (const field of c.fields) f[field.fieldname] = field.fieldtype === "Check" ? false : field.fieldtype === "Select" ? "" : field.fieldtype === "List" ? [] : null;
	return f;
}
function formFrom(c, r) {
	const f = { title: r.title, slug: r.slug, studio_status: r.studio_status, sort_order: r.sort_order, is_sample: !!r.is_sample };
	for (const field of c.fields) {
		const v = r.values[field.fieldname];
		f[field.fieldname] = field.fieldtype === "Check" ? !!v : field.fieldtype === "List" ? (Array.isArray(v) ? v.map((x) => ({ ...x })) : []) : v;
	}
	return f;
}
async function loadLinkOptions(c) {
	const out = {};
	for (const field of c.fields.filter((f) => f.fieldtype === "Link")) {
		try {
			const r = await call("abenext_studio.api.content.list_records", { key: field.options });
			out[field.fieldname] = [{ value: "", label: "None" }, ...r.records.map((x) => ({ value: x.name, label: x.title }))];
		} catch (e) {
			out[field.fieldname] = [{ value: "", label: "None" }];
		}
	}
	editor.links = out;
}
const askAi = (task, notes) => call("abenext_studio.api.ai.suggest_record", { key: current.value, values: editor.form, task, notes }, { http: "POST" });
function openNew() {
	const c = collection.value;
	Object.assign(editor, { open: true, record: null, form: blankForm(c), error: "", conflict: false, images: {}, pictures: {} });
	loadLinkOptions(c);
}
function openRecord(r) {
	const c = collection.value;
	Object.assign(editor, { open: true, record: r, form: formFrom(c, r), error: "", conflict: false, images: { ...r.images }, pictures: { ...(r.pictures || {}) } });
	loadLinkOptions(c);
}

function cleanValues() {
	const c = collection.value;
	const out = {};
	const types = Object.fromEntries(c.fields.map((f) => [f.fieldname, f.fieldtype]));
	for (const [k, v] of Object.entries(editor.form)) {
		const t = types[k];
		let value = v;
		if (k === "sort_order" || t === "Int") value = v === "" || v === null ? 0 : parseInt(v, 10) || 0;
		else if (t === "Float" || t === "Currency") value = v === "" || v === null ? 0 : parseFloat(v) || 0;
		if (editor.record) {
			const before = k in editor.record.values ? editor.record.values[k] : editor.record[k];
			const same =
				t === "Check" || k === "is_sample"
					? !!before === !!value
					: t === "List"
						? JSON.stringify(before || []) === JSON.stringify(value || [])
						: (before ?? "") === (value ?? "");
			if (same) continue;
		}
		out[k] = value;
	}
	return out;
}

async function save() {
	editor.saving = true;
	editor.error = "";
	editor.conflict = false;
	try {
		const values = cleanValues();
		const params = { key: current.value, values };
		if (editor.record) Object.assign(params, { name: editor.record.name, base_rev: editor.record.draft_rev });
		const r = await call("abenext_studio.api.content.save_record", params, { http: "POST" });
		editor.record = r;
		editor.form = formFrom(collection.value, r);
		editor.images = { ...r.images };
		await Promise.all([loadRecords(), refreshCounts()]);
		flash(`“${r.title}” saved${r.studio_status === "Approved" ? ". It will appear on the website when you publish." : " as " + r.studio_status.toLowerCase() + "."}`);
	} catch (e) {
		editor.error = e.message;
		editor.conflict = e.type === "conflict";
	} finally {
		editor.saving = false;
	}
}
async function refreshCounts() {
	try {
		overview.value = await call("abenext_studio.api.content.get_collections");
	} catch (e) {
		/* counts are cosmetic */
	}
}
async function reloadRecord() {
	await loadRecords();
	const fresh = list.value.records.find((x) => x.name === editor.record.name);
	if (fresh) openRecord(fresh);
}

const remove = reactive({ open: false, busy: false, error: "" });
async function confirmRemove() {
	remove.busy = true;
	remove.error = "";
	try {
		await call("abenext_studio.api.content.delete_record", { key: current.value, name: editor.record.name }, { http: "POST" });
		remove.open = false;
		editor.open = false;
		await Promise.all([loadRecords(), refreshCounts()]);
		flash("Record deleted.");
	} catch (e) {
		remove.error = e.message;
	} finally {
		remove.busy = false;
	}
}

async function previewRecord() {
	const page = list.value && list.value.detail_page;
	if (!page || !editor.record) return;
	const win = window.open("", "_blank");
	try {
		const link = await call("abenext_studio.api.pages.get_preview_link", { name: page.name });
		if (win) win.location = `${link.url}&record=${encodeURIComponent(editor.record.name)}`;
	} catch (e) {
		if (win) win.close();
		editor.error = e.message;
	}
}

/* ---------------- image picker ---------------- */
const picker = reactive({ open: false, field: null, target: null, assets: [], loading: false, error: "", search: "" });
async function openPicker(field) {
	Object.assign(picker, { open: true, field, target: null, assets: [], loading: true, error: "", search: "" });
	await loadPicker();
}
// A picture inside a list item: the list editor passes a function that stores the chosen asset.
async function openPickerFor(target) {
	Object.assign(picker, { open: true, field: null, target, assets: [], loading: true, error: "", search: "" });
	await loadPicker();
}
async function loadPicker() {
	picker.loading = true;
	try {
		const r = await call("abenext_studio.api.media.list_assets", { status: "active", search: picker.search });
		picker.assets = r.assets;
	} catch (e) {
		picker.error = e.message;
	} finally {
		picker.loading = false;
	}
}
function choose(a) {
	if (picker.target) {
		editor.pictures = { ...editor.pictures, [a.name]: { name: a.name, title: a.title, thumb: a.thumb, alt: a.alt, status: a.status } };
		picker.target(a);
		picker.open = false;
		return;
	}
	editor.form[picker.field] = a.name;
	editor.images = { ...editor.images, [picker.field]: { name: a.name, title: a.title, thumb: a.thumb, alt: a.alt, status: a.status } };
	picker.open = false;
}
function clearImage(field) {
	editor.form[field] = null;
	editor.images = { ...editor.images, [field]: null };
}

const editorTitle = computed(() => (editor.record ? editor.record.title : collection.value ? `New ${collection.value.label.toLowerCase()}` : "Record"));
const canEdit = computed(() => list.value && list.value.can_edit);
const detailRoute = computed(() => (list.value && list.value.detail_page ? list.value.detail_page.route : null));
function textType(t) {
	return t === "Small Text" || t === "Text Editor" ? "textarea" : t === "Date" ? "date" : ["Int", "Float", "Currency"].includes(t) ? "number" : "text";
}
</script>

<template>
	<div>
		<header class="ct-head">
			<div>
				<p class="stu-eyebrow">Design & content</p>
				<h1>Content</h1>
				<p class="ct-lead">Structured content for your website: services, industries, case studies and more. Approved records appear in collection sections and get their own pages.</p>
			</div>
		</header>

		<p v-if="notice" class="ct-notice" role="status"><StudioIcon name="Check" :size="16" />{{ notice }}</p>

		<div v-if="loadError" class="ct-error" role="alert">
			<StudioIcon name="CircleAlert" :size="18" />
			<div><b>We couldn't load content.</b><p>{{ loadError }}</p></div>
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>

		<div v-else-if="loading && !overview" class="ct-layout" aria-busy="true">
			<span class="stu-skeleton" style="height: 260px; border-radius: 16px"></span>
			<span class="stu-skeleton" style="height: 420px; border-radius: 16px"></span>
		</div>

		<template v-else-if="overview">
			<StudioCard v-if="!overview.collections.length" class="ct-start">
				<StudioEmptyState icon="Database" title="No collections yet">
					<p>Start with the standard collections. You can fill them in now and show them on any page.</p>
					<ul class="ct-std">
						<li v-for="s in overview.available_standard" :key="s.key"><b>{{ s.plural_label }}</b><span>{{ s.description }}</span></li>
					</ul>
					<p v-if="install.error" class="ct-inline-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ install.error }}</p>
					<p v-if="!overview.can_install" class="ct-small"><StudioIcon name="Lock" :size="13" /> A Studio Administrator adds collections.</p>
					<template v-if="overview.can_install" #actions>
						<StudioButton variant="primary" icon="Plus" :disabled="install.busy" @click="installStandard">{{ install.busy ? "Adding…" : "Add standard collections" }}</StudioButton>
					</template>
				</StudioEmptyState>
			</StudioCard>

			<div v-else class="ct-layout">
				<nav class="ct-collections" aria-label="Collections">
					<p class="ct-label">Collections</p>
					<ul>
						<li v-for="c in overview.collections" :key="c.key">
							<button type="button" :class="{ 'is-on': c.key === current }" :aria-current="c.key === current ? 'true' : undefined" @click="pick(c.key)">
								<span class="ct-collections__name">{{ c.plural_label }}</span>
								<span class="ct-collections__count">{{ total(c) }} total · {{ c.counts.Approved }} approved · {{ c.counts.Draft }} draft<template v-if="c.counts.Archived"> · {{ c.counts.Archived }} archived</template></span>
							</button>
						</li>
					</ul>
					<div v-if="overview.available_standard.length && overview.can_install" class="ct-more">
						<p class="ct-small">Standard collections not added yet: {{ overview.available_standard.map((s) => s.plural_label).join(", ") }}.</p>
						<StudioButton size="sm" icon="Plus" :disabled="install.busy" @click="installStandard">Add them</StudioButton>
					</div>
				</nav>

				<StudioCard v-if="collection" :padded="false" class="ct-records">
					<div class="ct-records__head">
						<div>
							<h2>{{ collection.plural_label }}</h2>
							<p v-if="collection.description" class="ct-muted">{{ collection.description }}</p>
							<p class="ct-route">
								<template v-if="detailRoute"><StudioIcon name="Globe" :size="14" />Each approved record gets a page at <span class="stu-mono">{{ detailRoute }}</span><StudioBadge v-if="list && list.detail_page.status !== 'Included'" tone="warning">Page not in website yet</StudioBadge></template>
								<template v-else-if="list"><StudioIcon name="Info" :size="14" />No detail page: records appear only in collection sections.
									<StudioButton v-if="overview.can_design" size="sm" variant="ghost" @click="askDetailPage">Create a detail page</StudioButton>
								</template>
							</p>
						</div>
						<div class="ct-new">
							<StudioButton v-if="erpHere && canEdit && erpCount" icon="RefreshCw" :disabled="erp.busy" @click="updateAll">{{ erp.busy ? "Updating…" : "Update from ERPNext" }}</StudioButton>
							<StudioButton v-if="erpHere && erp.state.can_choose" icon="Package" @click="erp.open = true">Add from ERPNext</StudioButton>
							<StudioButton v-if="canEdit" variant="primary" icon="Plus" @click="openNew">New {{ collection.label.toLowerCase() }}</StudioButton>
						</div>
					</div>
					<div class="ct-toolbar">
						<div class="ct-tabs" role="group" aria-label="Show">
							<button v-for="s in ['all', ...STATUSES]" :key="s" type="button" :class="{ 'is-on': filter.status === s }" :aria-pressed="filter.status === s" @click="filter.status = s; loadRecords()">
								{{ s === "all" ? "All" : s }}<span class="ct-count">{{ s === "all" ? total(collection) : collection.counts[s] || 0 }}</span>
							</button>
						</div>
						<label class="ct-search">
							<StudioIcon name="Search" :size="16" />
							<span class="stu-sr-only">Search {{ collection.plural_label }}</span>
							<input type="search" dir="auto" :value="filter.search" placeholder="Search by title" @input="onSearch($event.target.value)" />
						</label>
					</div>
					<div class="ct-table-wrap">
						<table class="ct-table" :aria-busy="listLoading ? 'true' : undefined">
							<caption class="stu-sr-only">{{ collection.plural_label }}</caption>
							<thead>
								<tr>
									<th scope="col">Title</th>
									<th scope="col">Status</th>
									<th scope="col" class="num">Order</th>
									<th scope="col">Changed</th>
								</tr>
							</thead>
							<tbody>
								<tr v-for="r in (list ? list.records : [])" :key="r.name">
									<td>
										<button type="button" class="ct-row" @click="openRecord(r)">
											<span class="ct-thumb" aria-hidden="true">
												<img v-if="Object.values(r.images).find((i) => i && i.thumb)" :src="Object.values(r.images).find((i) => i && i.thumb).thumb" alt="" loading="lazy" />
												<StudioIcon v-else name="FileText" :size="16" />
											</span>
											<span>
												<b>{{ r.title }}</b>
												<span class="stu-mono ct-slug">{{ detailRoute ? detailRoute.replace("{slug}", r.slug) : r.slug }}</span>
											</span>
										</button>
									</td>
									<td>
										<StudioBadge :tone="STATUS_TONE[r.studio_status]" dot>{{ r.studio_status }}</StudioBadge>
										<StudioBadge v-if="r.is_sample" tone="info">Sample</StudioBadge>
										<StudioBadge v-if="erpHere && erp.state.products[r.name]" tone="info">ERPNext</StudioBadge>
										<StudioBadge v-if="r.studio_status === 'Approved' && r.draft_rev !== r.published_rev" tone="brand">Unpublished changes</StudioBadge>
									</td>
									<td class="num">{{ r.sort_order }}</td>
									<td class="ct-when">{{ timeAgo(r.modified) }}</td>
								</tr>
								<tr v-if="list && !list.records.length">
									<td colspan="4" class="ct-none">
										<template v-if="filter.search || filter.status !== 'all'">No records match.</template>
										<template v-else>No {{ collection.plural_label.toLowerCase() }} yet.<template v-if="canEdit"> Add the first one with “New {{ collection.label.toLowerCase() }}”.</template></template>
									</td>
								</tr>
							</tbody>
						</table>
					</div>
				</StudioCard>
			</div>
		</template>

		<ErpItemsDialog :open="erp.open" @close="erp.open = false" @added="erpAdded" />
		<!-- record editor -->
		<StudioDialog :open="editor.open" variant="drawer" :title="editorTitle" :subtitle="collection ? collection.label : null" width="560px" @close="editor.open = false">
			<template v-if="collection">
				<PresenceNote :place="editor.open && editor.record ? `record:${current}:${editor.record.name}` : null" what="this entry" :rev="editor.record ? editor.record.draft_rev : 0" :busy="editor.saving" dirty @reload="reloadRecord" />
				<ErpProductNote v-if="erpHere && editor.record && erp.state.products[editor.record.name]" :product="editor.record.name" :can-edit="canEdit" @changed="reloadRecord" @disconnected="loadErp" />
				<div v-if="editor.error" class="ct-dialog-error" role="alert">
					<StudioIcon name="CircleAlert" :size="15" /><span>{{ editor.error }}</span>
					<StudioButton v-if="editor.conflict" size="sm" @click="reloadRecord">Load their version</StudioButton>
				</div>
				<form class="ct-form" @submit.prevent="save">
					<StudioField v-model="editor.form.title" label="Title" :maxlength="140" required :disabled="!canEdit" />
					<div class="ct-two">
						<StudioField v-model="editor.form.slug" label="Slug" :maxlength="80" mono placeholder="Filled in from the title" :disabled="!canEdit"
							:hint="detailRoute ? `Page address: ${detailRoute.replace('{slug}', editor.form.slug || '…')}` : 'Lowercase letters, numbers and hyphens.'" />
						<StudioField v-model="editor.form.studio_status" label="Status" type="select" :options="STATUSES.map((s) => ({ value: s, label: s }))" :disabled="!canEdit"
							hint="Only Approved records are published." />
					</div>
					<div class="ct-two">
						<StudioField v-model="editor.form.sort_order" label="Order" type="number" :step="1" hint="Lower numbers come first." :disabled="!canEdit" />
						<StudioField v-model="editor.form.is_sample" label="Sample content" type="toggle" hint="Sample records can't be published." :disabled="!canEdit" />
					</div>

					<h3 class="ct-form__section">Content</h3>
					<WriteHelp v-if="canEdit" :ask="askAi" :what="editor.form.title ? `“${editor.form.title}”` : `this ${collection.label.toLowerCase()}`" @apply="(texts) => applyToForm(editor.form, texts)" />
					<template v-for="f in collection.fields" :key="f.fieldname">
						<div v-if="f.fieldtype === 'Image'" class="ct-image">
							<p class="ct-image__label">{{ f.label }}</p>
							<div class="ct-image__row">
								<span class="ct-image__thumb">
									<img v-if="editor.images && editor.images[f.fieldname] && editor.images[f.fieldname].thumb" :src="editor.images[f.fieldname].thumb" alt="" />
									<StudioIcon v-else name="Image" :size="22" />
								</span>
								<div class="ct-image__info">
									<template v-if="editor.images && editor.images[f.fieldname]">
										<b>{{ editor.images[f.fieldname].title }}</b>
										<span v-if="editor.images[f.fieldname].status === 'Archived'" class="ct-warn">Archived: choose another image before publishing.</span>
										<span v-else-if="!editor.images[f.fieldname].alt" class="ct-warn">Add alternative text in the media library before publishing.</span>
									</template>
									<span v-else class="ct-muted">No image</span>
									<div v-if="canEdit" class="ct-image__actions">
										<StudioButton size="sm" icon="Image" @click="openPicker(f.fieldname)">{{ editor.form[f.fieldname] ? "Change" : "Choose image" }}</StudioButton>
										<StudioButton v-if="editor.form[f.fieldname]" size="sm" variant="ghost" @click="clearImage(f.fieldname)">Remove</StudioButton>
									</div>
								</div>
							</div>
						</div>
						<StudioListField v-else-if="f.fieldtype === 'List' && f.list" v-model="editor.form[f.fieldname]" :label="f.label" :schema="f.list" :hint="f.description"
							:icons="(overview && overview.icons) || []" :pictures="editor.pictures || {}" :disabled="!canEdit" @pick="openPickerFor" />
						<StudioField v-else-if="f.fieldtype === 'Icon'" v-model="editor.form[f.fieldname]" :label="f.label" type="select" :hint="f.description" :disabled="!canEdit"
							:options="[{ value: '', label: 'None' }, ...((overview && overview.icons) || []).map((n) => ({ value: n, label: n }))]" />
						<StudioField v-else-if="f.fieldtype === 'Check'" v-model="editor.form[f.fieldname]" :label="f.label" type="toggle" :hint="f.description" :disabled="!canEdit" />
						<StudioField v-else-if="f.fieldtype === 'Select'" v-model="editor.form[f.fieldname]" :label="f.label" type="select"
							:options="[{ value: '', label: 'None' }, ...f.options.split('\n').filter(Boolean).map((o) => ({ value: o, label: o }))]" :hint="f.description" :disabled="!canEdit" />
						<StudioField v-else-if="f.fieldtype === 'Link'" v-model="editor.form[f.fieldname]" :label="f.label" type="select"
							:options="editor.links[f.fieldname] || [{ value: editor.form[f.fieldname] || '', label: 'Loading…' }]" :hint="f.description" :disabled="!canEdit" />
						<StudioField v-else v-model="editor.form[f.fieldname]" :label="f.label" :type="textType(f.fieldtype)" :required="!!f.reqd" :disabled="!canEdit"
							:maxlength="f.max_length || (f.fieldtype === 'Data' ? 140 : null)"
							:hint="f.fieldtype === 'Text Editor' ? 'Paragraphs, lists and links. Use <p>, <ul>, <li>, <strong> and <a href=…>; anything else is removed.' : f.description" />
					</template>

					<div class="ct-form__actions">
						<StudioButton v-if="editor.record && detailRoute" icon="Eye" @click="previewRecord">Preview page</StudioButton>
						<StudioButton v-if="editor.record && list && list.can_delete" variant="ghost" icon="Trash2" @click="Object.assign(remove, { open: true, error: '' })">Delete</StudioButton>
						<StudioButton v-if="canEdit" type="submit" variant="primary" :disabled="editor.saving">{{ editor.saving ? "Saving…" : editor.record ? "Save" : "Create" }}</StudioButton>
					</div>
				</form>
			</template>
		</StudioDialog>

		<!-- image picker -->
		<StudioDialog :open="picker.open" title="Choose an image" subtitle="From the media library" width="760px" @close="picker.open = false">
			<label class="ct-search ct-search--picker">
				<StudioIcon name="Search" :size="16" />
				<span class="stu-sr-only">Search images</span>
				<input type="search" dir="auto" v-model="picker.search" placeholder="Search by name or description" @input="loadPicker" />
			</label>
			<p v-if="picker.error" class="ct-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ picker.error }}</p>
			<p v-else-if="!picker.loading && !picker.assets.length" class="ct-muted ct-picker-empty">No images. Upload them in the media library first.</p>
			<ul class="ct-picker" :aria-busy="picker.loading ? 'true' : undefined">
				<li v-for="a in picker.assets" :key="a.name">
					<button type="button" @click="choose(a)">
						<img v-if="a.thumb" :src="a.thumb" alt="" loading="lazy" />
						<span>{{ a.title }}</span>
						<small>{{ a.width }} × {{ a.height }} · {{ fileSize(a.bytes) }}</small>
					</button>
				</li>
			</ul>
			<template #footer>
				<StudioButton to="/media" icon="Image" @click="picker.open = false">Open the media library</StudioButton>
				<StudioButton @click="picker.open = false">Cancel</StudioButton>
			</template>
		</StudioDialog>

		<StudioDialog :open="remove.open" title="Delete this record?" width="440px" @close="remove.open = false">
			<p class="ct-dialog-text">It disappears from drafts now. The live website keeps it until you publish again.</p>
			<p v-if="remove.error" class="ct-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ remove.error }}</p>
			<template #footer>
				<StudioButton @click="remove.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="remove.busy" @click="confirmRemove">{{ remove.busy ? "Deleting…" : "Delete record" }}</StudioButton>
			</template>
		</StudioDialog>

		<StudioDialog :open="detailPage.open" title="Create a detail page" width="500px" @close="detailPage.open = false">
			<p class="ct-dialog-text">Studio makes a draft page with your home page's header and footer around the record's details. Each approved record is published at this address, with <span class="stu-mono">{slug}</span> replaced by its slug.</p>
			<StudioField v-model="detailPage.route" label="Address" mono hint="For example /services/{slug}" />
			<p v-if="detailPage.error" class="ct-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ detailPage.error }}</p>
			<template #footer>
				<StudioButton @click="detailPage.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="detailPage.busy" @click="createDetailPage">{{ detailPage.busy ? "Creating…" : "Create page" }}</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.ct-head h1 {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.ct-lead {
	margin-top: 8px;
	max-width: 700px;
	font-size: 16px;
	color: var(--stu-text-2);
}
.ct-notice {
	margin-top: 20px;
	display: flex;
	gap: 8px;
	align-items: center;
	padding: 10px 14px;
	border-radius: 10px;
	background: var(--stu-success-bg);
	color: var(--stu-success);
	font-weight: 600;
	font-size: 14px;
}
.ct-error {
	margin-top: 24px;
	display: flex;
	gap: 12px;
	align-items: flex-start;
	padding: 16px 18px;
	border-radius: 12px;
	background: var(--stu-error-bg);
	color: var(--stu-error);
}
.ct-error > div {
	flex: 1;
}
.ct-error p {
	color: var(--stu-navy);
	font-size: 13px;
	margin-top: 4px;
}
.ct-start {
	margin-top: 24px;
}
.ct-std {
	margin: 14px auto 0;
	padding: 0;
	list-style: none;
	display: grid;
	gap: 8px;
	max-width: 520px;
	text-align: left;
}
.ct-std li {
	display: grid;
	gap: 2px;
	padding: 10px 14px;
	border: 1px solid var(--stu-border);
	border-radius: 10px;
	background: var(--stu-frost);
	font-size: 13.5px;
}
.ct-std span {
	color: var(--stu-text-2);
}
.ct-layout {
	margin-top: 24px;
	display: grid;
	grid-template-columns: 240px minmax(0, 1fr);
	gap: 20px;
	align-items: start;
}
.ct-label {
	font-size: 12px;
	font-weight: 700;
	letter-spacing: 0.06em;
	text-transform: uppercase;
	color: var(--stu-text-2);
	margin-bottom: 8px;
}
.ct-collections ul {
	list-style: none;
	margin: 0;
	padding: 0;
	display: grid;
	gap: 4px;
}
.ct-collections button {
	width: 100%;
	display: grid;
	gap: 2px;
	padding: 10px 12px;
	border: 1px solid transparent;
	border-radius: 10px;
	background: transparent;
	text-align: left;
	cursor: pointer;
	font-family: var(--stu-font-ui);
}
.ct-collections button:hover {
	background: var(--stu-frost);
}
.ct-collections button.is-on {
	background: var(--stu-canvas);
	border-color: var(--stu-border);
	box-shadow: var(--stu-shadow-sm);
}
.ct-collections button.is-on .ct-collections__name {
	color: var(--stu-action);
}
.ct-collections button:focus-visible {
	outline: 2px solid var(--stu-focus);
	outline-offset: 1px;
}
.ct-collections__name {
	font-weight: 700;
	font-size: 14px;
	color: var(--stu-navy);
}
.ct-collections__count {
	font-size: 12.5px;
	color: var(--stu-text-2);
}
.ct-more {
	margin-top: 14px;
	display: grid;
	gap: 8px;
	justify-items: start;
}
.ct-records__head {
	display: flex;
	justify-content: space-between;
	align-items: flex-start;
	gap: 16px;
	padding: 20px 24px 0;
	flex-wrap: wrap;
}
.ct-records__head h2 {
	font-size: var(--stu-title-section);
	font-weight: 800;
	color: var(--stu-navy);
}
.ct-muted {
	color: var(--stu-text-2);
	font-size: 13.5px;
	margin-top: 4px;
}
.ct-route {
	margin-top: 10px;
	display: flex;
	align-items: center;
	gap: 8px;
	flex-wrap: wrap;
	font-size: 13px;
	color: var(--stu-text-2);
}
.ct-toolbar {
	display: flex;
	gap: 12px;
	align-items: center;
	flex-wrap: wrap;
	padding: 16px 24px;
}
.ct-tabs {
	display: inline-flex;
	padding: 3px;
	border-radius: 10px;
	background: var(--stu-frost);
	border: 1px solid var(--stu-border);
	flex-wrap: wrap;
}
.ct-tabs button {
	display: inline-flex;
	align-items: center;
	gap: 6px;
	height: 32px;
	padding: 0 12px;
	border: 0;
	border-radius: 8px;
	background: transparent;
	font: 600 13px var(--stu-font-ui);
	color: var(--stu-text-2);
	cursor: pointer;
}
.ct-tabs button.is-on {
	background: var(--stu-canvas);
	color: var(--stu-navy);
	box-shadow: var(--stu-shadow-sm);
}
.ct-tabs button:focus-visible {
	outline: 2px solid var(--stu-focus);
}
.ct-count {
	min-width: 18px;
	height: 18px;
	padding: 0 5px;
	border-radius: 9px;
	background: var(--stu-border);
	font-size: 11.5px;
	line-height: 18px;
	text-align: center;
}
.ct-search {
	flex: 1 1 220px;
	max-width: 340px;
	display: flex;
	align-items: center;
	gap: 8px;
	height: 38px;
	padding: 0 12px;
	border: 1px solid var(--stu-border);
	border-radius: 10px;
	background: var(--stu-canvas);
	color: var(--stu-text-2);
}
.ct-search:focus-within {
	border-color: var(--stu-action);
	box-shadow: 0 0 0 3px var(--stu-tint);
}
.ct-search input {
	flex: 1;
	min-width: 0;
	border: 0;
	outline: 0;
	background: transparent;
	font: 400 14px var(--stu-font-ui);
	color: var(--stu-navy);
}
.ct-search--picker {
	max-width: none;
	margin-bottom: 14px;
}
.ct-table-wrap {
	overflow-x: auto;
}
.ct-table {
	width: 100%;
	border-collapse: collapse;
	font-size: 14px;
}
.ct-table th {
	text-align: left;
	padding: 10px 24px;
	font-size: 12px;
	font-weight: 700;
	letter-spacing: 0.04em;
	text-transform: uppercase;
	color: var(--stu-text-2);
	background: var(--stu-frost);
	border-top: 1px solid var(--stu-border);
	border-bottom: 1px solid var(--stu-border);
}
.ct-table td {
	padding: 10px 24px;
	border-bottom: 1px solid var(--stu-border);
	vertical-align: middle;
}
.ct-table td :deep(.stu-badge) {
	margin: 2px 4px 2px 0;
}
.ct-table tr:last-child td {
	border-bottom: 0;
}
.ct-table .num {
	text-align: right;
}
.ct-row {
	display: flex;
	align-items: center;
	gap: 12px;
	padding: 0;
	border: 0;
	background: transparent;
	text-align: left;
	cursor: pointer;
	font: inherit;
	color: var(--stu-navy);
}
.ct-row:hover b {
	color: var(--stu-action);
	text-decoration: underline;
}
.ct-row:focus-visible {
	outline: 2px solid var(--stu-focus);
	outline-offset: 3px;
	border-radius: 6px;
}
.ct-row b {
	display: block;
}
.ct-slug {
	display: block;
	font-size: 12px;
	color: var(--stu-text-2);
}
.ct-thumb {
	flex: 0 0 44px;
	width: 44px;
	height: 44px;
	border-radius: 8px;
	overflow: hidden;
	display: grid;
	place-items: center;
	background: var(--stu-frost);
	color: var(--stu-text-3);
	border: 1px solid var(--stu-border);
}
.ct-thumb img {
	width: 100%;
	height: 100%;
	object-fit: contain;
}
.ct-when {
	color: var(--stu-text-2);
	font-size: 13px;
	white-space: nowrap;
}
.ct-none {
	text-align: center;
	color: var(--stu-text-2);
	padding: 28px !important;
}
.ct-form {
	display: grid;
	gap: 14px;
}
.ct-form :deep(.stu-field + .stu-field) {
	margin-top: 0;
}
.ct-two {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 12px;
}
.ct-form__section {
	margin-top: 8px;
	padding-top: 16px;
	border-top: 1px solid var(--stu-border);
	font-size: 14px;
	font-weight: 700;
	color: var(--stu-navy);
}
.ct-form__actions {
	display: flex;
	justify-content: flex-end;
	gap: 8px;
	flex-wrap: wrap;
	margin-top: 8px;
}
.ct-image__label {
	font-size: 13.5px;
	font-weight: 600;
	color: var(--stu-navy);
	margin-bottom: 6px;
}
.ct-image__row {
	display: flex;
	gap: 14px;
	align-items: flex-start;
}
.ct-image__thumb {
	flex: 0 0 96px;
	width: 96px;
	height: 72px;
	border-radius: 10px;
	overflow: hidden;
	display: grid;
	place-items: center;
	background: var(--stu-frost);
	border: 1px solid var(--stu-border);
	color: var(--stu-text-3);
}
.ct-image__thumb img {
	width: 100%;
	height: 100%;
	object-fit: contain;
}
.ct-image__info {
	display: grid;
	gap: 4px;
	font-size: 13.5px;
	color: var(--stu-navy);
}
.ct-image__actions {
	display: flex;
	gap: 6px;
	margin-top: 4px;
}
.ct-warn {
	color: var(--stu-warning);
	font-size: 12.5px;
}
.ct-picker {
	list-style: none;
	margin: 0;
	padding: 0;
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
	gap: 12px;
	max-height: 56vh;
	overflow: auto;
}
.ct-picker button {
	width: 100%;
	display: grid;
	gap: 4px;
	padding: 0 0 10px;
	border: 1px solid var(--stu-border);
	border-radius: 12px;
	background: var(--stu-canvas);
	overflow: hidden;
	cursor: pointer;
	text-align: left;
	font: inherit;
}
.ct-picker button:hover,
.ct-picker button:focus-visible {
	border-color: var(--stu-action);
	outline: none;
	box-shadow: 0 0 0 3px var(--stu-tint);
}
.ct-picker img {
	width: 100%;
	aspect-ratio: 4 / 3;
	object-fit: contain;
	padding: 8px;
	box-sizing: border-box;
	background: var(--stu-frost);
}
.ct-picker span {
	padding: 0 10px;
	font-weight: 600;
	font-size: 13px;
	color: var(--stu-navy);
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
}
.ct-picker small {
	padding: 0 10px;
	color: var(--stu-text-2);
	font-size: 12px;
}
.ct-picker-empty {
	padding: 24px 0;
	text-align: center;
}
.ct-small {
	display: flex;
	gap: 6px;
	align-items: center;
	justify-content: center;
	color: var(--stu-text-2);
	font-size: 12.5px;
}
.ct-more .ct-small {
	justify-content: flex-start;
}
.ct-inline-error,
.ct-dialog-error {
	margin: 10px 0;
	display: flex;
	gap: 7px;
	align-items: center;
	flex-wrap: wrap;
	color: var(--stu-error);
	font-size: 13px;
}
.ct-dialog-text {
	color: var(--stu-text-2);
	font-size: 14px;
	line-height: 1.6;
	margin-bottom: 14px;
}
@media (max-width: 900px) {
	.ct-layout {
		grid-template-columns: minmax(0, 1fr);
	}
	.ct-collections ul {
		display: flex;
		gap: 6px;
		overflow-x: auto;
		padding-bottom: 4px;
	}
	.ct-collections li {
		flex: 0 0 auto;
	}
}
@media (max-width: 640px) {
	.ct-records__head,
	.ct-toolbar {
		padding-left: 16px;
		padding-right: 16px;
	}
	.ct-table th,
	.ct-table td {
		padding: 10px 12px;
	}
	.ct-table th:nth-child(3),
	.ct-table td:nth-child(3),
	.ct-table th:nth-child(4),
	.ct-table td:nth-child(4) {
		display: none;
	}
	.ct-two {
		grid-template-columns: 1fr;
	}
}
.ct-new { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; }
</style>
