<script setup>
// Media library: upload, describe, replace, archive and delete images. Everything shown here is private:
// thumbnails come from /studio-preview/media (Studio login only); publishing copies the sizes a page uses
// to public, content-addressed files. Every action is checked again on the server.
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { fileSize, timeAgo } from "@/lib/format";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const ACCEPT = "image/jpeg,image/png,image/webp,image/gif,image/svg+xml,.svg";
const sizeOf = (a) => (a.vector ? "SVG, sharp at any size" : `${a.width} × ${a.height}`);
const state = ref(null);
const loading = ref(true);
const loadError = ref("");
const notice = ref("");
const filter = reactive({ status: "active", search: "" });
const fileInput = ref(null);
const replaceInput = ref(null);
const dragging = ref(false);
const upload = reactive({ busy: false, failed: [], notes: [] });

async function load() {
	loading.value = true;
	loadError.value = "";
	try {
		state.value = await call("abenext_studio.api.media.list_assets", { status: filter.status, search: filter.search });
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}
onMounted(load);

let searchTimer = null;
function onSearch(v) {
	filter.search = v;
	clearTimeout(searchTimer);
	searchTimer = setTimeout(load, 300);
}
function setStatus(s) {
	filter.status = s;
	load();
}

function flash(msg) {
	notice.value = msg;
	setTimeout(() => {
		if (notice.value === msg) notice.value = "";
	}, 6000);
}

const usage = computed(() => {
	const s = state.value;
	if (!s || !s.quota_bytes) return null;
	return Math.min(100, Math.round((s.used_bytes / s.quota_bytes) * 100));
});

/* ---------------- upload ---------------- */
function chooseFiles() {
	fileInput.value && fileInput.value.click();
}
async function sendFiles(list) {
	const files = Array.from(list || []).slice(0, 10);
	if (!files.length) return;
	upload.busy = true;
	upload.failed = [];
	upload.notes = [];
	const form = new FormData();
	for (const f of files) form.append("file", f, f.name);
	try {
		const r = await call("abenext_studio.api.media.upload", form, { http: "POST" });
		upload.failed = r.failed;
		upload.notes = r.created.filter((a) => a.note).map((a) => ({ title: a.title, note: a.note }));
		await load();
		if (r.created.length) flash(`${r.created.length} image${r.created.length === 1 ? "" : "s"} added. Add alternative text so they can be published.`);
	} catch (e) {
		upload.failed = [{ file: files.length === 1 ? files[0].name : `${files.length} files`, message: e.message }];
	} finally {
		upload.busy = false;
		if (fileInput.value) fileInput.value.value = "";
	}
}
function onDrop(e) {
	dragging.value = false;
	if (state.value && state.value.can_upload) sendFiles(e.dataTransfer && e.dataTransfer.files);
}

/* ---------------- details drawer ---------------- */
const detail = reactive({ open: false, asset: null, form: {}, saving: false, error: "", busy: "" });
const FIELDS = ["title", "alt", "caption", "credit", "licence_ref", "is_illustrative", "redistributable"];

async function openAsset(a) {
	Object.assign(detail, { open: true, asset: a, error: "", busy: "", form: pickForm(a) });
	try {
		const full = await call("abenext_studio.api.media.get_asset", { name: a.name });
		detail.asset = full;
		detail.form = pickForm(full);
	} catch (e) {
		detail.error = e.message;
	}
}
function pickForm(a) {
	const f = {};
	for (const k of FIELDS) f[k] = a[k];
	return f;
}
const dirty = computed(() => detail.asset && FIELDS.some((k) => detail.form[k] !== detail.asset[k]));
const largest = computed(() => {
	const sizes = (detail.asset && detail.asset.sizes) || [];
	const fit = sizes.filter((s) => s.width <= 960);
	return (fit.length ? fit[fit.length - 1] : sizes[0]) || null;
});

async function saveDetails() {
	detail.saving = true;
	detail.error = "";
	const changes = {};
	for (const k of FIELDS) if (detail.form[k] !== detail.asset[k]) changes[k] = detail.form[k];
	try {
		detail.asset = await call("abenext_studio.api.media.update_asset", { name: detail.asset.name, changes }, { http: "POST" });
		detail.form = pickForm(detail.asset);
		await load();
		flash("Image details saved.");
	} catch (e) {
		detail.error = e.message;
	} finally {
		detail.saving = false;
	}
}

async function act(method, done) {
	detail.busy = method;
	detail.error = "";
	try {
		const r = await call(`abenext_studio.api.media.${method}`, { name: detail.asset.name }, { http: "POST" });
		if (r && r.name) {
			detail.asset = r;
			detail.form = pickForm(r);
		}
		await load();
		flash(done);
	} catch (e) {
		detail.error = e.message;
	} finally {
		detail.busy = "";
	}
}

function chooseReplacement() {
	replaceInput.value && replaceInput.value.click();
}
async function onReplace(e) {
	const file = e.target.files && e.target.files[0];
	if (!file) return;
	const form = new FormData();
	form.append("name", detail.asset.name);
	form.append("file", file, file.name);
	detail.busy = "replace";
	detail.error = "";
	try {
		detail.asset = await call("abenext_studio.api.media.replace_asset", form, { http: "POST" });
		detail.form = pickForm(detail.asset);
		await load();
		flash("Image replaced. Drafts show it now; the live website changes when you publish.");
	} catch (err) {
		detail.error = err.message;
	} finally {
		detail.busy = "";
		e.target.value = "";
	}
}

const del = reactive({ open: false, busy: false, error: "" });
async function confirmDelete() {
	del.busy = true;
	del.error = "";
	try {
		await call("abenext_studio.api.media.delete_asset", { name: detail.asset.name }, { http: "POST" });
		del.open = false;
		detail.open = false;
		await load();
		flash("Image deleted.");
	} catch (e) {
		del.error = e.message;
	} finally {
		del.busy = false;
	}
}

const refs = computed(() => (detail.asset && detail.asset.references) || null);
const inUse = computed(() => refs.value && refs.value.pages.length + refs.value.records.length + refs.value.publications.length > 0);
</script>

<template>
	<div @dragover.prevent="dragging = !!(state && state.can_upload)" @dragleave.self="dragging = false" @drop.prevent="onDrop">
		<header class="ml-head">
			<div>
				<p class="stu-eyebrow">Design & content</p>
				<h1>Media library</h1>
				<p class="ml-lead">Images for your pages and collections. They stay private until a published page uses them; then Studio publishes optimised copies.</p>
			</div>
			<div v-if="state && state.can_upload" class="ml-head__actions">
				<input ref="fileInput" class="stu-sr-only" type="file" :accept="ACCEPT" multiple tabindex="-1" aria-hidden="true" @change="sendFiles($event.target.files)" />
				<StudioButton variant="primary" icon="Upload" :disabled="upload.busy" @click="chooseFiles">{{ upload.busy ? "Uploading…" : "Upload images" }}</StudioButton>
			</div>
		</header>

		<p v-if="notice" class="ml-notice" role="status"><StudioIcon name="Check" :size="16" />{{ notice }}</p>
		<p v-for="(n, i) in upload.notes" :key="'n' + i" class="ml-note" role="status"><StudioIcon name="Info" :size="16" /><span><b>{{ n.title }}</b> was added. {{ n.note }}</span></p>
		<div v-if="upload.failed.length" class="ml-failed" role="alert">
			<p><StudioIcon name="CircleAlert" :size="16" /><b>{{ upload.failed.length }} file{{ upload.failed.length === 1 ? "" : "s" }} couldn't be added</b></p>
			<ul>
				<li v-for="(f, i) in upload.failed" :key="i"><span class="stu-mono">{{ f.file }}</span>: {{ f.message }}</li>
			</ul>
		</div>

		<div v-if="loadError" class="ml-error" role="alert">
			<StudioIcon name="CircleAlert" :size="18" />
			<div><b>We couldn't load the media library.</b><p>{{ loadError }}</p></div>
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>

		<template v-else>
			<div class="ml-toolbar">
				<div class="ml-tabs" role="group" aria-label="Show">
					<button type="button" :class="{ 'is-on': filter.status === 'active' }" :aria-pressed="filter.status === 'active'" @click="setStatus('active')">In use and ready</button>
					<button type="button" :class="{ 'is-on': filter.status === 'archived' }" :aria-pressed="filter.status === 'archived'" @click="setStatus('archived')">
						Archived<span v-if="state && state.archived_count" class="ml-count">{{ state.archived_count }}</span>
					</button>
				</div>
				<label class="ml-search">
					<StudioIcon name="Search" :size="16" />
					<span class="stu-sr-only">Search images</span>
					<input type="search" dir="auto" :value="filter.search" placeholder="Search by name or description" @input="onSearch($event.target.value)" />
				</label>
				<p v-if="state" class="ml-usage">
					<span>{{ fileSize(state.used_bytes) }}<template v-if="state.quota_bytes"> of {{ fileSize(state.quota_bytes) }}</template> used</span>
					<span v-if="usage !== null" class="ml-meter" role="meter" :aria-valuenow="usage" aria-valuemin="0" aria-valuemax="100" aria-label="Storage used"><i :style="{ width: usage + '%' }"></i></span>
				</p>
			</div>

			<div v-if="loading && !state" class="ml-grid" aria-busy="true">
				<span v-for="i in 8" :key="i" class="stu-skeleton ml-skel"></span>
			</div>

			<div v-else-if="state && !state.assets.length" class="ml-empty" :class="{ 'is-drop': dragging }">
				<StudioEmptyState icon="Image" :title="filter.status === 'archived' ? 'No archived images' : filter.search ? 'No images match' : 'No images yet'">
					<p v-if="filter.status === 'archived'">Archived images are hidden from pickers. Archive an image from its details.</p>
					<p v-else-if="filter.search">Try another word, or clear the search.</p>
					<p v-else>Upload JPEG, PNG, WebP or GIF images up to {{ fileSize(state.max_upload_bytes) }}, or SVG drawings such as logos up to 1 MB. Studio removes hidden data such as camera and location details from every published copy.</p>
					<template v-if="state.can_upload && filter.status === 'active' && !filter.search" #actions>
						<StudioButton variant="primary" icon="Upload" @click="chooseFiles">Upload images</StudioButton>
					</template>
				</StudioEmptyState>
			</div>

			<ul v-else-if="state" class="ml-grid" :class="{ 'is-drop': dragging }" aria-label="Images">
				<li v-for="a in state.assets" :key="a.name">
					<button type="button" class="ml-tile" :aria-label="`${a.title}, ${a.vector ? 'SVG' : `${a.width} by ${a.height}`}${a.alt ? '' : ', no alternative text'}`" @click="openAsset(a)">
						<span class="ml-tile__img"><img v-if="a.thumb" :src="a.thumb" alt="" loading="lazy" /></span>
						<span class="ml-tile__body">
							<span class="ml-tile__title">{{ a.title }}</span>
							<span class="ml-tile__meta">{{ sizeOf(a) }} · {{ fileSize(a.bytes) }}</span>
							<span class="ml-tile__badges">
								<StudioBadge v-if="a.status === 'Archived'" tone="neutral">Archived</StudioBadge>
								<StudioBadge v-else-if="!a.alt" tone="warning">Needs alternative text</StudioBadge>
								<StudioBadge v-if="a.is_illustrative" tone="info">Illustrative</StudioBadge>
							</span>
						</span>
					</button>
				</li>
			</ul>
			<p v-if="state && state.can_upload && state.assets.length" class="ml-hint"><StudioIcon name="Info" :size="14" /> You can also drop images anywhere on this page.</p>
		</template>

		<StudioDialog :open="detail.open" variant="drawer" :title="detail.asset ? detail.asset.title : 'Image'" :subtitle="detail.asset ? `${sizeOf(detail.asset)} · ${fileSize(detail.asset.bytes)}` : null" width="520px" @close="detail.open = false">
			<template v-if="detail.asset">
				<div class="ml-preview">
					<img v-if="largest" :src="largest.url" :alt="detail.asset.alt || ''" />
				</div>
				<p v-if="detail.error" class="ml-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ detail.error }}</p>

				<form class="ml-form" @submit.prevent="saveDetails">
					<StudioField v-model="detail.form.title" label="Name" :maxlength="140" required />
					<StudioField v-model="detail.form.alt" label="Alternative text" type="textarea" :maxlength="250" :recommended="125"
						hint="Describe what the image shows for people who can't see it. Required before a published page can use it, unless the section marks it as decorative." />
					<StudioField v-model="detail.form.caption" label="Caption" type="textarea" :maxlength="500" />
					<div class="ml-two">
						<StudioField v-model="detail.form.credit" label="Credit" :maxlength="140" placeholder="e.g. Photo: Jane Doe" />
						<StudioField v-model="detail.form.licence_ref" label="Licence" :maxlength="140" placeholder="e.g. Own photo" />
					</div>
					<StudioField v-model="detail.form.is_illustrative" label="Illustrative image" type="toggle" hint="Shown with an “Illustrative image” note where sections display credits." />
					<StudioField v-model="detail.form.redistributable" label="Can be included in template exports" type="toggle" />
					<div class="ml-form__actions">
						<StudioButton type="submit" variant="primary" :disabled="!dirty || detail.saving">{{ detail.saving ? "Saving…" : "Save details" }}</StudioButton>
					</div>
				</form>

				<section class="ml-section">
					<h3>Used in</h3>
					<p v-if="!refs" class="ml-muted">Checking…</p>
					<template v-else>
						<p v-if="!inUse" class="ml-muted">Not used by any page, record or retained publication.</p>
						<ul v-else class="ml-refs">
							<li v-for="p in refs.pages" :key="'p' + p.name"><StudioIcon name="FileText" :size="14" />{{ p.title }} <span class="stu-mono">{{ p.route }}</span></li>
							<li v-for="r in refs.records" :key="'r' + r.name"><StudioIcon name="Database" :size="14" />{{ r.collection }}: {{ r.title }}</li>
							<li v-for="p in refs.publications" :key="'u' + p.name"><StudioIcon name="Globe" :size="14" />Publication #{{ p.seq }} <span class="ml-muted">({{ p.status === "Live" ? "live" : "kept for restoring" }})</span></li>
						</ul>
					</template>
				</section>

				<section class="ml-section">
					<h3>File</h3>
					<dl class="ml-facts">
						<div><dt>Uploaded as</dt><dd class="stu-mono">{{ detail.asset.original_name }}</dd></div>
						<div><dt>Type</dt><dd>{{ detail.asset.mime }}</dd></div>
						<div><dt>Changed</dt><dd>{{ timeAgo(detail.asset.modified) }}</dd></div>
						<div v-if="detail.asset.vector"><dt>Safety</dt><dd>Redrawn by Studio, without scripts or outside links</dd></div>
						<div v-else><dt>Sizes</dt><dd>{{ detail.asset.sizes.map((s) => s.width).join(", ") }} px, WebP</dd></div>
					</dl>
					<StudioButton v-if="detail.asset.original" size="sm" icon="Download" :href="detail.asset.original" target="_blank" rel="noopener">Download original</StudioButton>
				</section>

				<section v-if="detail.asset.can_organise" class="ml-section">
					<h3>Manage</h3>
					<input ref="replaceInput" class="stu-sr-only" type="file" :accept="ACCEPT" tabindex="-1" aria-hidden="true" @change="onReplace" />
					<div class="ml-manage">
						<StudioButton size="sm" icon="RefreshCw" :disabled="!!detail.busy" @click="chooseReplacement">{{ detail.busy === "replace" ? "Replacing…" : "Replace image" }}</StudioButton>
						<StudioButton v-if="detail.asset.status !== 'Archived'" size="sm" icon="Archive" :disabled="!!detail.busy" @click="act('archive_asset', 'Image archived. Pages that use it can’t be published until you choose another image.')">Archive</StudioButton>
						<StudioButton v-else size="sm" icon="ArchiveRestore" :disabled="!!detail.busy" @click="act('restore_asset', 'Image restored.')">Restore</StudioButton>
						<StudioButton size="sm" variant="ghost" icon="Trash2" :disabled="!!detail.busy || inUse" @click="Object.assign(del, { open: true, error: '' })">Delete</StudioButton>
					</div>
					<p v-if="inUse" class="ml-muted ml-small">Images in use can't be deleted. Replace or archive it instead.</p>
				</section>
			</template>
		</StudioDialog>

		<StudioDialog :open="del.open" title="Delete this image?" width="440px" @close="del.open = false">
			<p class="ml-dialog-text">The original and every size are removed from the media library. This can't be undone.</p>
			<p v-if="del.error" class="ml-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ del.error }}</p>
			<template #footer>
				<StudioButton @click="del.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="del.busy" @click="confirmDelete">{{ del.busy ? "Deleting…" : "Delete image" }}</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.ml-head {
	display: flex;
	align-items: flex-end;
	justify-content: space-between;
	gap: 20px;
	flex-wrap: wrap;
}
.ml-head h1 {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.ml-lead {
	margin-top: 8px;
	max-width: 680px;
	font-size: 16px;
	color: var(--stu-text-2);
}
.ml-notice {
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
.ml-failed,
.ml-error {
	margin-top: 20px;
	padding: 14px 16px;
	border-radius: 12px;
	background: var(--stu-error-bg);
	color: var(--stu-error);
	font-size: 14px;
}
.ml-failed p {
	display: flex;
	gap: 8px;
	align-items: center;
}
.ml-failed ul {
	margin: 8px 0 0 24px;
	color: var(--stu-navy);
	font-size: 13px;
	display: grid;
	gap: 4px;
}
.ml-error {
	display: flex;
	gap: 12px;
	align-items: flex-start;
}
.ml-error > div {
	flex: 1;
}
.ml-error p {
	color: var(--stu-navy);
	font-size: 13px;
	margin-top: 4px;
}
.ml-toolbar {
	margin-top: 24px;
	display: flex;
	align-items: center;
	gap: 14px;
	flex-wrap: wrap;
}
.ml-tabs {
	display: inline-flex;
	padding: 3px;
	border-radius: 10px;
	background: var(--stu-frost);
	border: 1px solid var(--stu-border);
}
.ml-tabs button {
	display: inline-flex;
	align-items: center;
	gap: 6px;
	height: 34px;
	padding: 0 14px;
	border: 0;
	border-radius: 8px;
	background: transparent;
	font: 600 13.5px var(--stu-font-ui);
	color: var(--stu-text-2);
	cursor: pointer;
}
.ml-tabs button.is-on {
	background: var(--stu-canvas);
	color: var(--stu-navy);
	box-shadow: var(--stu-shadow-sm);
}
.ml-tabs button:focus-visible {
	outline: 2px solid var(--stu-focus);
	outline-offset: 1px;
}
.ml-count {
	min-width: 20px;
	height: 20px;
	padding: 0 6px;
	border-radius: 10px;
	background: var(--stu-border);
	font-size: 12px;
	line-height: 20px;
}
.ml-search {
	flex: 1 1 260px;
	max-width: 380px;
	display: flex;
	align-items: center;
	gap: 8px;
	height: 40px;
	padding: 0 12px;
	border: 1px solid var(--stu-border);
	border-radius: 10px;
	background: var(--stu-canvas);
	color: var(--stu-text-2);
}
.ml-search:focus-within {
	border-color: var(--stu-action);
	box-shadow: 0 0 0 3px var(--stu-tint);
}
.ml-search input {
	flex: 1;
	min-width: 0;
	border: 0;
	outline: 0;
	background: transparent;
	font: 400 14px var(--stu-font-ui);
	color: var(--stu-navy);
}
.ml-usage {
	margin-left: auto;
	display: flex;
	align-items: center;
	gap: 10px;
	font-size: 13px;
	color: var(--stu-text-2);
}
.ml-meter {
	width: 120px;
	height: 6px;
	border-radius: 3px;
	background: var(--stu-border);
	overflow: hidden;
}
.ml-meter i {
	display: block;
	height: 100%;
	background: var(--stu-action);
	border-radius: inherit;
}
.ml-grid {
	margin: 20px 0 0;
	padding: 0;
	list-style: none;
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
	gap: 16px;
	border-radius: 16px;
	transition: box-shadow 160ms ease;
}
.ml-grid.is-drop,
.ml-empty.is-drop {
	box-shadow: 0 0 0 3px var(--stu-tint), 0 0 0 4px var(--stu-action);
}
.ml-skel {
	height: 220px;
	border-radius: 14px;
}
.ml-tile {
	width: 100%;
	display: flex;
	flex-direction: column;
	padding: 0;
	border: 1px solid var(--stu-border);
	border-radius: 14px;
	background: var(--stu-canvas);
	text-align: left;
	cursor: pointer;
	overflow: hidden;
	box-shadow: var(--stu-shadow-sm);
	transition: transform 180ms ease, box-shadow 180ms ease, border-color 180ms ease;
}
.ml-tile:hover {
	transform: translateY(-2px);
	box-shadow: var(--stu-shadow-md);
	border-color: var(--stu-border-strong, var(--stu-border));
}
.ml-tile:focus-visible {
	outline: 2px solid var(--stu-focus);
	outline-offset: 2px;
}
@media (prefers-reduced-motion: reduce) {
	.ml-tile,
	.ml-tile:hover {
		transition: none;
		transform: none;
	}
}
.ml-tile__img {
	display: block;
	aspect-ratio: 4 / 3;
	background: repeating-conic-gradient(var(--stu-frost) 0% 25%, var(--stu-canvas) 0% 50%) 50% / 16px 16px;
}
.ml-tile__img img {
	width: 100%;
	height: 100%;
	object-fit: contain;
	padding: 10px;
	box-sizing: border-box;
	display: block;
}
.ml-tile__body {
	display: grid;
	gap: 4px;
	padding: 12px 14px 14px;
}
.ml-tile__title {
	font-weight: 700;
	font-size: 14px;
	color: var(--stu-navy);
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
}
.ml-tile__meta {
	font-size: 12.5px;
	color: var(--stu-text-2);
}
.ml-tile__badges {
	display: flex;
	gap: 6px;
	flex-wrap: wrap;
	min-height: 24px;
	margin-top: 4px;
}
.ml-empty {
	margin-top: 20px;
	border-radius: 16px;
}
.ml-hint {
	margin-top: 16px;
	display: flex;
	gap: 6px;
	align-items: center;
	font-size: 13px;
	color: var(--stu-text-2);
}
.ml-preview {
	border-radius: 12px;
	overflow: hidden;
	background: repeating-conic-gradient(var(--stu-frost) 0% 25%, var(--stu-canvas) 0% 50%) 50% / 16px 16px;
	border: 1px solid var(--stu-border);
}
.ml-preview img {
	display: block;
	width: 100%;
	max-height: 320px;
	object-fit: contain;
}
.ml-form {
	margin-top: 18px;
	display: grid;
	gap: 14px;
}
.ml-two {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 12px;
}
.ml-form__actions {
	display: flex;
	justify-content: flex-end;
}
.ml-section {
	margin-top: 22px;
	padding-top: 18px;
	border-top: 1px solid var(--stu-border);
	display: grid;
	gap: 10px;
}
.ml-section h3 {
	font-size: 14px;
	font-weight: 700;
	color: var(--stu-navy);
}
.ml-refs {
	list-style: none;
	margin: 0;
	padding: 0;
	display: grid;
	gap: 6px;
	font-size: 13.5px;
	color: var(--stu-navy);
}
.ml-refs li {
	display: flex;
	gap: 8px;
	align-items: center;
	flex-wrap: wrap;
}
.ml-facts {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 10px 16px;
	margin: 0;
	font-size: 13px;
}
.ml-facts dt {
	color: var(--stu-text-2);
	font-size: 12px;
}
.ml-facts dd {
	margin: 2px 0 0;
	color: var(--stu-navy);
	word-break: break-word;
}
.ml-manage {
	display: flex;
	gap: 8px;
	flex-wrap: wrap;
}
.ml-muted {
	color: var(--stu-text-2);
	font-size: 13px;
}
.ml-small {
	font-size: 12.5px;
}
.ml-dialog-text {
	color: var(--stu-text-2);
	font-size: 14px;
	line-height: 1.6;
}
.ml-dialog-error {
	margin-top: 12px;
	display: flex;
	gap: 7px;
	color: var(--stu-error);
	font-size: 13px;
}
@media (max-width: 640px) {
	.ml-usage {
		margin-left: 0;
		width: 100%;
	}
	.ml-grid {
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 12px;
	}
	.ml-two,
	.ml-facts {
		grid-template-columns: 1fr;
	}
}
.ml-note { display: flex; align-items: flex-start; gap: 8px; margin-bottom: 14px; padding: 12px 14px; border: 1px solid var(--stu-border); border-radius: 12px; background: var(--stu-surface); font-size: 14px; line-height: 1.5; }
.ml-note svg { flex: none; margin-top: 2px; }
</style>
