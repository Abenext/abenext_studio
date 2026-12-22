<script setup>
// Publish: check drafts, put them live, see every publication and go back to an earlier one.
// Every action is checked again on the server (publish capability, lease, compare-and-swap switch).
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const status = ref(null);
const loading = ref(true);
const loadError = ref("");
const notice = ref("");

const STATUS_TONE = { Live: "success", Superseded: "neutral", Failed: "error", Ready: "info", Purged: "neutral", Capturing: "info", Validating: "info", Rendering: "info" };
const STATUS_LABEL = { Live: "Live", Superseded: "Earlier version", Failed: "Failed", Ready: "Not switched", Purged: "Removed", Capturing: "In progress", Validating: "In progress", Rendering: "In progress" };
const ROUTING_HELP = {
	Off: "Nothing is served publicly. Publishing still keeps a version you can switch on later.",
	"Studio pages": "Published pages are served at their addresses. The home page (/) stays with Frappe.",
	"Studio pages and home page": "Published pages and the home page (/) are served by Studio.",
};

async function load() {
	loading.value = true;
	loadError.value = "";
	try {
		status.value = await call("abenext_studio.api.publish.get_status");
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}
onMounted(load);

function flash(msg) {
	notice.value = msg;
	setTimeout(() => {
		if (notice.value === msg) notice.value = "";
	}, 6000);
}

const liveUrl = computed(() => {
	const s = status.value;
	if (!s || !s.live || !s.public_routes.length || s.routing === "Off") return null;
	if (s.routing === "Studio pages and home page" && s.public_routes.includes("/")) return "/";
	return s.public_routes.find((r) => r !== "/") || null;
});

/* ---------------- check and publish ---------------- */
const run = reactive({ checking: false, report: null, publishing: false, note: "", error: "", errorReport: null });

async function check() {
	run.checking = true;
	run.error = "";
	run.errorReport = null;
	try {
		run.report = await call("abenext_studio.api.publish.check", {}, { http: "POST" });
	} catch (e) {
		run.error = e.message;
	} finally {
		run.checking = false;
	}
}

async function publish() {
	run.publishing = true;
	run.error = "";
	run.errorReport = null;
	try {
		const pub = await call("abenext_studio.api.publish.publish", { note: run.note }, { http: "POST" });
		run.note = "";
		run.report = null;
		await load();
		flash(`Publication #${pub.seq} is live${pub.route_count ? ` with ${pub.route_count} page${pub.route_count === 1 ? "" : "s"}` : ""}.`);
	} catch (e) {
		run.error = e.message;
		run.errorReport = e.report;
		await load();
	} finally {
		run.publishing = false;
	}
}

/* ---------------- history actions ---------------- */
const restore = reactive({ open: false, pub: null, busy: false, error: "" });
function askRestore(pub) {
	Object.assign(restore, { open: true, pub, busy: false, error: "" });
}
async function confirmRestore() {
	restore.busy = true;
	restore.error = "";
	try {
		const base = status.value.live ? status.value.live.name : null;
		const pub = await call("abenext_studio.api.publish.rollback", { publication: restore.pub.name, base_live: base }, { http: "POST" });
		restore.open = false;
		await load();
		flash(`Publication #${pub.seq} is live again.`);
	} catch (e) {
		restore.error = e.message;
	} finally {
		restore.busy = false;
	}
}

async function togglePin(pub) {
	try {
		await call("abenext_studio.api.publish.set_pinned", { publication: pub.name, pinned: pub.pinned ? 0 : 1 }, { http: "POST" });
		await load();
	} catch (e) {
		flash(e.message);
	}
}

async function view(pub) {
	const win = window.open("", "_blank");
	try {
		const link = await call("abenext_studio.api.publish.publication_preview_link", { publication: pub.name, route: "/" });
		if (win) win.location = link.url;
	} catch (e) {
		if (win) win.close();
		flash(e.message);
	}
}

const routing = reactive({ saving: false });
async function setRouting(value) {
	routing.saving = true;
	try {
		await call("abenext_studio.api.publish.set_public_routing", { value }, { http: "POST" });
		await load();
		flash("Serving setting saved.");
	} catch (e) {
		flash(e.message);
	} finally {
		routing.saving = false;
	}
}

// Analytics (C6, R46): administrators choose a provider; it reaches visitors with the next publication.
const an = reactive({ open: false, loading: false, saving: false, error: null, form: null });
async function openAnalytics() {
	an.open = true;
	an.loading = true;
	an.error = null;
	try {
		const a = await call("abenext_studio.api.website.get_analytics");
		an.form = { provider: a.provider, domain: a.domain, host: a.host, measurement_id: a.id, base_rev: a.draft_rev, providers: a.providers };
	} catch (e) {
		an.error = e.message;
	} finally {
		an.loading = false;
	}
}
async function saveAnalytics() {
	an.saving = true;
	an.error = null;
	try {
		const f = an.form;
		await call(
			"abenext_studio.api.website.save_analytics",
			{ base_rev: f.base_rev, provider: f.provider, domain: f.domain, host: f.host, measurement_id: f.measurement_id },
			{ http: "POST" },
		);
		an.open = false;
		await load();
		flash("Analytics setting saved. Publish to apply it to your website.");
	} catch (e) {
		an.error = e.message;
	} finally {
		an.saving = false;
	}
}

// robots.txt (§17.5, R64): administrators can replace the standard rules; applied with the next publication.
const rob = reactive({ open: false, loading: false, saving: false, error: null, data: null, text: "" });
function fillRobots(data) {
	rob.data = data;
	rob.text = data.text;
}
async function openRobots() {
	Object.assign(rob, { open: true, loading: true, error: null, data: null });
	try {
		fillRobots(await call("abenext_studio.api.website.get_robots"));
	} catch (e) {
		rob.error = e.message;
	} finally {
		rob.loading = false;
	}
}
async function saveRobots() {
	rob.saving = true;
	rob.error = null;
	try {
		fillRobots(await call("abenext_studio.api.website.save_robots", { base_rev: rob.data.draft_rev, text: rob.text }, { http: "POST" }));
		await load();
		if (!rob.data.warnings.length) {
			rob.open = false;
			flash("robots.txt saved. Publish to apply it to your website.");
		}
	} catch (e) {
		rob.error = e.type === "conflict" ? "Someone else changed the website settings in the meantime. Close this and open it again." : e.message;
	} finally {
		rob.saving = false;
	}
}

// Domain check (§17.4, R62): Studio looks and explains; DNS, nginx and certificates stay with the administrator.
const dom = reactive({ open: false, loading: false, error: null, result: null, copied: "" });
async function checkDomain(domain) {
	dom.open = true;
	dom.loading = true;
	dom.error = null;
	try {
		dom.result = await call("abenext_studio.api.domains.check", domain ? { domain } : {}, { http: "POST" });
	} catch (e) {
		dom.error = e.message;
	} finally {
		dom.loading = false;
	}
}
async function copy(text, key) {
	try {
		await navigator.clipboard.writeText(text);
		dom.copied = key;
		setTimeout(() => (dom.copied = ""), 1600);
	} catch {
		dom.copied = "";
	}
}
const CHECK_ICON = { ok: "CircleCheck", warn: "TriangleAlert", fail: "CircleX", skip: "Info" };

function size(bytes) {
	if (!bytes) return "—";
	return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
const LOG_LABEL = { Publish: "Published", Rollback: "Restored", Pin: "Kept forever", Unpin: "Unpinned", Purge: "Removed" };
</script>

<template>
	<div>
		<header class="pb-head">
			<div>
				<p class="stu-eyebrow">Manage</p>
				<h1>Publish</h1>
				<p class="pb-lead">Check your drafts and put them live. Every publication is kept, so you can return to an earlier version at any time.</p>
			</div>
			<StudioButton v-if="liveUrl" icon="ExternalLink" :href="liveUrl" target="_blank" rel="noopener">Open live website</StudioButton>
		</header>

		<p v-if="notice" class="pb-notice" role="status"><StudioIcon name="Check" :size="16" />{{ notice }}</p>

		<div v-if="loadError" class="pb-error" role="alert">
			<StudioIcon name="CircleAlert" :size="18" />
			<div><b>We couldn't load publishing.</b><p>{{ loadError }}</p></div>
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>

		<div v-else-if="loading && !status" class="pb-grid" aria-busy="true">
			<span class="stu-skeleton" style="height: 200px; border-radius: 16px"></span>
			<span class="stu-skeleton" style="height: 200px; border-radius: 16px"></span>
		</div>

		<template v-else-if="status">
			<div class="pb-grid">
				<!-- Live status -->
				<StudioCard class="pb-live">
					<p class="pb-label">Live website</p>
					<template v-if="status.live">
						<div class="pb-live__head">
							<span class="pb-dot" aria-hidden="true"></span>
							<h2>Publication #{{ status.live.seq }}</h2>
							<StudioBadge tone="success">Live</StudioBadge>
						</div>
						<p class="pb-meta">
							Published by {{ status.live.published_by_name }} {{ timeAgo(status.live.went_live_at || status.live.started_at) }} ·
							{{ status.live.route_count }} page{{ status.live.route_count === 1 ? "" : "s" }} · {{ size(status.live.size_bytes) }}
						</p>
						<p v-if="status.live.note" class="pb-note">“{{ status.live.note }}”</p>
					</template>
					<StudioEmptyState v-else icon="Globe" title="Not published yet">
						<p>Your website exists only as a draft. Check it and publish when you're ready.</p>
					</StudioEmptyState>

					<div class="pb-routing">
						<p class="pb-label">What this site serves</p>
						<StudioField
							v-if="status.can_administer"
							:model-value="status.routing"
							label="Serve the published website"
							type="select"
							:options="status.routing_options.map((o) => ({ value: o, label: o }))"
							:hint="ROUTING_HELP[status.routing]"
							:disabled="routing.saving"
							@update:model-value="setRouting"
						/>
						<p v-else class="pb-meta"><b>{{ status.routing }}.</b> {{ ROUTING_HELP[status.routing] }}</p>
						<ul v-if="status.public_routes.length" class="pb-routes" aria-label="Published addresses">
							<li v-for="r in status.public_routes" :key="r" :class="{ 'is-off': status.routing === 'Off' || (r === '/' && status.routing !== 'Studio pages and home page') }">
								<span class="stu-mono">{{ r }}</span>
							</li>
						</ul>
					</div>

					<div v-if="status.analytics" class="pb-routing pb-analytics">
						<p class="pb-label">Analytics</p>
						<p class="pb-meta">
							<template v-if="status.analytics.provider === 'None'">No analytics. Your website doesn't load any tracking code.</template>
							<template v-else>
								<b>{{ status.analytics.provider }}</b>
								<template v-if="status.analytics.live_provider === status.analytics.provider"> is on for the live website.</template>
								<template v-else> is chosen; it starts with the next publication.</template>
								<a v-if="status.analytics.report_url" :href="status.analytics.report_url" target="_blank" rel="noopener noreferrer">Open reports</a>
							</template>
						</p>
						<p v-if="status.analytics.provider === 'None' && status.analytics.live_provider && status.analytics.live_provider !== 'None'" class="pb-meta">
							The live website still sends {{ status.analytics.live_provider }} until you publish.
						</p>
						<p v-for="n in status.analytics.notes" :key="n" class="pb-small">{{ n }}</p>
						<StudioButton v-if="status.can_administer" size="sm" icon="ChartLine" class="pb-analytics__btn" @click="openAnalytics">Change analytics</StudioButton>
					</div>

					<div v-if="status.robots" class="pb-routing pb-analytics">
						<p class="pb-label">Search engines</p>
						<p v-if="status.robots.other_app" class="pb-meta">
							<span class="stu-mono">robots.txt</span> is answered by another app on this site ({{ status.robots.other_app }}), so it's changed there.
						</p>
						<template v-else>
							<p class="pb-meta">
								<span class="stu-mono">robots.txt</span>
								{{ status.robots.custom ? "uses your own rules." : "uses the standard rules: every published page can be found." }}
							</p>
							<p v-if="status.live && !status.robots.is_live" class="pb-small">The live website changes with the next publication.</p>
							<StudioButton v-if="status.can_administer" size="sm" icon="Search" class="pb-analytics__btn" @click="openRobots">Edit robots.txt</StudioButton>
						</template>
					</div>

					<div class="pb-routing pb-analytics">
						<p class="pb-label">Domain</p>
						<p class="pb-meta"><span class="stu-mono">{{ status.domain }}</span></p>
						<p class="pb-small">Check that the domain points to this server and has a working HTTPS certificate. Studio shows what to set up; it never changes your DNS or server.</p>
						<StudioButton v-if="status.can_publish" size="sm" icon="Globe" class="pb-analytics__btn" @click="checkDomain()">Check domain</StudioButton>
					</div>
				</StudioCard>

				<!-- Publish -->
				<StudioCard class="pb-publish">
					<p class="pb-label">Publish</p>
					<h2>{{ status.pending.length ? `${status.pending.length} unpublished change${status.pending.length === 1 ? "" : "s"}` : status.live ? "Everything is published" : "Ready for a first publish" }}</h2>
					<ul v-if="status.pending.length" class="pb-pending">
						<li v-for="c in status.pending.slice(0, 6)" :key="c.doctype + c.name">
							<StudioIcon :name="c.doctype === 'Studio Page' ? 'FileText' : c.doctype === 'Studio Theme' ? 'Palette' : c.doctype === 'Studio Menu' ? 'Menu' : c.doctype === 'Studio Redirect' ? 'ArrowRight' : 'Globe'" :size="15" />{{ c.label }}
						</li>
						<li v-if="status.pending.length > 6" class="pb-more">and {{ status.pending.length - 6 }} more</li>
					</ul>

					<div v-if="run.report" class="pb-report" :class="run.report.ok ? 'is-ok' : 'is-bad'" role="status">
						<p class="pb-report__title">
							<StudioIcon :name="run.report.ok ? 'Check' : 'CircleAlert'" :size="16" />
							{{ run.report.ok ? "No problems found" : `${run.report.errors.length} problem${run.report.errors.length === 1 ? "" : "s"} to fix before publishing` }}
							<template v-if="run.report.warnings.length"> · {{ run.report.warnings.length }} suggestion{{ run.report.warnings.length === 1 ? "" : "s" }}</template>
						</p>
						<ul>
							<li v-for="(e, i) in run.report.errors" :key="'e' + i" class="is-error"><b v-if="e.page_title">{{ e.page_title }}<template v-if="e.section"> · {{ e.section }}</template>: </b>{{ e.message }}</li>
							<li v-for="(w, i) in run.report.warnings.slice(0, 5)" :key="'w' + i" class="is-warning"><b v-if="w.page_title">{{ w.page_title }}: </b>{{ w.message }}</li>
						</ul>
					</div>

					<div v-if="run.error" class="pb-report is-bad" role="alert">
						<p class="pb-report__title"><StudioIcon name="CircleAlert" :size="16" />{{ run.error }}</p>
						<ul v-if="run.errorReport">
							<li v-for="(e, i) in run.errorReport.errors" :key="i" class="is-error"><b v-if="e.page_title">{{ e.page_title }}<template v-if="e.section"> · {{ e.section }}</template>: </b>{{ e.message }}</li>
						</ul>
					</div>

					<template v-if="status.can_publish">
						<StudioField v-model="run.note" label="Note (optional)" placeholder="What changed, e.g. New opening hours" :maxlength="140" />
						<div class="pb-actions">
							<StudioButton icon="ShieldCheck" :disabled="run.checking || run.publishing" @click="check">{{ run.checking ? "Checking…" : "Check before publishing" }}</StudioButton>
							<StudioButton variant="primary" icon="Globe" :disabled="run.publishing || (run.report && !run.report.ok)" @click="publish">
								{{ run.publishing ? "Publishing…" : "Publish now" }}
							</StudioButton>
						</div>
						<p class="pb-small">Publishing checks everything again, builds a fixed copy of every page and switches the live website in one step. If anything fails, the live website stays as it is.</p>
					</template>
					<template v-else>
						<StudioButton icon="ShieldCheck" :disabled="run.checking" @click="check">{{ run.checking ? "Checking…" : "Check before publishing" }}</StudioButton>
						<p class="pb-small"><StudioIcon name="Lock" :size="13" /> Publishing needs the Website Publisher role.</p>
					</template>
				</StudioCard>
			</div>

			<!-- History -->
			<StudioCard :padded="false" class="pb-history">
				<div class="pb-history__head">
					<h2>Publications</h2>
					<p>Earlier versions stay available to view or restore. Old versions are cleaned up after 90 days unless you keep them.</p>
				</div>
				<table class="pb-table">
					<caption class="stu-sr-only">Publications, newest first</caption>
					<thead>
						<tr>
							<th scope="col">Version</th>
							<th scope="col">Status</th>
							<th scope="col">Published</th>
							<th scope="col" class="num">Pages</th>
							<th scope="col"><span class="stu-sr-only">Actions</span></th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="p in status.publications" :key="p.name">
							<td>
								<b class="pb-seq">#{{ p.seq }}</b>
								<span v-if="p.note" class="pb-row-note">{{ p.note }}</span>
								<span v-if="p.pinned" class="pb-pin"><StudioIcon name="Lock" :size="12" />Kept</span>
							</td>
							<td>
								<StudioBadge :tone="STATUS_TONE[p.status]" dot>{{ STATUS_LABEL[p.status] || p.status }}</StudioBadge>
								<span v-if="p.status === 'Failed' && p.error" class="pb-fail">{{ p.error }}</span>
							</td>
							<td class="pb-when">{{ p.published_by_name }}<span>{{ timeAgo(p.started_at) }}</span></td>
							<td class="num">{{ p.status === "Failed" ? "—" : p.route_count }}</td>
							<td class="pb-row-actions">
								<StudioButton v-if="['Live', 'Superseded'].includes(p.status)" size="sm" icon="Eye" @click="view(p)">View</StudioButton>
								<StudioButton v-if="p.can_rollback && status.can_publish" size="sm" icon="RotateCcw" @click="askRestore(p)">Restore</StudioButton>
								<StudioButton v-if="status.can_publish && ['Live', 'Superseded'].includes(p.status)" size="sm" variant="ghost" @click="togglePin(p)">{{ p.pinned ? "Unpin" : "Keep" }}</StudioButton>
							</td>
						</tr>
						<tr v-if="!status.publications.length">
							<td colspan="5" class="pb-none">No publications yet.</td>
						</tr>
					</tbody>
				</table>
			</StudioCard>

			<StudioCard v-if="status.log.length" class="pb-log">
				<p class="pb-label">Recent activity</p>
				<ul>
					<li v-for="(l, i) in status.log" :key="i">
						<StudioBadge :tone="l.result === 'Success' ? 'success' : l.result === 'Refused' ? 'warning' : 'error'">{{ l.result }}</StudioBadge>
						<span>{{ LOG_LABEL[l.action] || l.action }} by {{ l.user_name }}</span>
						<span class="pb-log__when">{{ timeAgo(l.creation) }}</span>
					</li>
				</ul>
			</StudioCard>
		</template>

		<StudioDialog :open="restore.open" title="Restore this version?" width="460px" @close="restore.open = false">
			<p class="pb-dialog-text" v-if="restore.pub">
				Publication #{{ restore.pub.seq }} becomes the live website straight away, exactly as it was published. Your drafts don't change, and the current
				version stays in the list so you can switch back.
			</p>
			<p v-if="restore.error" class="pb-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ restore.error }}</p>
			<template #footer>
				<StudioButton @click="restore.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="restore.busy" @click="confirmRestore">{{ restore.busy ? "Restoring…" : `Make #${restore.pub ? restore.pub.seq : ""} live` }}</StudioButton>
			</template>
		</StudioDialog>
		<StudioDialog :open="dom.open" title="Domain check" width="640px" @close="dom.open = false">
			<div v-if="dom.loading" class="pb-small" role="status" aria-live="polite">Checking DNS, the web server and HTTPS… this takes a few seconds.</div>
			<p v-else-if="dom.error" class="pb-dialog-error" role="alert">{{ dom.error }}</p>
			<div v-else-if="dom.result" class="pb-domain">
				<p class="pb-domain__lead">
					<b class="stu-mono">{{ dom.result.domain }}</b>
					<StudioBadge :tone="dom.result.ok ? 'success' : 'warning'">{{ dom.result.ok ? "Ready" : "Needs setting up" }}</StudioBadge>
				</p>
				<ul class="pb-domain__checks" aria-label="Checks">
					<li v-for="c in dom.result.checks" :key="c.key" :class="`is-${c.status}`">
						<StudioIcon :name="CHECK_ICON[c.status]" :size="18" />
						<div>
							<b>{{ c.title }}</b>
							<p v-if="c.detail">{{ c.detail }}</p>
						</div>
					</li>
				</ul>
				<template v-if="!dom.result.ok">
					<h3>1. DNS records at your domain provider</h3>
					<table class="pb-domain__table">
						<thead><tr><th scope="col">Type</th><th scope="col">Name</th><th scope="col">Value</th></tr></thead>
						<tbody>
							<tr v-for="r in dom.result.records" :key="r.type + r.name">
								<td class="stu-mono">{{ r.type }}</td>
								<td class="stu-mono">{{ r.name }}</td>
								<td class="stu-mono">{{ r.value }}</td>
							</tr>
						</tbody>
					</table>
					<p class="pb-small">“@” means the domain itself. Remove other A or AAAA records for the same names. Some providers can't use a CNAME for www; use an A record with the same address instead.</p>
					<h3>2. On the server, from the bench folder</h3>
					<div class="pb-domain__cmds">
						<code class="stu-mono">{{ dom.result.commands.join("\n") }}</code>
						<StudioButton size="sm" icon="Copy" @click="copy(dom.result.commands.join('\n'), 'cmds')">{{ dom.copied === "cmds" ? "Copied" : "Copy" }}</StudioButton>
					</div>
					<p class="pb-small">Run the certificate command once the DNS check passes. Then check again.</p>
				</template>
				<p class="pb-small">Checked {{ timeAgo(dom.result.checked_at) }} from this server.</p>
			</div>
			<template #footer>
				<StudioButton @click="dom.open = false">Close</StudioButton>
				<StudioButton variant="primary" icon="RefreshCw" :disabled="dom.loading" @click="checkDomain(dom.result && dom.result.domain)">Check again</StudioButton>
			</template>
		</StudioDialog>

		<StudioDialog :open="rob.open" title="robots.txt" subtitle="Tells search engine crawlers which addresses to leave alone." width="600px" @close="rob.open = false">
			<p v-if="rob.loading" class="pb-meta">Loading…</p>
			<div v-else-if="rob.data" class="pb-robots">
				<StudioField
					v-model="rob.text"
					label="Your own rules"
					type="textarea"
					mono
					:placeholder="rob.data.standard"
					hint="Leave empty for the standard rules, shown in grey. The sitemap line is added for you. It isn't a way to keep a page private."
				/>
				<div v-if="rob.data.warnings.length && rob.text.trim() === rob.data.text" class="pb-report is-warn" role="alert">
					<p class="pb-report__title"><StudioIcon name="TriangleAlert" :size="16" />Saved. Please check this before publishing</p>
					<ul>
						<li v-for="w in rob.data.warnings" :key="w" class="is-warning">{{ w }}</li>
					</ul>
				</div>
			</div>
			<p v-if="rob.error" class="pb-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ rob.error }}</p>
			<template #footer>
				<StudioButton @click="rob.open = false">Close</StudioButton>
				<StudioButton variant="primary" :disabled="rob.saving || rob.loading || !rob.data || rob.text.trim() === rob.data.text" @click="saveRobots">{{ rob.saving ? "Saving…" : "Save" }}</StudioButton>
			</template>
		</StudioDialog>

		<StudioDialog :open="an.open" title="Website analytics" width="520px" @close="an.open = false">
			<p v-if="an.loading" class="pb-meta">Loading…</p>
			<template v-else-if="an.form">
				<p class="pb-small pb-dialog-intro">Optional. Choose none to load no tracking code. Changes reach visitors with the next publication, and previews never send analytics.</p>
				<StudioField v-model="an.form.provider" label="Provider" type="select" :options="an.form.providers.map((o) => ({ value: o, label: o === 'Plausible' ? 'Plausible (no cookies)' : o }))" />
				<template v-if="an.form.provider === 'Plausible'">
					<StudioField v-model="an.form.domain" label="Site domain in Plausible" placeholder="example.com" mono required />
					<StudioField v-model="an.form.host" label="Plausible address" placeholder="https://plausible.io" hint="Leave empty for plausible.io; enter your own address if you host Plausible yourself." mono />
				</template>
				<StudioField v-if="an.form.provider === 'Google Analytics 4'" v-model="an.form.measurement_id" label="Measurement ID" placeholder="G-XXXXXXXXXX" hint="Google Analytics sets cookies; you may need visitors' consent first." mono required />
			</template>
			<p v-if="an.error" class="pb-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ an.error }}</p>
			<template #footer>
				<StudioButton @click="an.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="an.saving || an.loading || !an.form" @click="saveAnalytics">{{ an.saving ? "Saving…" : "Save" }}</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.pb-head {
	display: flex;
	align-items: flex-end;
	justify-content: space-between;
	gap: 20px;
	flex-wrap: wrap;
}
.pb-head h1 {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.pb-lead {
	margin-top: 8px;
	max-width: 680px;
	font-size: 16px;
	color: var(--stu-text-2);
}
.pb-notice {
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
.pb-grid {
	margin-top: 24px;
	display: grid;
	grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
	gap: 20px;
	align-items: start;
}
.pb-label {
	font: 700 11.5px/1 var(--stu-font-ui);
	letter-spacing: 0.14em;
	text-transform: uppercase;
	color: var(--stu-action);
	margin-bottom: 12px;
}
.pb-live__head {
	display: flex;
	align-items: center;
	gap: 10px;
}
.pb-live__head h2,
.pb-publish h2 {
	font-size: 22px;
	font-weight: 800;
	letter-spacing: -0.02em;
	color: var(--stu-navy);
}
.pb-dot {
	width: 10px;
	height: 10px;
	border-radius: 50%;
	background: var(--stu-success);
	box-shadow: 0 0 0 4px var(--stu-success-bg);
}
.pb-meta {
	margin-top: 8px;
	font-size: 14px;
	color: var(--stu-text-2);
	line-height: 1.55;
}
.pb-meta b {
	color: var(--stu-navy);
}
.pb-note {
	margin-top: 6px;
	font-size: 14px;
	color: var(--stu-navy);
}
.pb-routing {
	margin-top: 20px;
	padding-top: 18px;
	border-top: 1px solid var(--stu-border);
}
.pb-analytics .pb-meta a {
	margin-left: 4px;
	font-weight: 600;
}
.pb-dialog-intro {
	margin: 0 0 14px;
}
.pb-domain__lead {
	display: flex;
	align-items: center;
	gap: 10px;
	margin: 0 0 12px;
}
.pb-domain__checks {
	list-style: none;
	margin: 0 0 18px;
	padding: 0;
	display: grid;
	gap: 10px;
}
.pb-domain__checks li {
	display: grid;
	grid-template-columns: 20px 1fr;
	gap: 10px;
	align-items: start;
}
.pb-domain__checks p {
	margin: 2px 0 0;
	color: var(--stu-text-2);
	font-size: 13px;
	overflow-wrap: anywhere;
}
.pb-domain__checks .is-ok svg {
	color: var(--stu-success);
}
.pb-domain__checks .is-warn svg {
	color: var(--stu-warning);
}
.pb-domain__checks .is-fail svg {
	color: var(--stu-error);
}
.pb-domain__checks .is-skip svg {
	color: var(--stu-text-3);
}
.pb-domain h3 {
	font-size: 14px;
	margin: 16px 0 8px;
}
.pb-domain__table {
	width: 100%;
	border-collapse: collapse;
	font-size: 13px;
}
.pb-domain__table th,
.pb-domain__table td {
	text-align: left;
	padding: 6px 8px;
	border-bottom: 1px solid var(--stu-border);
	overflow-wrap: anywhere;
}
.pb-domain__table td:not(:last-child),
.pb-domain__table th:not(:last-child) {
	white-space: nowrap;
	overflow-wrap: normal;
}
.pb-domain__cmds {
	display: flex;
	gap: 8px;
	align-items: flex-start;
}
@media (max-width: 560px) {
	.pb-domain__cmds {
		flex-direction: column;
		align-items: stretch;
	}
}
.pb-domain__cmds code {
	flex: 1;
	white-space: pre-wrap;
	overflow-wrap: anywhere;
	background: var(--stu-canvas);
	border: 1px solid var(--stu-border);
	border-radius: 8px;
	padding: 10px 12px;
	font-size: 12px;
}
.pb-analytics__btn {
	margin-top: 10px;
}
.pb-routes {
	margin: 12px 0 0;
	padding: 0;
	list-style: none;
	display: flex;
	flex-wrap: wrap;
	gap: 6px;
}
.pb-routes li {
	padding: 4px 10px;
	border-radius: 999px;
	background: #f1f5f9;
	font-size: 12.5px;
	color: var(--stu-navy);
}
.pb-routes li.is-off {
	opacity: 0.5;
	text-decoration: line-through;
}
.pb-pending {
	margin: 12px 0 0;
	padding: 0;
	list-style: none;
	display: grid;
	gap: 6px;
}
.pb-pending li {
	display: flex;
	gap: 8px;
	align-items: center;
	font-size: 14px;
	color: var(--stu-navy);
}
.pb-pending li :deep(svg) {
	color: var(--stu-text-2);
}
.pb-more {
	color: var(--stu-text-2) !important;
}
.pb-report {
	margin: 16px 0 4px;
	padding: 12px 14px;
	border-radius: 12px;
	border: 1px solid var(--stu-border);
	font-size: 13.5px;
}
.pb-report.is-ok {
	background: var(--stu-success-bg);
	border-color: transparent;
}
.pb-report.is-bad {
	background: var(--stu-error-bg);
	border-color: transparent;
}
.pb-report.is-warn {
	background: var(--stu-warning-bg);
	border-color: transparent;
}
.pb-robots :deep(textarea) {
	min-height: 180px;
	font: 400 13px/1.55 var(--stu-font-mono);
}
.pb-report__title {
	display: flex;
	gap: 8px;
	align-items: center;
	font-weight: 700;
	color: var(--stu-navy);
}
.pb-report ul {
	margin: 8px 0 0;
	padding-left: 22px;
	display: grid;
	gap: 4px;
	line-height: 1.45;
}
.pb-report li.is-error {
	color: var(--stu-error);
}
.pb-report li.is-warning {
	color: var(--stu-warning);
}
.pb-report li b {
	color: var(--stu-navy);
	font-weight: 600;
}
.pb-publish :deep(.stu-field) {
	margin-top: 16px;
}
.pb-actions {
	margin-top: 14px;
	display: flex;
	flex-wrap: wrap;
	gap: 8px;
}
.pb-small {
	margin-top: 12px;
	display: flex;
	gap: 6px;
	align-items: flex-start;
	font-size: 12.5px;
	line-height: 1.5;
	color: var(--stu-text-2);
}
.pb-history {
	margin-top: 20px;
}
.pb-history__head {
	padding: 18px 20px 14px;
}
.pb-history__head h2 {
	font-size: 18px;
	font-weight: 800;
	color: var(--stu-navy);
}
.pb-history__head p {
	margin-top: 4px;
	font-size: 13.5px;
	color: var(--stu-text-2);
}
.pb-table {
	width: 100%;
	border-collapse: collapse;
	font-size: 14px;
}
.pb-table th {
	text-align: left;
	padding: 10px 16px;
	font: 600 12px/1 var(--stu-font-ui);
	letter-spacing: 0.04em;
	text-transform: uppercase;
	color: var(--stu-text-2);
	background: #fbfcfd;
	border-top: 1px solid var(--stu-border);
	border-bottom: 1px solid var(--stu-border);
}
.pb-table td {
	padding: 12px 16px;
	border-bottom: 1px solid var(--stu-border);
	vertical-align: middle;
}
.pb-table tr:last-child td {
	border-bottom: 0;
}
.pb-table .num {
	text-align: right;
	font-variant-numeric: tabular-nums;
}
.pb-seq {
	color: var(--stu-navy);
}
.pb-row-note {
	margin-left: 8px;
	color: var(--stu-text-2);
}
.pb-pin {
	margin-left: 8px;
	display: inline-flex;
	gap: 4px;
	align-items: center;
	font-size: 12px;
	color: var(--stu-action);
	font-weight: 600;
}
.pb-fail {
	display: block;
	margin-top: 4px;
	max-width: 360px;
	font-size: 12.5px;
	color: var(--stu-error);
	line-height: 1.4;
}
.pb-when {
	font-size: 13px;
}
.pb-when span {
	display: block;
	color: var(--stu-text-2);
	font-size: 12.5px;
	margin-top: 2px;
}
.pb-row-actions {
	text-align: right;
	white-space: nowrap;
}
.pb-row-actions :deep(.stu-btn) {
	margin-left: 6px;
}
.pb-none {
	text-align: center;
	color: var(--stu-text-2);
	padding: 28px;
}
.pb-log {
	margin-top: 20px;
}
.pb-log ul {
	list-style: none;
	margin: 0;
	padding: 0;
	display: grid;
	gap: 8px;
}
.pb-log li {
	display: flex;
	gap: 10px;
	align-items: center;
	font-size: 13.5px;
	color: var(--stu-navy);
}
.pb-log__when {
	margin-left: auto;
	color: var(--stu-text-2);
	font-size: 12.5px;
}
.pb-error {
	margin-top: 24px;
	display: flex;
	gap: 12px;
	align-items: flex-start;
	padding: 16px 18px;
	border-radius: 12px;
	background: var(--stu-error-bg);
	color: var(--stu-error);
}
.pb-error > div {
	flex: 1;
}
.pb-error p {
	color: var(--stu-navy);
	font-size: 13px;
	margin-top: 4px;
}
.pb-dialog-text {
	color: var(--stu-text-2);
	font-size: 14px;
	line-height: 1.6;
}
.pb-dialog-error {
	margin-top: 12px;
	display: flex;
	gap: 7px;
	color: var(--stu-error);
	font-size: 13px;
}
@media (max-width: 1000px) {
	.pb-grid {
		grid-template-columns: minmax(0, 1fr);
	}
}
@media (max-width: 760px) {
	.pb-table thead {
		display: none;
	}
	.pb-table,
	.pb-table tbody,
	.pb-table tr,
	.pb-table td {
		display: block;
	}
	.pb-table tr {
		padding: 12px 14px;
		border-bottom: 1px solid var(--stu-border);
	}
	.pb-table td {
		border: 0;
		padding: 4px 0;
	}
	.pb-table .num {
		display: none;
	}
	.pb-row-actions {
		text-align: left;
		white-space: normal;
	}
	.pb-row-actions :deep(.stu-btn) {
		margin: 6px 6px 0 0;
	}
}
</style>
