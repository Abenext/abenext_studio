<script setup>
// Revision history: every version of the drafts (compare, preview, put back) and every publication.
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { call } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { KIND, docKey, groupDocuments, versionTitle } from "@/lib/history";
import "@/styles/screens.css";
import PublicationList from "@/components/publish/PublicationList.vue";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const route = useRoute();
const router = useRouter();
const tab = computed(() => (route.query.tab === "publications" ? "publications" : "drafts"));
const notice = ref("");
const problem = ref("");
const leftOut = ref([]);

function say(message, left = []) {
	notice.value = message;
	leftOut.value = left;
	problem.value = "";
}

// ---------------------------------------------------------------- drafts
const documents = ref(null);
const search = ref("");
const groups = computed(() => groupDocuments(documents.value || [], search.value));
const chosen = computed(() => (documents.value || []).find((d) => docKey(d) === route.query.item) || null);
const history = ref(null);
const open = reactive({ version: null, loading: false, changes: [], more: 0, error: "" });
const versionsHead = ref(null);

async function loadDocuments() {
	problem.value = "";
	try {
		documents.value = await call("abenext_studio.api.revisions.list_documents");
	} catch (e) {
		problem.value = e.message;
	}
}
let asked = 0;
async function loadVersions() {
	const mine = ++asked;
	history.value = null;
	open.version = null;
	if (!chosen.value) return;
	try {
		const data = await call("abenext_studio.api.revisions.list_versions", { doctype: chosen.value.doctype, name: chosen.value.name });
		if (mine === asked) history.value = data;
	} catch (e) {
		if (mine === asked) problem.value = e.message;
	}
}
watch(() => chosen.value && docKey(chosen.value), loadVersions);
async function choose(doc) {
	notice.value = "";
	await router.replace({ query: { item: docKey(doc) } });
	await nextTick();
	if (window.matchMedia("(max-width: 1000px)").matches && versionsHead.value) versionsHead.value.scrollIntoView({ block: "start" });
}

async function compare(version) {
	if (open.version === version.name) {
		open.version = null;
		return;
	}
	Object.assign(open, { version: version.name, loading: true, changes: [], more: 0, error: "" });
	try {
		const data = await call("abenext_studio.api.revisions.compare", { revision: version.name });
		if (open.version === version.name) Object.assign(open, { changes: data.changes, more: data.more });
	} catch (e) {
		open.error = e.message;
	} finally {
		open.loading = false;
	}
}
async function preview(version) {
	const win = window.open("", "_blank");
	try {
		const link = await call("abenext_studio.api.revisions.preview_link", { revision: version.name });
		if (win) win.location = link.url;
	} catch (e) {
		if (win) win.close();
		problem.value = e.message;
	}
}

const keep = ref(false);
async function saveVersion() {
	keep.value = true;
	try {
		await call("abenext_studio.api.revisions.save_version", { doctype: chosen.value.doctype, name: chosen.value.name }, { http: "POST" });
		await Promise.all([loadVersions(), loadDocuments()]);
		say(`A version of “${chosen.value.label}” was saved.`);
	} catch (e) {
		problem.value = e.message;
	} finally {
		keep.value = false;
	}
}

const ask = reactive({ version: null, busy: false, error: "" });
function askRestore(version) {
	Object.assign(ask, { version, busy: false, error: "" });
}
async function restore() {
	ask.busy = true;
	ask.error = "";
	try {
		const done = await call("abenext_studio.api.revisions.restore", { revision: ask.version.name, base_rev: history.value.draft_rev }, { http: "POST" });
		ask.version = null;
		await Promise.all([loadVersions(), loadDocuments()]);
		say(`“${chosen.value.label}” was put back in the draft. Publish to change the live website.`, done.left_out);
	} catch (e) {
		ask.error = e.type === "conflict" ? "Someone saved a newer draft in the meantime. Close this and open the item again to see it." : e.message;
	} finally {
		ask.busy = false;
	}
}

// ---------------------------------------------------------------- publications
const status = ref(null);
async function loadStatus() {
	try {
		status.value = await call("abenext_studio.api.publish.get_status");
	} catch (e) {
		problem.value = e.message;
	}
}
async function publicationsChanged(message) {
	await loadStatus();
	if (message) say(message);
}
watch(tab, (t) => {
	notice.value = "";
	if (t === "publications" && !status.value) loadStatus();
	if (t === "drafts" && !documents.value) loadDocuments();
});
onMounted(async () => {
	if (tab.value === "publications") return loadStatus();
	await loadDocuments();
	if (!chosen.value && documents.value && documents.value.length && !window.matchMedia("(max-width: 1000px)").matches) choose(documents.value[0]);
});
const setTab = (t) => router.replace({ query: t === "publications" ? { tab: t } : {} });
</script>

<template>
	<div>
		<header class="sc-head">
			<div>
				<p class="stu-eyebrow">Manage</p>
				<h1>Revision history</h1>
				<p class="sc-head__lead">Every version of your drafts and every publication. See what changed, and go back when you need to.</p>
			</div>
		</header>

		<div class="rv-tabs" role="group" aria-label="What to show">
			<button type="button" :aria-pressed="tab === 'drafts'" @click="setTab('drafts')">Drafts</button>
			<button type="button" :aria-pressed="tab === 'publications'" @click="setTab('publications')">Publications</button>
		</div>

		<div v-if="notice" class="sc-notice" role="status">
			<StudioIcon name="Check" :size="16" />
			<div>
				{{ notice }}
				<template v-if="leftOut.length">
					Some things were left out:
					<ul class="rv-left"><li v-for="l in leftOut" :key="l">{{ l }}</li></ul>
				</template>
			</div>
		</div>
		<p v-if="problem" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ problem }}</p>

		<StudioCard v-if="tab === 'publications'" :padded="false" class="rv-card">
			<PublicationList v-if="status" :status="status" @changed="publicationsChanged" @failed="(m) => (problem = m)" />
			<span v-else-if="!problem" class="stu-skeleton rv-wait" aria-busy="true"></span>
		</StudioCard>

		<template v-else>
			<span v-if="!documents && !problem" class="stu-skeleton rv-wait rv-card" aria-busy="true"></span>
			<StudioCard v-else-if="documents && !documents.length" class="rv-card">
				<StudioEmptyState icon="History" title="Nothing here yet"><p>Versions appear once this site has a website.</p></StudioEmptyState>
			</StudioCard>
			<div v-else-if="documents" class="rv-grid">
				<StudioCard class="rv-docs" tag="nav" aria-label="Items with versions">
					<label class="stu-sr-only" for="rv-search">Search items</label>
					<input id="rv-search" v-model="search" class="rv-search" type="search" dir="auto" placeholder="Search pages, menus, content…" />
					<div v-for="g in groups" :key="g.label" class="rv-group">
						<h2>{{ g.label }}</h2>
						<button v-for="d in g.items" :key="docKey(d)" type="button" class="rv-doc" :aria-current="chosen && docKey(chosen) === docKey(d) ? 'true' : undefined" @click="choose(d)">
							<b>{{ d.label }}</b>
							<small>{{ d.modified_by_name }} · {{ timeAgo(d.modified) }}</small>
							<span v-if="d.unpublished" class="rv-dot" title="Has unpublished changes"><span class="stu-sr-only">Has unpublished changes</span></span>
						</button>
					</div>
					<p v-if="!groups.length" class="sc-small">Nothing matches “{{ search }}”.</p>
				</StudioCard>

				<StudioCard class="rv-main">
					<StudioEmptyState v-if="!chosen" icon="History" title="Choose an item"><p>Its versions show here, newest first.</p></StudioEmptyState>
					<template v-else>
						<div ref="versionsHead" class="rv-main__head">
							<div>
								<p class="rv-kind">{{ chosen.group }}</p>
								<h2 class="sc-h2">{{ chosen.label }}</h2>
							</div>
							<StudioButton v-if="history && history.can_restore" size="sm" icon="History" :disabled="keep" @click="saveVersion">{{ keep ? "Saving…" : "Save a version now" }}</StudioButton>
						</div>
						<span v-if="!history" class="stu-skeleton rv-wait" aria-busy="true"></span>
						<p v-else-if="!history.versions.length" class="sc-text">No versions yet. Studio keeps the first one as soon as someone changes this.</p>
						<ol v-else class="rv-list">
							<li v-for="v in history.versions" :key="v.name" :class="{ 'is-published': v.published_in }">
								<div class="rv-row">
									<div class="rv-what">
										<b>{{ versionTitle(v) }}</b>
										<StudioBadge v-if="v.draft_rev === history.draft_rev" tone="success">Same as the draft</StudioBadge>
										<span>{{ v.author_name }} · <time :datetime="v.creation" :title="v.creation.slice(0, 16)">{{ timeAgo(v.creation) }}</time> · draft {{ v.draft_rev }}</span>
									</div>
									<div class="rv-actions">
										<StudioButton v-if="history.can_preview" size="sm" icon="Eye" @click="preview(v)">Preview</StudioButton>
										<StudioButton v-if="v.draft_rev !== history.draft_rev" size="sm" :aria-expanded="open.version === v.name" @click="compare(v)">{{ open.version === v.name ? "Hide changes" : "Compare" }}</StudioButton>
										<StudioButton v-if="history.can_restore && v.draft_rev !== history.draft_rev" size="sm" icon="RotateCcw" @click="askRestore(v)">Restore</StudioButton>
									</div>
								</div>
								<div v-if="open.version === v.name" class="rv-diff">
									<p v-if="open.loading" class="sc-small" role="status">Comparing…</p>
									<p v-else-if="open.error" class="sc-problem" role="alert">{{ open.error }}</p>
									<p v-else-if="!open.changes.length" class="sc-small" role="status">This version has the same content as the draft.</p>
									<table v-else>
										<caption class="stu-sr-only">This version compared with the draft as it is now</caption>
										<thead><tr><th scope="col">Where</th><th scope="col">This version</th><th scope="col">Draft now</th></tr></thead>
										<tbody>
											<tr v-for="(c, i) in open.changes" :key="i">
												<th scope="row"><span>{{ c.where }}</span><template v-if="c.kind === 'changed'">{{ c.what }}</template></th>
												<td v-if="c.kind !== 'changed'" colspan="2"><StudioBadge :tone="KIND[c.kind].tone">{{ KIND[c.kind].label }}</StudioBadge> {{ c.what }}</td>
												<template v-else>
													<td data-label="This version"><template v-if="c.version">{{ c.version }}</template><i v-else>Empty</i></td>
													<td data-label="Draft now"><template v-if="c.now">{{ c.now }}</template><i v-else>Empty</i></td>
												</template>
											</tr>
										</tbody>
									</table>
									<p v-if="open.more" class="sc-small">And {{ open.more }} more differences.</p>
								</div>
							</li>
						</ol>
					</template>
				</StudioCard>
			</div>
		</template>

		<StudioDialog :open="Boolean(ask.version)" title="Put this version back?" width="460px" @close="ask.version = null">
			<p v-if="ask.version && chosen" class="sc-text">
				The draft of “{{ chosen.label }}” becomes what it was {{ timeAgo(ask.version.creation) }}. The draft as it is now stays in this list, and the live website changes only when you
				publish.<template v-if="chosen.doctype === 'Studio Page'"> The page keeps its current address and status.</template>
			</p>
			<p v-if="ask.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ ask.error }}</p>
			<template #footer>
				<StudioButton @click="ask.version = null">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="ask.busy" @click="restore">{{ ask.busy ? "Restoring…" : "Restore to draft" }}</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.rv-tabs { display: inline-flex; margin-top: 20px; padding: 3px; border-radius: 10px; background: var(--stu-info-bg); }
.rv-tabs button { height: 34px; padding: 0 18px; border: 0; border-radius: 8px; background: none; color: var(--stu-text-2); font-weight: 500; cursor: pointer; }
.rv-tabs button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); font-weight: 600; box-shadow: var(--stu-shadow-sm); }
.rv-card { margin-top: 20px; }
.rv-wait { display: block; height: 280px; margin-top: 16px; border-radius: 14px; }
.rv-left { margin: 4px 0 0; padding-left: 18px; font-weight: 500; }
.rv-grid { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 20px; align-items: start; margin-top: 20px; }
.rv-docs { position: sticky; top: calc(var(--stu-header-height) + 20px); max-height: calc(100vh - var(--stu-header-height) - 40px); overflow-y: auto; }
.rv-search { width: 100%; height: 40px; padding: 0 12px; border: 1px solid var(--stu-border-strong); border-radius: var(--stu-radius-control); background: #fff; color: var(--stu-navy); font: 400 14px/1 var(--stu-font-ui); }
.rv-group { margin-top: 18px; }
.rv-group h2, .rv-kind { margin-bottom: 6px; font: 700 11.5px/1.2 var(--stu-font-ui); letter-spacing: 0.1em; text-transform: uppercase; color: var(--stu-text-2); }
.rv-doc { position: relative; display: block; width: 100%; padding: 8px 24px 8px 10px; border: 0; border-radius: 9px; background: none; color: var(--stu-navy); text-align: left; cursor: pointer; }
.rv-doc:hover { background: var(--stu-frost); }
.rv-doc[aria-current] { background: var(--stu-tint); }
.rv-doc b { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; font-size: 14px; }
.rv-doc small { font-size: 12.5px; color: var(--stu-text-2); }
.rv-dot { position: absolute; top: 15px; right: 10px; width: 8px; height: 8px; border-radius: 50%; background: var(--stu-warning); }
.rv-main__head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 12px; scroll-margin-top: calc(var(--stu-header-height) + 16px); }
.rv-list { margin: 20px 0 0; padding: 0; list-style: none; }
.rv-list > li { position: relative; padding: 0 0 22px 28px; }
.rv-list > li::before { content: ""; position: absolute; top: 4px; left: 2px; z-index: 1; width: 12px; height: 12px; border: 2px solid var(--stu-border-strong); border-radius: 50%; background: #fff; }
.rv-list > li.is-published::before { border-color: var(--stu-action); background: var(--stu-action); }
.rv-list > li:not(:last-child)::after { content: ""; position: absolute; top: 12px; bottom: -6px; left: 7px; width: 2px; background: var(--stu-border); }
.rv-row { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 10px 16px; }
.rv-what { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; min-width: 0; }
.rv-what b { font-weight: 600; }
.rv-what > span:last-child { flex-basis: 100%; font-size: 13px; color: var(--stu-text-2); }
.rv-actions { display: flex; flex-wrap: wrap; gap: 6px; }
.rv-diff { margin-top: 12px; padding: 12px 14px; border: 1px solid var(--stu-border); border-radius: 11px; background: #fbfcfd; }
.rv-diff table { width: 100%; border-collapse: collapse; table-layout: fixed; font-size: 13.5px; }
.rv-diff thead th { padding: 0 10px 8px 0; font: 600 12px/1.2 var(--stu-font-ui); color: var(--stu-text-2); text-align: left; }
.rv-diff tbody th, .rv-diff td { padding: 9px 10px 9px 0; border-top: 1px solid var(--stu-border); text-align: left; vertical-align: top; line-height: 1.45; overflow-wrap: anywhere; }
.rv-diff tbody th { font-weight: 600; }
.rv-diff tbody th span { display: block; font-weight: 400; font-size: 12.5px; color: var(--stu-text-2); }
.rv-diff i { color: var(--stu-text-3); }
@media (max-width: 1000px) {
	.rv-grid { grid-template-columns: minmax(0, 1fr); }
	.rv-docs { position: static; max-height: 340px; }
}
@media (max-width: 600px) {
	.rv-diff thead { display: none; }
	.rv-diff table, .rv-diff tbody, .rv-diff tr, .rv-diff th, .rv-diff td { display: block; }
	.rv-diff tr { padding: 8px 0; border-top: 1px solid var(--stu-border); }
	.rv-diff tr:first-child { border-top: 0; }
	.rv-diff tbody th, .rv-diff td { padding: 2px 0; border: 0; }
	.rv-diff td[data-label]::before { content: attr(data-label) ": "; color: var(--stu-text-2); }
}
</style>
