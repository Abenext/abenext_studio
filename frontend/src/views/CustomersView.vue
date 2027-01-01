<script setup>
// All customer websites, on the site where customers sign up. What needs attention is decided on the server
// (engine/customers.py); this screen changes no customer's site.
import { computed, onBeforeUnmount, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { copyText } from "@/lib/clipboard";
import { needsAttention, pick } from "@/lib/customers";
import { fileSize, timeAgo } from "@/lib/format";
import { day } from "@/lib/licence";
import "@/styles/screens.css";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const API = "abenext_studio.api.customers";
const LICENCE = { active: ["Active", "success"], grace: ["Renewal due", "warning"], read_only: ["View-only", "error"] };
const REQUEST = { "Waiting for approval": ["Waiting for you", "warning"], Approved: ["Approved, not created yet", "neutral"], Creating: ["Not finished", "warning"] };
const NOTE_ICON = { error: "CircleAlert", warning: "TriangleAlert", info: "Info" };

const data = ref(null);
const problem = ref("");
const done = ref("");
const copied = ref("");
const busy = ref("");
const filter = reactive({ search: "", only: "all" });
const declining = reactive({ request: null, error: "" });
// Deleting a website or a whole account (test sites): the owner types the address to confirm.
const deleting = reactive({ w: null, whole: false, typed: "", error: "" });
function askDelete(w, whole) {
	Object.assign(deleting, { w, whole, typed: "", error: "" });
}
async function confirmDelete() {
	const { w, whole } = deleting;
	busy.value = "delete";
	try {
		const d = w.deletion;
		take(await call(`${API}.${whole ? "delete_account" : "delete_website"}`, { name: whole ? d.account : d.website }, { http: "POST" }));
		done.value = whole ? `${d.account_name}: its websites are deleted within a minute, then the account is closed.` : `${w.address || w.site} is deleted within a minute.`;
		deleting.w = null;
	} catch (e) {
		deleting.error = e.message;
	} finally {
		busy.value = "";
	}
}
let timer = 0;
let gone = false;

const attention = computed(() => data.value.websites.filter(needsAttention).length);
const shown = computed(() => pick(data.value.websites, filter));

function take(next) {
	data.value = next;
	clearTimeout(timer);
	if (next.looking && !gone) timer = setTimeout(load, 3000);
}
async function load() {
	try {
		take(await call(`${API}.get_customers`));
		problem.value = "";
	} catch (e) {
		problem.value = e.message;
	}
}
async function look() {
	problem.value = "";
	try {
		take(await call(`${API}.look_again`, {}, { http: "POST" }));
	} catch (e) {
		problem.value = e.message;
	}
}
if (boot.customers) load().then(() => data.value && data.value.stale && !data.value.looking && look());
onBeforeUnmount(() => {
	gone = true;
	clearTimeout(timer);
});

async function updateAll() {
	busy.value = "update";
	problem.value = "";
	try {
		take(await call(`${API}.update_all`, {}, { http: "POST" }));
		done.value = "The server helper starts updating within a minute.";
	} catch (e) {
		problem.value = e.message;
	} finally {
		busy.value = "";
	}
}

async function hold(account, on) {
	busy.value = account.name;
	problem.value = "";
	done.value = "";
	try {
		take(await call(`${API}.hold`, { name: account.name, on: on ? 1 : 0 }, { http: "POST" }));
		done.value = on ? `${account.account_name} is on hold: its websites won't be paused or deleted.` : `${account.account_name} is no longer on hold.`;
	} catch (e) {
		problem.value = e.message;
	} finally {
		busy.value = "";
	}
}

function lapseStage(a) {
	if (a.hold) return ["On hold", "info"];
	if (a.paused_on) return ["Paused", "error"];
	if (a.licence_state === "grace") return ["Payment due", "warning"];
	if (a.licence_state === "read_only" && a.lapse_reason !== "expired") return ["Not active: " + (a.lapse_reason || "unknown"), "neutral"];
	return ["Not active", "warning"];
}

async function answer(request, approve) {
	busy.value = request.name;
	done.value = "";
	const target = approve ? problem : null;
	try {
		take(await call(`${API}.answer`, { name: request.name, approve }, { http: "POST" }));
		done.value = approve ? `${request.business} is approved. ${request.person} got an email with the link to create the website.` : `${request.business} is declined. ${request.person} got an email.`;
		declining.request = null;
	} catch (e) {
		if (target) target.value = e.message;
		else declining.error = e.message;
	} finally {
		busy.value = "";
	}
}
async function copy(text) {
	try {
		await copyText(text);
		copied.value = text;
	} catch (e) {
		problem.value = e.message;
	}
}
</script>

<template>
	<StudioCard v-if="!boot.customers">
		<StudioEmptyState icon="Store" title="Nothing to see here">This list exists only on the site where customers sign up, for its System Managers.</StudioEmptyState>
	</StudioCard>
	<div v-else>
		<header class="sc-head">
			<div>
				<p class="stu-eyebrow">Manage</p>
				<h1>Customers</h1>
				<p class="sc-head__lead">Every website on this server, and what needs your attention. You see numbers and dates here, never what a customer wrote.</p>
			</div>
			<div v-if="data" class="sc-save">
				<span role="status">{{ data.looking ? "Looking at every site…" : data.looked_on ? `Seen ${timeAgo(data.looked_on)}` : "" }}</span>
				<StudioButton icon="RefreshCw" :disabled="data.looking" @click="look">Look again</StudioButton>
			</div>
		</header>

		<p v-if="problem" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" /><span>{{ problem }} <button v-if="!data" type="button" class="sc-link" @click="load">Try again</button></span></p>
		<p v-if="done" class="sc-notice" role="status"><StudioIcon name="CircleCheck" :size="16" />{{ done }}</p>
		<span v-if="!data && !problem" class="stu-skeleton cu-skel" aria-busy="true"></span>

		<template v-if="data">
			<div v-if="data.closed.length || data.few_spares || data.update" class="cu-desk">
				<div v-if="data.closed.length" class="cu-note is-warning">
					<StudioIcon name="TriangleAlert" :size="16" />
					<div>Nobody can sign up at the moment. {{ data.closed.join(" ") }} <a class="sc-link" href="/app/studio-sign-up-settings">Open the settings</a></div>
				</div>
				<div v-if="data.update" class="cu-note is-warning">
					<StudioIcon name="TriangleAlert" :size="16" />
					<div>
						{{ data.update.count === 1 ? "One site isn't" : `${data.update.count} sites aren't` }} updated to the installed Studio version, counting spare sites and this one.
						<template v-if="data.helper">
							<span v-if="data.helper.update_requested_on"> The server helper is updating them; look again in a few minutes.</span>
							<div v-else class="cu-cmd"><StudioButton size="sm" icon="RefreshCw" :disabled="busy === 'update'" @click="updateAll">Update all websites</StudioButton></div>
						</template>
						<template v-else>
							Update in the server's terminal, then look again:
							<div class="cu-cmd"><code dir="ltr">{{ data.update.command }}</code><StudioButton size="sm" icon="Copy" aria-label="Copy the command that updates the websites" @click="copy(data.update.command)">{{ copied === data.update.command ? "Copied" : "Copy" }}</StudioButton></div>
						</template>
					</div>
				</div>
				<div v-if="data.few_spares" class="cu-note is-warning">
					<StudioIcon name="TriangleAlert" :size="16" />
					<div>
						{{ data.spares === 0 ? "No spare sites are left, so no new website can be created." : `Only ${data.spares} spare ${data.spares === 1 ? "site is" : "sites are"} left for new customers.` }}
						<template v-if="data.helper"> The server helper makes more within a few minutes.</template>
						<template v-else>
							Prepare more in the server's terminal:
							<div class="cu-cmd"><code dir="ltr">{{ data.prepare }}</code><StudioButton size="sm" icon="Copy" aria-label="Copy the command for spare sites" @click="copy(data.prepare)">{{ copied === data.prepare ? "Copied" : "Copy" }}</StudioButton></div>
						</template>
					</div>
				</div>
			</div>

			<StudioCard v-if="data.helper && data.helper.log.length" class="cu-requests">
				<h2 class="sc-h2">Server helper</h2>
				<ul class="cu-list">
					<li v-for="(l, i) in data.helper.log" :key="i" class="cu-request">
						<div class="cu-main">
							<b>{{ l.action }}<template v-if="l.target"> · <span dir="ltr">{{ l.target }}</span></template></b>
							<StudioBadge :tone="l.ok ? 'success' : 'error'" dot>{{ l.ok ? "Done" : "Didn't work" }}</StudioBadge>
							<span class="cu-sub">{{ l.message }}</span>
							<span class="cu-sub">{{ timeAgo(l.creation) }}</span>
						</div>
					</li>
				</ul>
			</StudioCard>

			<StudioCard v-if="data.unpaid && data.unpaid.length" class="cu-requests">
				<h2 class="sc-h2">Accounts that stopped paying</h2>
				<p class="cu-sub">After the grace period an account's websites are paused, then deleted with their data {{ data.keep_days }} days later. Hold stops both while you talk to the customer.</p>
				<ul class="cu-list">
					<li v-for="a in data.unpaid" :key="a.name" class="cu-request">
						<div class="cu-main">
							<b>{{ a.account_name }}</b>
							<StudioBadge :tone="lapseStage(a)[1]" dot>{{ lapseStage(a)[0] }}</StudioBadge>
							<span class="cu-sub"><a :href="`mailto:${a.user}`">{{ a.user }}</a> · {{ a.websites }} {{ a.websites === 1 ? "website" : "websites" }}</span>
							<span v-if="a.grace_until && !a.paused_on" class="cu-sub">Websites keep working until {{ a.grace_until }}</span>
							<span v-if="a.paused_on" class="cu-sub">Paused on {{ a.paused_on }}<template v-if="a.delete_on">; deleted on <b>{{ a.delete_on }}</b></template></span>
						</div>
						<div class="cu-actions">
							<StudioButton size="sm" :disabled="!!busy" :aria-label="`${a.hold ? 'Release' : 'Hold'} ${a.account_name}`" @click="hold(a, !a.hold)">{{ busy === a.name ? "Saving…" : a.hold ? "Release hold" : "Hold" }}</StudioButton>
						</div>
					</li>
				</ul>
			</StudioCard>

			<StudioCard v-if="data.requests.length" class="cu-requests">
				<h2 class="sc-h2">New requests</h2>
				<ul class="cu-list">
					<li v-for="r in data.requests" :key="r.name" class="cu-request">
						<div class="cu-main">
							<b>{{ r.business }}</b>
							<StudioBadge :tone="REQUEST[r.status][1]" dot>{{ REQUEST[r.status][0] }}</StudioBadge>
							<span class="cu-sub">{{ r.person }}, <a :href="`mailto:${r.email}`">{{ r.email }}</a></span>
							<span class="cu-sub" dir="ltr">{{ r.address }}</span>
							<span v-if="r.confirmed_on" class="cu-sub">Asked {{ timeAgo(r.confirmed_on) }}</span>
							<span v-if="r.last_error" class="cu-sub is-error">Last attempt: {{ r.last_error }}</span>
						</div>
						<div v-if="r.status === 'Waiting for approval'" class="cu-actions">
							<StudioButton size="sm" variant="primary" :disabled="!!busy" :aria-label="`Approve ${r.business}`" @click="answer(r, true)">{{ busy === r.name && !declining.request ? "Sending…" : "Approve" }}</StudioButton>
							<StudioButton size="sm" :disabled="!!busy" :aria-label="`Decline ${r.business}`" @click="Object.assign(declining, { request: r, error: '' })">Decline</StudioButton>
						</div>
					</li>
				</ul>
			</StudioCard>

			<StudioCard class="cu-sites">
				<div class="cu-bar">
					<h2 class="sc-h2">Websites</h2>
					<div class="cu-seg" role="group" aria-label="Which websites">
						<button type="button" :aria-pressed="filter.only === 'all'" @click="filter.only = 'all'">All {{ data.websites.length }}</button>
						<button type="button" :aria-pressed="filter.only === 'attention'" @click="filter.only = 'attention'">Need attention {{ attention }}</button>
					</div>
					<label class="cu-search"><StudioIcon name="Search" :size="16" /><span class="stu-sr-only">Search websites</span><input v-model="filter.search" type="search" placeholder="Name, address or email" maxlength="80" /></label>
				</div>
				<ul v-if="shown.length" class="cu-list">
					<li v-for="w in shown" :key="w.site" class="cu-site">
						<div class="cu-main">
							<b>{{ w.name }}</b>
							<StudioBadge v-if="w.licence" :tone="w.licence.activated ? LICENCE[w.licence.state][1] : 'neutral'" dot>{{ w.licence.activated ? LICENCE[w.licence.state][0] : "Not activated" }}</StudioBadge>
							<span class="cu-sub" dir="ltr"><a v-if="w.url" :href="w.url" target="_blank" rel="noopener">{{ w.address || w.site }}</a><template v-else>{{ w.site }}</template><template v-if="w.address && w.address !== w.site"> ({{ w.site }})</template></span>
							<span v-if="w.customer" class="cu-sub">{{ w.customer.person }}, <a :href="`mailto:${w.customer.email}`">{{ w.customer.email }}</a></span>
							<span v-else class="cu-sub">Not made by a sign-up</span>
						</div>
						<dl v-if="w.licence" class="cu-facts">
							<div><dt>Paid until</dt><dd>{{ w.licence.paid_through ? day(w.licence.paid_through) : "–" }}</dd></div>
							<div><dt>Last used</dt><dd>{{ w.active ? timeAgo(w.active) : "Never" }}</dd></div>
							<div><dt>Published</dt><dd>{{ w.published ? timeAgo(w.published) : "Not yet" }}</dd></div>
							<div><dt>Enquiries in 30 days</dt><dd>{{ w.enquiries }}</dd></div>
							<div><dt>People</dt><dd>{{ w.people }}</dd></div>
							<div><dt>Files</dt><dd>{{ fileSize(w.bytes) }}</dd></div>
						</dl>
						<div v-if="w.deletion" class="cu-actions cu-del">
							<StudioBadge v-if="w.deletion.removed" tone="error" dot>{{ w.deletion.delete_on ? `Deleted on ${day(w.deletion.delete_on)}` : "Removed" }}</StudioBadge>
							<template v-else>
								<StudioButton size="sm" icon="Trash2" :disabled="!!busy" :aria-label="`Delete ${w.name}`" @click="askDelete(w, false)">Delete website</StudioButton>
								<StudioButton size="sm" :disabled="!!busy" :aria-label="`Delete the account ${w.deletion.account_name}`" @click="askDelete(w, true)">Delete account</StudioButton>
							</template>
						</div>
						<ul v-if="w.notes.length" class="cu-notes">
							<li v-for="n in w.notes" :key="n.kind" class="cu-note" :class="`is-${n.tone}`">
								<StudioIcon :name="NOTE_ICON[n.tone]" :size="16" />
								<div>{{ n.text }}<div v-if="n.command" class="cu-cmd"><code dir="ltr">{{ n.command }}</code><StudioButton size="sm" icon="Copy" :aria-label="`Copy the command for ${w.name}`" @click="copy(n.command)">{{ copied === n.command ? "Copied" : "Copy" }}</StudioButton></div></div>
							</li>
						</ul>
					</li>
				</ul>
				<p v-else class="sc-text">{{ data.websites.length ? "No website matches." : data.looking || !data.looked_on ? "The websites appear here in a moment." : "There are no customer websites on this server yet." }}</p>
			</StudioCard>
		</template>

		<StudioDialog :open="!!deleting.w" :title="deleting.w ? (deleting.whole ? `Delete the account ${deleting.w.deletion.account_name}?` : `Delete ${deleting.w.name}?`) : 'Delete'" width="480px" @close="deleting.w = null">
			<template v-if="deleting.w">
				<p v-if="deleting.whole">All {{ deleting.w.deletion.account_websites }} {{ deleting.w.deletion.account_websites === 1 ? "website" : "websites" }} of this account and all their data are deleted within about a minute. The account is closed and {{ deleting.w.deletion.account_user }} can no longer sign in. The customer gets no email.</p>
				<p v-else>The website, its data and its certificate are deleted within about a minute, and its place on the plan is freed. The account stays.</p>
				<p><b>This can't be undone.</b> Type <code dir="ltr">{{ deleting.w.site }}</code> to confirm.</p>
				<input v-model="deleting.typed" class="cu-confirm" type="text" dir="ltr" autocomplete="off" spellcheck="false" :aria-label="`Type ${deleting.w.site} to confirm`" />
				<p v-if="deleting.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ deleting.error }}</p>
			</template>
			<template #footer>
				<StudioButton @click="deleting.w = null">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="!!busy || !deleting.w || deleting.typed.trim() !== deleting.w.site" @click="confirmDelete">{{ busy === "delete" ? "Deleting…" : deleting.whole ? "Delete account" : "Delete website" }}</StudioButton>
			</template>
		</StudioDialog>

		<StudioDialog :open="!!declining.request" :title="declining.request ? `Decline ${declining.request.business}?` : 'Decline'" width="460px" @close="declining.request = null">
			<p v-if="declining.request">{{ declining.request.person }} gets an email that you can't create a website at the moment. The address becomes free again.</p>
			<p v-if="declining.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ declining.error }}</p>
			<template #footer>
				<StudioButton @click="declining.request = null">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="!!busy" @click="answer(declining.request, false)">Decline request</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.cu-skel { display: block; height: 220px; margin-top: 24px; border-radius: 16px; }
.cu-desk { display: grid; gap: 10px; margin-top: 20px; }
.cu-requests, .cu-sites { margin-top: 20px; }
.cu-list { display: grid; margin: 12px 0 0; padding: 0; list-style: none; }
.cu-list > li { padding: 16px 0; border-top: 1px solid var(--stu-border); }
.cu-list > li:last-child { padding-bottom: 0; }
.cu-request { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; }
.cu-main { display: flex; flex: 1 1 260px; flex-wrap: wrap; align-items: center; gap: 4px 10px; min-width: 0; font-size: 15px; color: var(--stu-navy); overflow-wrap: anywhere; }
.cu-sub { flex: 0 0 100%; min-width: 0; font-size: 13px; line-height: 1.5; color: var(--stu-text-2); text-align: start; }
.cu-sub a { color: var(--stu-action); }
.cu-sub.is-error { color: var(--stu-error); }
.cu-actions { display: flex; align-items: flex-start; gap: 8px; }
.cu-del { flex-wrap: wrap; margin-top: 10px; }
.cu-confirm { width: 100%; min-height: 44px; padding: 8px 12px; border: 1px solid var(--stu-border); border-radius: 10px; font: 16px var(--stu-font-ui); }
.cu-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
.cu-bar .sc-h2 { margin-inline-end: auto; }
.cu-seg { display: flex; padding: 3px; border-radius: 10px; background: var(--stu-frost); }
.cu-seg button { min-height: 34px; padding: 0 12px; border: 0; border-radius: 8px; background: none; font: 600 13px/1 var(--stu-font-ui); color: var(--stu-text-2); cursor: pointer; }
.cu-seg button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); box-shadow: 0 1px 3px rgb(7 27 58 / 14%); }
.cu-search { display: flex; flex: 0 1 260px; align-items: center; gap: 8px; min-width: 0; height: 40px; padding: 0 12px; border: 1px solid var(--stu-border); border-radius: 10px; color: var(--stu-text-2); }
.cu-search:focus-within { outline: 2px solid var(--stu-action); outline-offset: 1px; }
.cu-search input { flex: 1; min-width: 0; border: 0; outline: 0; background: none; font: 14px/1.4 var(--stu-font-ui); color: var(--stu-navy); }
.cu-facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px 16px; margin: 12px 0 0; }
.cu-facts dt { font-size: 12px; color: var(--stu-text-2); }
.cu-facts dd { margin: 2px 0 0; font-size: 14px; font-weight: 600; color: var(--stu-navy); }
.cu-notes { display: grid; gap: 8px; margin: 12px 0 0; padding: 0; list-style: none; }
.cu-note { display: grid; grid-template-columns: 16px minmax(0, 1fr); gap: 8px; padding: 10px 12px; border-radius: 10px; font-size: 13.5px; line-height: 1.5; color: var(--stu-navy); background: var(--stu-frost); }
.cu-note > .stu-icon { margin-top: 2px; color: var(--stu-text-2); }
.cu-note.is-warning { background: var(--stu-warning-bg); }
.cu-note.is-warning > .stu-icon { color: var(--stu-warning); }
.cu-note.is-error { background: var(--stu-error-bg); }
.cu-note.is-error > .stu-icon { color: var(--stu-error); }
.cu-cmd { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 8px; }
.cu-cmd code { flex: 1 1 240px; min-width: 0; padding: 8px 10px; border-radius: 8px; background: #fff; font: 12.5px/1.5 var(--stu-font-mono, monospace); overflow-wrap: anywhere; user-select: all; }
</style>
