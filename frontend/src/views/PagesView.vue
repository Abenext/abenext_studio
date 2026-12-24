<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { boot, can } from "@/lib/boot";
import { versionTitle } from "@/lib/history";
import { slugify, timeAgo } from "@/lib/format";
import StudioBadge from "@/components/StudioBadge.vue";
import { applyToForm } from "@/lib/ai";
import WriteHelp from "@/components/ai/WriteHelp.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";
import RedirectsCard from "@/components/RedirectsCard.vue";
import ComponentLibrary from "@/components/ComponentLibrary.vue";

const pages = ref([]);
const loading = ref(true);
const loadError = ref("");
const notice = ref("");
const canDesign = computed(() => can("design"));
const canEdit = computed(() => can("edit_content"));

const STATUS_TONE = { Included: "success", Draft: "neutral", Excluded: "warning" };
const STATUS_LABEL = { Included: "In website", Draft: "Draft", Excluded: "Excluded" };
const STATUS_OPTIONS = [
	{ value: "Draft", label: "Draft — not in the website yet" },
	{ value: "Included", label: "Included — published with the website" },
	{ value: "Excluded", label: "Excluded — kept but never published" },
];

async function load() {
	loading.value = true;
	loadError.value = "";
	try {
		pages.value = await call("abenext_studio.api.pages.list_pages");
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}
// Who is in the visual editor, so two people don't open the same page by accident.
const editing = ref({});
let editingTimer = null;
async function loadEditing() {
	clearTimeout(editingTimer);
	if (!document.hidden) editing.value = await call("abenext_studio.api.presence.pages").catch(() => ({}));
	if (!left) editingTimer = setTimeout(loadEditing, 15000);
}
let left = false;
onMounted(() => {
	load();
	loadEditing();
});
onBeforeUnmount(() => {
	left = true;
	clearTimeout(editingTimer);
});

function flash(msg) {
	notice.value = msg;
	setTimeout(() => {
		if (notice.value === msg) notice.value = "";
	}, 4000);
}

/* ---------------- redirects ---------------- */
// When a live page moves or is deleted, the server says which address stops working; one click keeps it alive.
const redirectsCard = ref(null);
const moved = reactive({ from: null, to: null, busy: false, error: "" });
function suggestRedirect(s) {
	if (s && canDesign.value) Object.assign(moved, { from: s.from_path, to: s.to_path, busy: false, error: "" });
}
async function keepAddress() {
	if (!moved.to) {
		redirectsCard.value.open(null, { from_path: moved.from });
		moved.from = null;
		return;
	}
	moved.busy = true;
	moved.error = "";
	try {
		await call("abenext_studio.api.redirects.create_redirect", { from_path: moved.from, to_path: moved.to }, { http: "POST" });
		flash(`Visitors to ${moved.from} will be sent to ${moved.to}. Publish to make it live.`);
		moved.from = null;
		redirectsCard.value.load();
	} catch (e) {
		moved.error = e.message;
	} finally {
		moved.busy = false;
	}
}

/* ---------------- new page ---------------- */
const creating = reactive({ open: false, title: "", route: "", routeTouched: false, status: "Draft", busy: false, error: "", routeMsg: "", routeOk: false });
let routeTimer = null;

function openCreate() {
	Object.assign(creating, { open: true, title: "", route: "", routeTouched: false, status: "Draft", busy: false, error: "", routeMsg: "", routeOk: false });
}
function onTitle(v) {
	if (!creating.routeTouched) creating.route = v ? `/${slugify(v)}` : "";
	scheduleRouteCheck();
}
function onRoute() {
	creating.routeTouched = true;
	scheduleRouteCheck();
}
function scheduleRouteCheck() {
	clearTimeout(routeTimer);
	creating.routeMsg = "";
	creating.routeOk = false;
	if (!creating.route) return;
	routeTimer = setTimeout(async () => {
		try {
			const r = await call("abenext_studio.api.pages.check_page_route", { route: creating.route });
			creating.routeOk = r.ok;
			creating.routeMsg = r.ok ? `${r.route} is available` : r.message;
		} catch (e) {
			creating.routeMsg = "";
		}
	}, 350);
}
async function submitCreate() {
	creating.error = "";
	if (!creating.title.trim()) {
		creating.error = "Give the page a title.";
		return;
	}
	creating.busy = true;
	try {
		const page = await call(
			"abenext_studio.api.pages.create_page",
			{ title: creating.title.trim(), route: creating.route || null, status: creating.status },
			{ http: "POST" }
		);
		creating.open = false;
		await load();
		flash(`“${page.title}” was created at ${page.route}.`);
	} catch (e) {
		creating.error = e.message;
	} finally {
		creating.busy = false;
	}
}

/* ---------------- page settings drawer ---------------- */
const edit = reactive({
	open: false,
	loading: false,
	page: null,
	form: {},
	original: {},
	saving: false,
	state: "idle", // idle | saving | saved | error | conflict
	error: "",
	conflict: null,
	revisions: [],
	savingVersion: false,
	previewUrl: null,
});
let previewTimer = null;
async function loadPreviewLink() {
	clearTimeout(previewTimer);
	if (!edit.page) return;
	try {
		const link = await call("abenext_studio.api.pages.get_preview_link", { name: edit.page.name });
		edit.previewUrl = link.url;
		// Signed links expire; fetch a fresh one shortly before that while the drawer stays open.
		previewTimer = setTimeout(loadPreviewLink, Math.max(60, link.expires_in - 120) * 1000);
	} catch (e) {
		edit.previewUrl = null;
	}
}
const askAi = (task, notes) =>
	call("abenext_studio.api.ai.suggest_search", { page: edit.page.name, task, notes, seo_title: edit.form.seo_title, seo_description: edit.form.seo_description }, { http: "POST" });
const EDIT_FIELDS = ["title", "route", "status", "seo_title", "seo_description", "noindex"];
const dirtyFields = computed(() => EDIT_FIELDS.filter((f) => (edit.form[f] ?? "") !== (edit.original[f] ?? "")));

function fillForm(page) {
	edit.page = page;
	const values = {};
	for (const f of EDIT_FIELDS) values[f] = f === "noindex" ? !!page[f] : page[f] || "";
	edit.form = { ...values };
	edit.original = { ...values };
}
async function openEdit(row) {
	Object.assign(edit, { open: true, loading: true, state: "idle", error: "", conflict: null, revisions: [] });
	try {
		fillForm(await call("abenext_studio.api.pages.get_page", { name: row.name }));
		loadRevisions();
		loadPreviewLink();
	} catch (e) {
		edit.error = e.message;
	} finally {
		edit.loading = false;
	}
}
async function loadRevisions() {
	try {
		edit.revisions = await call("abenext_studio.api.pages.list_revisions", { name: edit.page.name });
	} catch (e) {
		edit.revisions = [];
	}
}
async function saveEdit() {
	if (!dirtyFields.value.length) return;
	const changes = {};
	for (const f of dirtyFields.value) changes[f] = edit.form[f];
	edit.state = "saving";
	edit.error = "";
	try {
		const page = await call(
			"abenext_studio.api.pages.save_page",
			{ name: edit.page.name, base_rev: edit.page.draft_rev, changes },
			{ http: "POST" }
		);
		fillForm(page);
		edit.state = "saved";
		suggestRedirect(page.redirect_suggestion);
		load();
		loadRevisions();
	} catch (e) {
		if (e.type === "conflict" && e.conflict) {
			edit.state = "conflict";
			edit.conflict = e.conflict;
		} else {
			edit.state = "error";
			edit.error = e.message;
		}
	}
}
async function reloadTheirs() {
	const c = edit.conflict.current;
	fillForm({ ...edit.page, ...c, name: edit.page.name, draft_rev: edit.conflict.current_rev });
	edit.conflict = null;
	edit.state = "idle";
	load();
	// The banner (and the focused button) is gone: put focus back on the first field of the drawer.
	await nextTick();
	const first = document.querySelector(".stu-dlg--drawer .stu-field__control");
	first && first.focus();
}
const copied = ref(false);
async function copyMine() {
	const mine = {};
	for (const f of dirtyFields.value) mine[f] = edit.form[f];
	const text = Object.entries(mine)
		.map(([k, v]) => `${k}: ${v}`)
		.join("\n");
	try {
		await navigator.clipboard.writeText(text);
		copied.value = true;
		setTimeout(() => (copied.value = false), 2500);
	} catch (e) {
		/* clipboard blocked: the values stay in the form */
	}
}
async function saveVersion() {
	edit.savingVersion = true;
	try {
		await call("abenext_studio.api.pages.save_version", { name: edit.page.name }, { http: "POST" });
		await loadRevisions();
	} catch (e) {
		edit.error = e.message;
		edit.state = "error";
	} finally {
		edit.savingVersion = false;
	}
}

/* ---------------- restore a saved version ---------------- */
const restoring = reactive({ open: false, rev: null, busy: false, error: "" });
function askRestore(r) {
	Object.assign(restoring, { open: true, rev: r, busy: false, error: "" });
}
async function confirmRestoreVersion() {
	restoring.busy = true;
	restoring.error = "";
	try {
		const page = await call(
			"abenext_studio.api.pages.restore_revision",
			{ name: edit.page.name, revision: restoring.rev.name, base_rev: edit.page.draft_rev },
			{ http: "POST" }
		);
		fillForm(page);
		restoring.open = false;
		edit.state = "idle";
		load();
		loadRevisions();
		flash(`“${page.title}” was restored to revision ${restoring.rev.draft_rev} in the draft. Publish to make it live.`);
	} catch (e) {
		restoring.error = e.type === "conflict" ? "Someone saved this page in the meantime. Close this and reload the page first." : e.message;
	} finally {
		restoring.busy = false;
	}
}

/* ---------------- delete ---------------- */
const del = reactive({ open: false, busy: false, error: "" });
async function confirmDelete() {
	del.busy = true;
	del.error = "";
	try {
		const gone = await call("abenext_studio.api.pages.delete_page", { name: edit.page.name, base_rev: edit.page.draft_rev }, { http: "POST" });
		const title = edit.page.title;
		del.open = false;
		edit.open = false;
		await load();
		flash(`“${title}” was deleted.`);
		suggestRedirect(gone.redirect_suggestion);
	} catch (e) {
		del.error = e.message;
	} finally {
		del.busy = false;
	}
}

/* ---------------- sections ---------------- */
const lib = reactive({ open: false, busyId: null, error: "", page: null });
function openLibrary() {
	lib.page = edit.page;
	lib.error = "";
	edit.open = false;
	lib.open = true;
}
function closeLibrary() {
	lib.open = false;
	if (lib.page) edit.open = true;
}
async function addSection(componentId) {
	lib.busyId = componentId;
	lib.error = "";
	try {
		const r = await call(
			"abenext_studio.api.components.add_section",
			{ page: lib.page.name, base_rev: lib.page.draft_rev, component: componentId },
			{ http: "POST" }
		);
		fillForm(r.page);
		edit.state = "idle";
		lib.open = false;
		edit.open = true;
		load();
		loadRevisions();
		const added = r.page.sections.find((s) => s.section_id === r.section_id);
		flash(`${added ? added.component_name : "Section"} was added to “${r.page.title}”.`);
	} catch (e) {
		lib.error = e.type === "conflict" ? "Someone else saved this page in the meantime. Close this panel to reload it, then try again." : e.message;
	} finally {
		lib.busyId = null;
	}
}

const designLock = "Needs the Website Designer role";
</script>

<template>
	<div>
		<header class="pg-head">
			<div>
				<p class="stu-eyebrow">Workspace</p>
				<h1>Pages</h1>
				<p class="pg-lead">Every page of your website, its address and its search settings.</p>
			</div>
			<StudioButton v-if="boot.website.exists && canDesign" variant="primary" icon="FileText" @click="openCreate">New page</StudioButton>
		</header>

		<p v-if="notice" class="pg-notice" role="status"><StudioIcon name="Check" :size="16" />{{ notice }}</p>

		<div v-if="moved.from && !edit.open" class="pg-moved" role="status">
			<StudioIcon name="Info" :size="18" />
			<div>
				<b><span class="stu-mono">{{ moved.from }}</span> stops working with the next publication.</b>
				<p>Links to it, including search results, will show “Page not found” unless you add a redirect.</p>
				<p v-if="moved.error" class="pg-form-error" role="alert">{{ moved.error }}</p>
			</div>
			<StudioButton size="sm" variant="primary" :disabled="moved.busy" @click="keepAddress">{{ moved.to ? `Redirect to ${moved.to}` : "Add a redirect" }}</StudioButton>
			<StudioButton size="sm" @click="moved.from = null">Dismiss</StudioButton>
		</div>

		<StudioCard v-if="!boot.website.exists" class="pg-card">
			<StudioEmptyState icon="FileText" title="Your website doesn't exist yet">
				<p>Pages appear here once a Studio website has been created for this site.</p>
			</StudioEmptyState>
		</StudioCard>

		<StudioCard v-else :padded="false" class="pg-card">
			<div v-if="loadError" class="pg-error" role="alert">
				<StudioIcon name="CircleAlert" :size="18" />
				<div>
					<b>We couldn't load your pages.</b>
					<p>{{ loadError }}</p>
				</div>
				<StudioButton size="sm" @click="load">Try again</StudioButton>
			</div>
			<table v-else class="pg-table">
				<caption class="stu-sr-only">
					Website pages
				</caption>
				<thead>
					<tr>
						<th scope="col">Page</th>
						<th scope="col">Address</th>
						<th scope="col">Status</th>
						<th scope="col" class="num">Sections</th>
						<th scope="col">Last edited</th>
						<th scope="col"><span class="stu-sr-only">Actions</span></th>
					</tr>
				</thead>
				<tbody v-if="loading" aria-busy="true">
					<tr v-for="n in 3" :key="n">
						<td><span class="stu-skeleton" style="width: 140px; height: 14px"></span></td>
						<td><span class="stu-skeleton" style="width: 90px; height: 12px"></span></td>
						<td><span class="stu-skeleton" style="width: 70px; height: 22px"></span></td>
						<td><span class="stu-skeleton" style="width: 24px; height: 12px; margin-left: auto"></span></td>
						<td><span class="stu-skeleton" style="width: 120px; height: 12px"></span></td>
						<td></td>
					</tr>
				</tbody>
				<tbody v-else>
					<tr v-for="p in pages" :key="p.name" class="pg-row" @click="openEdit(p)">
						<td>
							<div class="pg-title">
								<span class="pg-title__icon"><StudioIcon :name="p.is_home ? 'LayoutDashboard' : 'FileText'" :size="16" /></span>
								<button class="pg-title__btn" type="button" @click.stop="openEdit(p)">{{ p.title }}</button>
								<StudioBadge v-if="p.is_home" tone="brand">Home</StudioBadge>
								<StudioBadge v-if="editing[p.name]" tone="info">{{ editing[p.name].length === 1 ? `${editing[p.name][0]} is editing` : `${editing[p.name].length} people are editing` }}</StudioBadge>
							</div>
						</td>
						<td><span class="stu-mono pg-route">{{ p.route }}</span></td>
						<td>
							<StudioBadge :tone="STATUS_TONE[p.status]" dot>{{ STATUS_LABEL[p.status] }}</StudioBadge>
						</td>
						<td class="num">{{ p.section_count }}</td>
						<td class="pg-edited">
							{{ p.modified_by_name }}<span>{{ timeAgo(p.modified) }}</span>
						</td>
						<td class="pg-actions">
							<StudioButton size="sm" icon="PanelsTopLeft" :to="`/editor/${encodeURIComponent(p.name)}`" :aria-label="`${canEdit ? 'Edit' : 'Open'} ${p.title} in the visual editor`" @click.stop>{{ canEdit ? "Edit page" : "Open" }}</StudioButton>
						</td>
					</tr>
					<tr v-if="!pages.length">
						<td colspan="6" class="pg-none">No pages yet.</td>
					</tr>
				</tbody>
			</table>
			<p v-if="!canDesign && boot.website.exists" class="pg-foot">
				<StudioIcon name="Info" :size="14" />You can edit page titles and search settings. Creating pages or changing their
				address needs the Website Designer role.
			</p>
		</StudioCard>

		<RedirectsCard v-if="boot.website.exists" ref="redirectsCard" :can-design="canDesign" @saved="flash" />

		<!-- New page -->
		<StudioDialog :open="creating.open" title="New page" subtitle="Add a page to your website, then add sections to it from its settings." @close="creating.open = false">
			<form id="pg-create-form" @submit.prevent="submitCreate">
				<StudioField v-model="creating.title" label="Title" required placeholder="About us" @input="onTitle" />
				<StudioField
					v-model="creating.route"
					label="Address"
					mono
					placeholder="/about-us"
					hint="Lowercase letters, numbers and hyphens."
					:error="creating.routeMsg && !creating.routeOk ? creating.routeMsg : null"
					:success="creating.routeOk ? creating.routeMsg : null"
					@input="onRoute"
				/>
				<StudioField v-model="creating.status" label="Status" type="select" :options="STATUS_OPTIONS" />
				<p v-if="creating.error" class="pg-form-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ creating.error }}</p>
			</form>
			<template #footer>
				<StudioButton @click="creating.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" type="submit" form="pg-create-form" :disabled="creating.busy">
					{{ creating.busy ? "Creating…" : "Create page" }}
				</StudioButton>
			</template>
		</StudioDialog>

		<!-- Page settings -->
		<StudioDialog
			variant="drawer"
			:open="edit.open"
			:title="edit.page ? edit.page.title : 'Page settings'"
			:subtitle="edit.page ? `${edit.page.route} · revision ${edit.page.draft_rev}` : null"
			@close="edit.open = false"
		>
			<div v-if="edit.loading" aria-busy="true">
				<span class="stu-skeleton" style="height: 40px; margin-bottom: 16px"></span>
				<span class="stu-skeleton" style="height: 40px; margin-bottom: 16px"></span>
				<span class="stu-skeleton" style="height: 80px"></span>
			</div>
			<template v-else-if="edit.page">
				<div v-if="edit.state === 'conflict'" class="pg-conflict" role="alert">
					<StudioIcon name="CircleAlert" :size="18" />
					<div>
						<b>{{ edit.conflict.modified_by_name }} saved a newer version {{ timeAgo(edit.conflict.modified) }}.</b>
						<p>Your changes haven't been saved, and nothing was overwritten. Reload to see their version, or copy your changes first.</p>
						<div class="pg-conflict__actions">
							<StudioButton size="sm" variant="primary" @click="reloadTheirs">Reload latest</StudioButton>
							<StudioButton size="sm" @click="copyMine">{{ copied ? "Copied" : "Copy my changes" }}</StudioButton>
						</div>
					</div>
				</div>
				<div v-if="edit.state === 'error'" class="pg-form-error pg-banner" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ edit.error }}</div>

				<h3 class="pg-section">Page</h3>
				<StudioField v-model="edit.form.title" label="Title" :disabled="!canEdit" />
				<StudioField
					v-model="edit.form.route"
					label="Address"
					mono
					:locked-reason="!canDesign ? designLock : edit.page.is_home ? 'The home page always uses /' : null"
				/>
				<div v-if="moved.from && moved.to" class="pg-moved pg-moved--drawer" role="status">
					<div>
						<b><span class="stu-mono">{{ moved.from }}</span> stops working with the next publication.</b>
						<p>Add a redirect so existing links keep working.</p>
						<p v-if="moved.error" class="pg-form-error" role="alert">{{ moved.error }}</p>
						<StudioButton size="sm" :disabled="moved.busy" @click="keepAddress">Redirect it to {{ moved.to }}</StudioButton>
					</div>
				</div>
				<StudioField
					v-model="edit.form.status"
					label="Status"
					type="select"
					:options="STATUS_OPTIONS"
					:locked-reason="!canDesign ? designLock : null"
				/>

				<h3 class="pg-section">Sections</h3>
				<ol v-if="edit.page.sections && edit.page.sections.length" class="pg-secs">
					<li v-for="(s, i) in edit.page.sections" :key="s.section_id" :class="{ 'is-off': !s.available || s.hidden }">
						<span class="pg-secs__n">{{ i + 1 }}</span>
						<div class="pg-secs__body">
							<b>{{ s.label || s.component_name }}</b>
							<span class="stu-mono">{{ s.component }}<template v-if="s.variant"> · {{ s.variant }}</template></span>
						</div>
						<StudioBadge v-if="!s.available" tone="warning">Unavailable</StudioBadge>
						<StudioBadge v-else-if="s.hidden">Hidden</StudioBadge>
					</li>
				</ol>
				<p v-else class="pg-muted">This page has no sections yet.</p>
				<p v-if="edit.page.sections && edit.page.sections.some((s) => !s.available)" class="pg-muted pg-warn">
					<StudioIcon name="TriangleAlert" :size="14" />A component used on this page isn't installed. The section is kept in the draft, but this page can't be published until it's replaced.
				</p>
				<div class="pg-sec-actions">
					<StudioButton v-if="edit.page" size="sm" variant="primary" icon="PanelsTopLeft" :to="`/editor/${encodeURIComponent(edit.page.name)}`">Edit in the visual editor</StudioButton>
					<StudioButton size="sm" icon="Eye" :href="edit.previewUrl" :disabled="!edit.previewUrl" target="_blank" rel="noopener">Preview draft</StudioButton>
					<StudioButton v-if="canDesign" size="sm" icon="Plus" :disabled="dirtyFields.length > 0" @click="openLibrary">Add a section</StudioButton>
				</div>
				<p v-if="canDesign && dirtyFields.length" class="pg-muted pg-small">Save your changes before adding a section.</p>

				<h3 class="pg-section">Search engines</h3>
				<WriteHelp v-if="canEdit" :ask="askAi" what="this page in search results" @apply="(texts) => applyToForm(edit.form, texts)" />
				<StudioField v-model="edit.form.seo_title" label="SEO title" :recommended="60" hint="Shown as the page title in search results." :disabled="!canEdit" />
				<StudioField
					v-model="edit.form.seo_description"
					label="SEO description"
					type="textarea"
					:recommended="160"
					hint="A short summary shown under the title in search results."
					:disabled="!canEdit"
				/>
				<StudioField v-model="edit.form.noindex" label="Hide from search engines" type="toggle" :disabled="!canEdit" />

				<h3 class="pg-section">Versions</h3>
				<ul v-if="edit.revisions.length" class="pg-revs">
					<li v-for="r in edit.revisions.slice(0, 5)" :key="r.name">
						<span class="stu-mono">rev {{ r.draft_rev }}</span>
						<span>{{ versionTitle(r) }}</span>
						<span class="pg-revs__who">{{ r.author_name }} · {{ timeAgo(r.creation) }}</span>
						<button v-if="canDesign && r.draft_rev !== edit.page.draft_rev" type="button" class="pg-revs__restore" @click="askRestore(r)">Restore</button>
					</li>
				</ul>
				<p v-else class="pg-muted">No saved versions yet.</p>
				<p v-if="canEdit && edit.page" class="pg-muted pg-all"><RouterLink :to="{ path: '/revisions', query: { item: `Studio Page:${edit.page.name}` } }">Compare and see all versions</RouterLink></p>
				<StudioButton v-if="canEdit" size="sm" icon="History" :disabled="edit.savingVersion" @click="saveVersion">
					{{ edit.savingVersion ? "Saving version…" : "Save a version" }}
				</StudioButton>

				<div v-if="canDesign && !edit.page.is_home" class="pg-danger">
					<div>
						<b>Delete this page</b>
						<p>It's removed from the draft. Pages linked from a menu can't be deleted.</p>
					</div>
					<StudioButton size="sm" @click="Object.assign(del, { open: true, error: '' })">Delete…</StudioButton>
				</div>
			</template>
			<template #footer>
				<span class="pg-save-state" role="status" aria-live="polite">
					<template v-if="edit.state === 'saving'">Saving…</template>
					<template v-else-if="edit.state === 'saved' && !dirtyFields.length">Saved · revision {{ edit.page && edit.page.draft_rev }}</template>
					<template v-else-if="dirtyFields.length">Unsaved changes</template>
				</span>
				<StudioButton @click="edit.open = false">Close</StudioButton>
				<StudioButton
					variant="primary"
					:disabled="!dirtyFields.length || edit.state === 'saving' || edit.state === 'conflict' || !canEdit"
					@click="saveEdit"
					>Save changes</StudioButton
				>
			</template>
		</StudioDialog>

		<ComponentLibrary :open="lib.open" :page-title="lib.page ? lib.page.title : ''" :busy-id="lib.busyId" :error="lib.error" @close="closeLibrary" @add="addSection" />

		<StudioDialog :open="restoring.open" title="Restore this version?" width="440px" @close="restoring.open = false">
			<p class="pg-muted" v-if="restoring.rev">
				The draft of “{{ edit.page && edit.page.title }}” gets the title, search settings and sections of revision {{ restoring.rev.draft_rev }}. The current
				draft is saved as a version first, and the live website doesn't change until you publish.
			</p>
			<p v-if="restoring.error" class="pg-form-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ restoring.error }}</p>
			<template #footer>
				<StudioButton @click="restoring.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="restoring.busy" @click="confirmRestoreVersion">{{ restoring.busy ? "Restoring…" : "Restore to draft" }}</StudioButton>
			</template>
		</StudioDialog>

		<!-- Delete confirmation -->
		<StudioDialog :open="del.open" title="Delete page?" width="440px" @close="del.open = false">
			<p class="pg-muted">
				“{{ edit.page && edit.page.title }}” at <span class="stu-mono">{{ edit.page && edit.page.route }}</span> and its saved versions will be
				deleted from the draft. This can't be undone.
			</p>
			<p v-if="del.error" class="pg-form-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ del.error }}</p>
			<template #footer>
				<StudioButton @click="del.open = false">Keep page</StudioButton>
				<StudioButton variant="primary" :disabled="del.busy" @click="confirmDelete">{{ del.busy ? "Deleting…" : "Delete page" }}</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.pg-head {
	display: flex;
	align-items: flex-end;
	justify-content: space-between;
	gap: 20px;
	flex-wrap: wrap;
}
.pg-head h1 {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.pg-lead {
	margin-top: 8px;
	font-size: 16px;
	color: var(--stu-text-2);
}
.pg-notice {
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
.pg-moved {
	margin-top: 20px;
	display: flex;
	flex-wrap: wrap;
	gap: 12px;
	align-items: center;
	padding: 14px 16px;
	border-radius: 12px;
	background: var(--stu-warning-bg);
	color: var(--stu-warning);
	font-size: 14px;
}
.pg-moved > div {
	flex: 1 1 260px;
}
.pg-moved b,
.pg-moved p {
	color: var(--stu-navy);
}
.pg-moved p {
	margin-top: 4px;
	font-size: 13px;
	line-height: 1.5;
}
.pg-moved p.pg-form-error {
	color: var(--stu-error);
}
.pg-moved--drawer {
	margin: 14px 0 16px;
}
.pg-moved--drawer .stu-btn {
	margin-top: 10px;
}
.pg-card {
	margin-top: 24px;
}
.pg-table {
	width: 100%;
	border-collapse: collapse;
	font-size: 14px;
}
.pg-table th {
	text-align: left;
	padding: 12px 16px;
	font: 600 12px/1 var(--stu-font-ui);
	letter-spacing: 0.04em;
	text-transform: uppercase;
	color: var(--stu-text-2);
	background: #fbfcfd;
	border-bottom: 1px solid var(--stu-border);
}
.pg-table td {
	padding: 14px 16px;
	border-bottom: 1px solid var(--stu-border);
	vertical-align: middle;
}
.pg-table .num {
	text-align: right;
	font-variant-numeric: tabular-nums;
}
.pg-row {
	cursor: pointer;
	transition: background var(--stu-fast) ease;
}
.pg-row:hover {
	background: #fbfcfd;
}
.pg-row:last-child td {
	border-bottom: 0;
}
.pg-title {
	display: flex;
	align-items: center;
	gap: 10px;
}
.pg-title__icon {
	width: 30px;
	height: 30px;
	display: grid;
	place-items: center;
	border-radius: 8px;
	background: var(--stu-tint);
	color: var(--stu-action);
	flex: none;
}
.pg-title__btn {
	border: 0;
	background: none;
	padding: 0;
	font: 600 14px/1.3 var(--stu-font-ui);
	color: var(--stu-navy);
	cursor: pointer;
	text-align: left;
}
.pg-title__btn:hover {
	color: var(--stu-action);
}
.pg-route {
	color: var(--stu-text-2);
}
.pg-edited {
	font-size: 13px;
}
.pg-edited span {
	display: block;
	color: var(--stu-text-2);
	font-size: 12.5px;
	margin-top: 2px;
}
.pg-actions {
	text-align: right;
	color: var(--stu-text-2);
	width: 40px;
}
.pg-none {
	text-align: center;
	color: var(--stu-text-2);
	padding: 32px;
}
.pg-foot {
	display: flex;
	gap: 8px;
	align-items: flex-start;
	padding: 14px 18px;
	font-size: 13px;
	color: var(--stu-text-2);
	border-top: 1px solid var(--stu-border);
	background: #fbfcfd;
}
.pg-foot :deep(svg) {
	flex: none;
	margin-top: 2px;
}
.pg-error,
.pg-conflict {
	display: flex;
	gap: 12px;
	align-items: flex-start;
	padding: 16px 18px;
	background: var(--stu-error-bg);
	color: var(--stu-error);
}
.pg-error p,
.pg-conflict p {
	color: var(--stu-navy);
	font-size: 13px;
	margin-top: 4px;
	line-height: 1.5;
}
.pg-error > div {
	flex: 1;
}
.pg-conflict {
	background: var(--stu-warning-bg);
	color: var(--stu-warning);
	border-radius: 12px;
	margin-bottom: 18px;
}
.pg-conflict b {
	color: var(--stu-navy);
}
.pg-conflict__actions {
	margin-top: 12px;
	display: flex;
	gap: 8px;
	flex-wrap: wrap;
}
.pg-form-error {
	margin-top: 14px;
	display: flex;
	gap: 7px;
	align-items: flex-start;
	color: var(--stu-error);
	font-size: 13px;
	line-height: 1.45;
}
.pg-form-error :deep(svg) {
	flex: none;
	margin-top: 2px;
}
.pg-banner {
	margin: 0 0 16px;
	padding: 10px 12px;
	background: var(--stu-error-bg);
	border-radius: 10px;
}
.pg-section {
	margin: 22px 0 12px;
	font: 700 12px/1 var(--stu-font-ui);
	letter-spacing: 0.1em;
	text-transform: uppercase;
	color: var(--stu-text-2);
}
.pg-section:first-of-type {
	margin-top: 0;
}
.pg-muted {
	color: var(--stu-text-2);
	font-size: 13.5px;
	line-height: 1.55;
	margin-bottom: 10px;
}
.pg-revs {
	list-style: none;
	margin: 0 0 12px;
	padding: 0;
	border: 1px solid var(--stu-border);
	border-radius: 10px;
}
.pg-revs li {
	display: grid;
	grid-template-columns: auto 1fr auto;
	column-gap: 10px;
	padding: 9px 12px;
	font-size: 13px;
}
.pg-revs li + li {
	border-top: 1px solid var(--stu-border);
}
.pg-revs__restore {
	grid-column: 3;
	grid-row: 1 / span 2;
	align-self: center;
	border: 1px solid var(--stu-border);
	background: #fff;
	border-radius: 8px;
	padding: 5px 10px;
	font: 600 12.5px/1 var(--stu-font-ui);
	color: var(--stu-navy);
	cursor: pointer;
}
.pg-revs__restore:hover {
	border-color: var(--stu-action);
	color: var(--stu-action);
}
.pg-revs__who {
	grid-column: 2;
	color: var(--stu-text-2);
	font-size: 12.5px;
}
.pg-secs {
	list-style: none;
	margin: 0 0 12px;
	padding: 0;
	border: 1px solid var(--stu-border);
	border-radius: 10px;
}
.pg-secs li {
	display: flex;
	align-items: center;
	gap: 10px;
	padding: 9px 12px;
	font-size: 13px;
}
.pg-secs li + li {
	border-top: 1px solid var(--stu-border);
}
.pg-secs li.is-off .pg-secs__body {
	opacity: 0.7;
}
.pg-secs__n {
	flex: none;
	width: 22px;
	height: 22px;
	display: grid;
	place-items: center;
	border-radius: 6px;
	background: var(--stu-tint);
	color: var(--stu-action);
	font: 700 11.5px/1 var(--stu-font-ui);
}
.pg-secs__body {
	flex: 1;
	min-width: 0;
}
.pg-secs__body b {
	display: block;
	color: var(--stu-navy);
	font-weight: 600;
}
.pg-secs__body span {
	display: block;
	margin-top: 1px;
	font-size: 11.5px;
	color: var(--stu-text-2);
	white-space: nowrap;
	overflow: hidden;
	text-overflow: ellipsis;
}
.pg-sec-actions {
	display: flex;
	gap: 8px;
	flex-wrap: wrap;
}
.pg-warn {
	display: flex;
	gap: 7px;
	align-items: flex-start;
	color: var(--stu-warning);
}
.pg-warn :deep(svg) {
	flex: none;
	margin-top: 3px;
}
.pg-small {
	margin-top: 8px;
	font-size: 12.5px;
}
.pg-danger {
	margin-top: 28px;
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 14px;
	padding: 14px;
	border: 1px solid #f3c8c4;
	border-radius: 12px;
	background: #fffafa;
}
.pg-danger p {
	font-size: 12.5px;
	color: var(--stu-text-2);
	margin-top: 2px;
}
.pg-save-state {
	margin-right: auto;
	font-size: 13px;
	color: var(--stu-text-2);
}
@media (max-width: 760px) {
	.pg-table thead {
		display: none;
	}
	.pg-table,
	.pg-table tbody,
	.pg-table tr,
	.pg-table td {
		display: block;
	}
	.pg-table tr {
		padding: 12px 14px;
		border-bottom: 1px solid var(--stu-border);
	}
	.pg-table td {
		border: 0;
		padding: 4px 0;
	}
	.pg-table .num,
	.pg-actions {
		display: none !important;
	}
}
</style>
