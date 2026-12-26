<script setup>
// Enquiries: messages from the website's forms. Answer them, note what happened and sort out spam.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from "vue-router";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { STATUSES, fileLink, phoneLink, replyLink, toneOf, totalOf } from "@/lib/enquiries";
import { fileSize, timeAgo } from "@/lib/format";
import "@/styles/screens.css";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const API = "abenext_studio.api.enquiries.";
const route = useRoute();
const router = useRouter();
const status = ref("New");
const search = ref("");
const page = ref(null); // the last answer: counts and what this person may do
const rows = ref([]);
const loading = ref(false);
const error = ref("");
const notice = ref("");
const item = ref(null);
const act = reactive({ busy: "", error: "", notes: "", confirm: false });

const params = () => Object.fromEntries(Object.entries({ status: status.value, search: search.value.trim() }).filter(([, v]) => v));
const exportUrl = computed(() => `/api/method/${API}export_enquiries?${new URLSearchParams(params())}`);
const counts = computed(() => (page.value ? page.value.counts : null));
const tabs = computed(() => [...STATUSES.slice(0, 3), { value: "", label: "All" }, STATUSES[3]].map((t) => ({ ...t, count: counts.value ? (t.value ? counts.value[t.value] : totalOf(counts.value)) : null })));

function setCounts(c) {
	page.value.counts = c;
	boot.enquiries_new = c.New;
}
let asked = 0;
async function load(more = false) {
	const mine = ++asked;
	loading.value = true;
	error.value = "";
	try {
		const data = await call(API + "list_enquiries", { ...params(), start: more ? rows.value.length : 0 });
		if (mine !== asked) return;
		const known = new Set(more ? rows.value.map((r) => r.name) : []);
		rows.value = more ? [...rows.value, ...data.rows.filter((r) => !known.has(r.name))] : data.rows;
		page.value = data;
		boot.enquiries_new = data.counts.New;
	} catch (e) {
		if (mine === asked) error.value = e.message;
	} finally {
		if (mine === asked) loading.value = false;
	}
}
let timer = null;
watch(search, () => {
	clearTimeout(timer);
	timer = setTimeout(load, 250);
});
function setStatus(value) {
	status.value = value;
	notice.value = "";
	load();
}

// ---------------------------------------------------------------- one enquiry
const notesDirty = computed(() => Boolean(item.value) && act.notes.trim() !== (item.value.notes || "").trim());
function show(row) {
	item.value = row;
	Object.assign(act, { busy: "", error: "", notes: (row && row.notes) || "", confirm: false });
}
async function openFromAddress() {
	const name = route.query.id;
	if (!name) return show(null);
	if (item.value && item.value.name === name) return;
	const row = rows.value.find((r) => r.name === name);
	if (row) return show(row);
	try {
		show(await call(API + "get_enquiry", { name }));
	} catch (e) {
		error.value = e.message;
	}
}
watch(() => route.query.id, openFromAddress);
// Unsaved notes stop every way out: another enquiry, the menu and the browser's Back button.
const leaving = ref(null);
function guard(to) {
	if (!notesDirty.value) return true;
	leaving.value = to.fullPath;
	return false;
}
onBeforeRouteUpdate(guard);
onBeforeRouteLeave(guard);
const beforeUnload = (e) => notesDirty.value && e.preventDefault();
onMounted(() => window.addEventListener("beforeunload", beforeUnload));
onBeforeUnmount(() => window.removeEventListener("beforeunload", beforeUnload));
function choose(name) {
	notice.value = "";
	router.push({ query: name ? { id: name } : {} });
}
function discard() {
	act.notes = item.value.notes || "";
	const to = leaving.value;
	leaving.value = null;
	router.push(to);
}
async function run(what, method, args) {
	act.busy = what;
	act.error = "";
	try {
		const res = await call(API + method, { name: item.value.name, ...args }, { http: "POST" });
		if (res.counts) setCounts(res.counts);
		if (res.enquiry) {
			const notes = act.notes;
			Object.assign(item.value, res.enquiry);
			const row = rows.value.find((r) => r.name === res.enquiry.name);
			if (row) Object.assign(row, res.enquiry);
			act.notes = what === "notes" ? res.enquiry.notes || "" : notes;
		}
		return res;
	} catch (e) {
		act.error = e.message;
		return null;
	} finally {
		act.busy = "";
	}
}
const mark = (value) => value !== item.value.status && run(value, "set_status", { status: value });
const saveNotes = () => run("notes", "save_notes", { notes: act.notes, before: item.value.notes || "" });
async function remove() {
	const name = item.value.name;
	act.confirm = false;
	if (!(await run("delete", "delete_enquiry", {}))) return;
	rows.value = rows.value.filter((r) => r.name !== name);
	act.notes = "";
	show(null);
	notice.value = "The enquiry was deleted.";
	router.replace({ query: {} });
}

onMounted(async () => {
	await load();
	if (page.value && !page.value.counts.New && !route.query.id) {
		status.value = "";
		await load();
	}
	openFromAddress();
});
</script>

<template>
	<div>
		<header class="sc-head">
			<div>
				<p class="stu-eyebrow">Workspace</p>
				<h1>Enquiries</h1>
				<p class="sc-head__lead">Messages from the forms on your website.</p>
			</div>
			<StudioButton v-if="page && page.can_export && rows.length" icon="Download" :href="exportUrl">Export CSV</StudioButton>
		</header>
		<p v-if="error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ error }} <button type="button" class="sc-link" @click="load()">Try again</button></p>
		<p v-if="notice" class="sc-notice" role="status"><StudioIcon name="Check" :size="16" />{{ notice }}</p>
		<span v-if="!page && !error" class="stu-skeleton en-wait" aria-busy="true"></span>

		<div v-if="page" class="en-grid" :class="{ 'has-item': item }">
			<StudioCard class="en-side" :padded="false">
				<div class="en-tools">
					<label class="stu-sr-only" for="en-search">Search enquiries</label>
					<input id="en-search" v-model="search" class="en-search" type="search" dir="auto" placeholder="Search name, email or message" />
					<div class="en-tabs" role="group" aria-label="Show">
						<button v-for="t in tabs" :key="t.label" type="button" :aria-pressed="status === t.value" @click="setStatus(t.value)">{{ t.label }} <span>{{ t.count }}</span></button>
					</div>
				</div>
				<ul v-if="rows.length" class="en-list" :aria-busy="loading">
					<li v-for="r in rows" :key="r.name">
						<button type="button" class="en-row" :class="{ 'is-new': r.status === 'New' }" :aria-current="item && item.name === r.name ? 'true' : undefined" @click="choose(r.name)">
							<span class="en-row__top"><b>{{ r.full_name }}</b><time :datetime="r.creation">{{ timeAgo(r.creation) }}</time></span>
							<span class="en-row__text">{{ r.message || r.answers.map((a) => `${a.label}: ${a.value}`).join(", ") }}</span>
							<span v-if="r.files.length" class="en-row__files"><StudioIcon name="Paperclip" :size="13" />{{ r.files.length === 1 ? "1 file" : `${r.files.length} files` }}</span>
							<StudioBadge v-if="r.status !== status" :tone="toneOf(r.status)">{{ r.status }}</StudioBadge>
						</button>
					</li>
				</ul>
				<StudioEmptyState v-else-if="!loading" icon="Mail" :title="search ? 'Nothing found' : status === 'New' ? 'No new enquiries' : 'No enquiries here'">
					<p v-if="search">No enquiry here matches “{{ search }}”.</p>
					<p v-else-if="!totalOf(counts) && !counts.Spam">Messages appear here as soon as a visitor uses an enquiry form on your website.</p>
				</StudioEmptyState>
				<div v-if="page.more" class="en-more"><StudioButton size="sm" :disabled="loading" @click="load(true)">{{ loading ? "Loading…" : "Show more" }}</StudioButton></div>
			</StudioCard>

			<StudioCard class="en-main">
				<StudioEmptyState v-if="!item" icon="Mail" title="Choose an enquiry"><p>The message and the visitor's details show here.</p></StudioEmptyState>
				<article v-else :aria-label="`Enquiry from ${item.full_name}`">
					<button type="button" class="sc-link en-back" @click="choose(null)">Back to the list</button>
					<div class="en-head">
						<div>
							<h2>{{ item.full_name }}</h2>
							<p class="sc-small">{{ item.company ? `${item.company} · ` : "" }}{{ timeAgo(item.creation) }} · {{ item.creation.slice(0, 16) }}</p>
						</div>
						<StudioButton variant="primary" icon="Mail" :href="replyLink(item, boot.website.website_name)">Reply by email</StudioButton>
					</div>
					<div class="en-status" role="group" aria-label="Status">
						<button v-for="s in STATUSES" :key="s.value" type="button" :aria-pressed="item.status === s.value" :disabled="Boolean(act.busy)" @click="mark(s.value)">{{ s.label }}</button>
					</div>
					<p v-if="act.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ act.error }}</p>
					<p v-if="item.message" class="en-message">{{ item.message }}</p>
					<dl class="en-facts">
						<dt>Email</dt><dd><a :href="`mailto:${item.email}`">{{ item.email }}</a></dd>
						<template v-if="item.phone"><dt>Phone</dt><dd><a :href="phoneLink(item.phone)">{{ item.phone }}</a></dd></template>
						<template v-if="item.interest"><dt>Interested in</dt><dd>{{ item.interest }}</dd></template>
						<template v-if="item.product"><dt>Product</dt><dd>{{ item.product }}<span v-if="item.item_code"> · ERPNext item {{ item.item_code }}</span></dd></template>
						<template v-for="a in item.answers" :key="a.label"><dt>{{ a.label }}</dt><dd class="en-answer" dir="auto">{{ a.value }}</dd></template>
						<template v-if="item.files.length"><dt>Files</dt><dd><ul class="en-files"><li v-for="f in item.files" :key="f.id"><a :href="fileLink(item, f)"><StudioIcon name="Download" :size="15" />{{ f.name }}</a> <span>{{ fileSize(f.size) }}</span></li></ul><p class="sc-small">These files come from a visitor. Open them only if you expected them.</p></dd></template>
						<dt>Sent from</dt><dd class="stu-mono">{{ item.page_route || "/" }}</dd>
						<template v-if="page.has_leads"><dt>ERPNext Lead</dt><dd><a v-if="item.lead" :href="`/app/lead/${encodeURIComponent(item.lead)}`" target="_blank" rel="noopener">{{ item.lead }}</a><template v-else>Not added</template></dd></template>
					</dl>
					<StudioField v-model="act.notes" class="en-notes" label="Your team's notes" type="textarea" :maxlength="2000" hint="Only people who can open Enquiries see them." />
					<div class="en-foot">
						<StudioButton size="sm" :disabled="!notesDirty || Boolean(act.busy)" @click="saveNotes">{{ act.busy === "notes" ? "Saving…" : "Save notes" }}</StudioButton>
						<StudioButton v-if="page.can_delete" size="sm" variant="ghost" icon="Trash2" :disabled="Boolean(act.busy)" @click="act.confirm = true">Delete</StudioButton>
					</div>
				</article>
			</StudioCard>
		</div>

		<StudioDialog :open="act.confirm" title="Delete this enquiry?" width="440px" @close="act.confirm = false">
			<p class="sc-text">It's removed for good and can't be brought back. {{ item && item.lead ? "The ERPNext Lead and emails" : "Emails" }} that were already sent stay.</p>
			<template #footer>
				<StudioButton @click="act.confirm = false">Cancel</StudioButton>
				<StudioButton variant="primary" @click="remove">Delete</StudioButton>
			</template>
		</StudioDialog>
		<StudioDialog :open="Boolean(leaving)" title="Leave these notes?" width="420px" @close="leaving = null">
			<p class="sc-text">Your notes on this enquiry haven't been saved.</p>
			<template #footer>
				<StudioButton @click="leaving = null">Stay here</StudioButton>
				<StudioButton variant="primary" @click="discard">Leave them</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.en-wait { display: block; height: 380px; margin-top: 24px; border-radius: 14px; }
.en-grid { display: grid; grid-template-columns: minmax(320px, 400px) minmax(0, 1fr); gap: 20px; align-items: start; margin-top: 24px; }
.en-tools { padding: 16px 16px 12px; border-bottom: 1px solid var(--stu-border); }
.en-search { width: 100%; height: 40px; padding: 0 12px; border: 1px solid var(--stu-border-strong); border-radius: var(--stu-radius-control); background: #fff; color: var(--stu-navy); font: 400 14px/1 var(--stu-font-ui); }
.en-tabs { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 12px; }
.en-tabs button { height: 32px; padding: 0 9px; border: 0; border-radius: 8px; background: none; color: var(--stu-text-2); font: 500 13px/1 var(--stu-font-ui); cursor: pointer; }
.en-tabs button:hover { background: var(--stu-frost); }
.en-tabs button[aria-pressed="true"] { background: var(--stu-tint); color: var(--stu-action); font-weight: 600; }
.en-tabs span { font-variant-numeric: tabular-nums; }
.en-list { max-height: calc(100vh - 330px); min-height: 200px; margin: 0; padding: 6px; overflow-y: auto; list-style: none; }
.en-row { position: relative; display: grid; justify-items: start; gap: 4px; width: 100%; padding: 10px 12px 10px 22px; border: 0; border-radius: 9px; background: none; color: var(--stu-navy); text-align: left; cursor: pointer; }
.en-row:hover { background: var(--stu-frost); }
.en-row[aria-current] { background: var(--stu-tint); }
.en-row.is-new::before { content: ""; position: absolute; top: 16px; left: 8px; width: 7px; height: 7px; border-radius: 50%; background: var(--stu-action); }
.en-row__top { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; width: 100%; }
.en-row__top b { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; font-size: 14px; }
.en-row.is-new b { font-weight: 700; }
.en-row time { flex: none; font-size: 12.5px; color: var(--stu-text-2); }
.en-row__text { display: -webkit-box; overflow: hidden; -webkit-box-orient: vertical; -webkit-line-clamp: 2; font-size: 13px; line-height: 1.45; color: var(--stu-text-2); overflow-wrap: anywhere; }
.en-more { padding: 4px 16px 16px; text-align: center; }
.en-back { display: none; margin-bottom: 14px; }
.en-head { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 12px 20px; }
.en-head h2 { font-size: 22px; font-weight: 800; letter-spacing: -0.02em; overflow-wrap: anywhere; }
.en-status { display: inline-flex; flex-wrap: wrap; margin-top: 18px; padding: 3px; border-radius: 10px; background: var(--stu-info-bg); }
.en-status button { height: 32px; padding: 0 14px; border: 0; border-radius: 8px; background: none; color: var(--stu-text-2); font: 500 13.5px/1 var(--stu-font-ui); cursor: pointer; }
.en-status button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); font-weight: 600; box-shadow: var(--stu-shadow-sm); }
.en-message { max-width: 70ch; margin-top: 20px; padding: 16px 18px; border-radius: 11px; background: var(--stu-frost); font-size: 15px; line-height: 1.6; white-space: pre-line; overflow-wrap: anywhere; }
.en-facts { display: grid; grid-template-columns: 130px minmax(0, 1fr); gap: 8px 16px; margin: 20px 0 0; font-size: 14px; }
.en-facts dt { color: var(--stu-text-2); }
.en-facts dd { margin: 0; overflow-wrap: anywhere; }
.en-notes { margin-top: 22px; }
.en-foot { display: flex; justify-content: space-between; margin-top: 12px; }
@media (max-width: 1000px) {
	.en-grid { grid-template-columns: minmax(0, 1fr); }
	.en-list { max-height: none; }
	.en-grid:not(.has-item) .en-main, .en-grid.has-item .en-side { display: none; }
	.en-back { display: inline-block; }
}
@media (max-width: 480px) { .en-facts { grid-template-columns: 100px minmax(0, 1fr); } }
.en-row__files { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: var(--stu-text-2); }
.en-answer { white-space: pre-line; overflow-wrap: anywhere; }
.en-files { display: grid; gap: 6px; margin: 0 0 6px; padding: 0; list-style: none; }
.en-files a { display: inline-flex; align-items: center; gap: 6px; overflow-wrap: anywhere; }
.en-files span { font-size: 12.5px; color: var(--stu-text-2); }
</style>
