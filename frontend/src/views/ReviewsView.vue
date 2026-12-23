<script setup>
// Client review: private links to the draft, what clients wrote, and whether they approved.
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { timeAgo } from "@/lib/format";
import { approvalText, invitation, linkState } from "@/lib/reviews";
import "@/styles/screens.css";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const API = "abenext_studio.api.reviews.";
const data = ref(null);
const error = ref("");
const notice = ref("");
const busy = ref("");
const showDone = ref(false);
const make = reactive({ open: false, label: "", days: 14, error: "", link: null });
const extend = reactive({ link: null, days: 14 });
const reply = reactive({ name: null, text: "" });

const date = (v) => new Date(v.replace(" ", "T")).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
const dayOptions = computed(() => (data.value ? data.value.days.map((d) => ({ value: d, label: `${d} days` })) : []));
const visible = (link) => link.comments.filter((c) => showDone.value || c.status === "Open");
const doneCount = computed(() => (data.value ? data.value.links.reduce((n, l) => n + l.comments.filter((c) => c.status === "Done").length, 0) : 0));

function show(d) {
	data.value = d;
	boot.reviews_open = d.open;
}
async function load() {
	error.value = "";
	try {
		show(await call(API + "list_reviews"));
	} catch (e) {
		error.value = e.message;
	}
}
onMounted(load);
async function run(key, method, args) {
	busy.value = key;
	error.value = notice.value = "";
	try {
		show(await call(API + method, args, { http: "POST" }));
		return true;
	} catch (e) {
		if (method === "create_link") make.error = e.message;
		else error.value = e.message;
		return false;
	} finally {
		busy.value = "";
	}
}
function start() {
	Object.assign(make, { open: true, label: "", days: 14, error: "", link: null });
}
async function create() {
	make.error = "";
	if (await run("create", "create_link", { label: make.label, days: Number(make.days) })) make.link = data.value.links[0];
}
async function copy(text, message) {
	try {
		await navigator.clipboard.writeText(text);
		notice.value = message;
	} catch {
		notice.value = "";
		error.value = "The browser didn't allow copying. Select the link and copy it yourself.";
	}
}
const message = (link) => invitation(link, boot.website.website_name, date(link.expires_at));
async function saveExtend() {
	const link = extend.link;
	extend.link = null;
	if (await run(link.name, "extend_link", { name: link.name, days: Number(extend.days) })) notice.value = `The link for ${link.label} works for ${extend.days} more days.`;
}
async function sendReply(comment) {
	if (await run(comment.name, "answer_comment", { name: comment.name, reply: reply.text })) reply.name = null;
}
</script>

<template>
	<div>
		<header class="sc-head">
			<div>
				<p class="stu-eyebrow">Manage</p>
				<h1>Client review</h1>
				<p class="sc-head__lead">Send a private link to the draft website. Your client can look through it, comment and approve, without a login.</p>
			</div>
			<StudioButton v-if="data && data.can_share" variant="primary" icon="Plus" :disabled="!data.pages" @click="start">New review link</StudioButton>
		</header>
		<p v-if="error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ error }}</p>
		<p v-if="notice" class="sc-notice" role="status"><StudioIcon name="Check" :size="16" />{{ notice }}</p>
		<span v-if="!data && !error" class="stu-skeleton cr-wait" aria-busy="true"></span>

		<template v-if="data">
			<StudioCard v-if="!data.links.length" class="cr-card">
				<StudioEmptyState icon="MessageCircle" title="No review links yet">
					<p v-if="data.pages">Clients see the {{ data.pages }} included {{ data.pages === 1 ? "page" : "pages" }} as they are now, and any change you make while the link is open.</p>
					<p v-else>Include at least one page in the website first. Clients see only those pages.</p>
				</StudioEmptyState>
			</StudioCard>
			<label v-if="doneCount" class="cr-toggle"><input v-model="showDone" type="checkbox" /> Show comments that are done ({{ doneCount }})</label>

			<StudioCard v-for="l in data.links" :key="l.name" class="cr-card">
				<div class="cr-head">
					<div>
						<h2 class="sc-h2">{{ l.label }} <StudioBadge :tone="linkState(l).tone" dot>{{ linkState(l).label }}</StudioBadge></h2>
						<p class="sc-small">
							{{ l.open ? `Works until ${date(l.expires_at)}` : l.disabled ? "Nobody can open it" : `Ended on ${date(l.expires_at)}` }} · made by {{ l.created_by_name }} ·
							{{ l.opened_count ? `opened ${l.opened_count} ${l.opened_count === 1 ? "time" : "times"}, last ${timeAgo(l.last_opened)}` : "not opened yet" }}
						</p>
					</div>
					<div v-if="data.can_share" class="cr-actions">
						<template v-if="l.url">
							<StudioButton size="sm" icon="Copy" @click="copy(l.url, 'The link was copied.')">Copy link</StudioButton>
							<StudioButton size="sm" icon="ExternalLink" :href="l.url" target="_blank" rel="noopener">Open</StudioButton>
						</template>
						<StudioButton size="sm" :disabled="Boolean(busy)" @click="Object.assign(extend, { link: l, days: 14 })">{{ l.open ? "Extend" : "Open again" }}</StudioButton>
						<StudioButton v-if="l.open" size="sm" variant="ghost" :disabled="Boolean(busy)" @click="run(l.name, 'turn_off_link', { name: l.name })">Turn off</StudioButton>
					</div>
				</div>
				<p v-if="l.approved_at" class="cr-approved" :class="{ 'is-old': l.changes_since }">
					<StudioIcon :name="l.changes_since ? 'TriangleAlert' : 'CircleCheck'" :size="17" />
					<span><b>Approved by {{ l.approved_by_name }}</b> on {{ date(l.approved_at) }}. {{ approvalText(l) }}</span>
				</p>
				<ul v-if="visible(l).length" class="cr-list">
					<li v-for="c in visible(l)" :key="c.name">
						<p class="sc-small"><b>{{ c.author_name }}</b> · <RouterLink v-if="c.page" :to="`/editor/${c.page}`">{{ c.page_title }}</RouterLink><template v-else>Whole website</template> · {{ timeAgo(c.creation) }}</p>
						<p class="cr-message">{{ c.message }}</p>
						<p v-if="c.reply && reply.name !== c.name" class="cr-reply"><b>Your reply</b><br />{{ c.reply }}</p>
						<div v-if="reply.name === c.name" class="cr-form">
							<StudioField v-model="reply.text" :label="`Reply to ${c.author_name}`" type="textarea" :maxlength="2000" hint="Your client sees it under the comment when they open the link." />
							<div class="cr-actions">
								<StudioButton size="sm" variant="primary" :disabled="Boolean(busy) || reply.text.trim() === (c.reply || '')" @click="sendReply(c)">{{ busy === c.name ? "Saving…" : "Save reply" }}</StudioButton>
								<StudioButton size="sm" @click="reply.name = null">Cancel</StudioButton>
							</div>
						</div>
						<div v-else class="cr-actions">
							<StudioButton size="sm" :icon="c.status === 'Open' ? 'Check' : 'RotateCcw'" :disabled="Boolean(busy)" @click="run(c.name, 'answer_comment', { name: c.name, status: c.status === 'Open' ? 'Done' : 'Open' })">{{ c.status === "Open" ? "Mark done" : "Open again" }}</StudioButton>
							<StudioButton size="sm" variant="ghost" @click="Object.assign(reply, { name: c.name, text: c.reply || '' })">{{ c.reply ? "Change reply" : "Reply" }}</StudioButton>
						</div>
					</li>
				</ul>
				<p v-else class="sc-text">{{ l.comments.length ? "Every comment is done." : "No comments yet." }}</p>
			</StudioCard>
		</template>

		<StudioDialog :open="make.open" :title="make.link ? 'The link is ready' : 'New review link'" width="500px" @close="make.open = false">
			<template v-if="!make.link">
				<StudioField v-model="make.label" label="Who is it for?" placeholder="For example, the client's name" :maxlength="80" required :error="make.error || null" />
				<StudioField v-model="make.days" label="It works for" type="select" :options="dayOptions" />
				<p class="sc-small cr-hint">Anyone with the link can see the draft, so send it only to people who should. You can turn it off at any time.</p>
			</template>
			<template v-else>
				<p class="sc-text">Send this to {{ make.link.label }}:</p>
				<textarea class="cr-invite" readonly rows="7" aria-label="Message with the link" :value="message(make.link)" @focus="$event.target.select()"></textarea>
				<p v-if="notice" class="sc-small" role="status">{{ notice }}</p>
			</template>
			<template #footer>
				<StudioButton @click="make.open = false">{{ make.link ? "Close" : "Cancel" }}</StudioButton>
				<StudioButton v-if="!make.link" variant="primary" :disabled="Boolean(busy) || !make.label.trim()" @click="create">{{ busy === "create" ? "Creating…" : "Create link" }}</StudioButton>
				<StudioButton v-else variant="primary" icon="Copy" @click="copy(message(make.link), 'Copied. Paste it into WhatsApp or an email.')">Copy message</StudioButton>
			</template>
		</StudioDialog>
		<StudioDialog :open="Boolean(extend.link)" title="How much longer?" width="400px" @close="extend.link = null">
			<StudioField v-model="extend.days" label="From today" type="select" :options="dayOptions" />
			<template #footer>
				<StudioButton @click="extend.link = null">Cancel</StudioButton>
				<StudioButton variant="primary" @click="saveExtend">Save</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.cr-wait { display: block; height: 300px; margin-top: 24px; border-radius: 14px; }
.cr-card { margin-top: 20px; }
.cr-toggle { display: flex; align-items: center; gap: 8px; margin-top: 18px; font-size: 14px; color: var(--stu-text-2); }
.cr-head { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 12px 20px; }
.cr-head h2 { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 4px; overflow-wrap: anywhere; }
.cr-actions { display: flex; flex-wrap: wrap; gap: 6px; }
.cr-approved { display: flex; gap: 9px; margin-top: 16px; padding: 11px 14px; border-radius: 10px; background: var(--stu-success-bg); color: var(--stu-success); font-size: 14px; line-height: 1.45; }
.cr-approved.is-old { background: var(--stu-warning-bg); color: var(--stu-warning); }
.cr-approved > :first-child { flex: none; margin-top: 1px; }
.cr-list { margin: 16px 0 0; padding: 0; list-style: none; }
.cr-list li { padding: 14px 0; border-top: 1px solid var(--stu-border); }
.cr-list li:last-child { padding-bottom: 0; }
.cr-message { max-width: 75ch; margin: 5px 0 10px; line-height: 1.55; white-space: pre-line; overflow-wrap: anywhere; }
.cr-reply { max-width: 75ch; margin: 0 0 10px; padding: 9px 13px; border-radius: 9px; background: var(--stu-frost); font-size: 14px; line-height: 1.5; white-space: pre-line; overflow-wrap: anywhere; }
.cr-form { display: grid; gap: 10px; max-width: 640px; }
.cr-hint { margin-top: 14px; }
.cr-invite { width: 100%; margin-top: 10px; padding: 11px 13px; border: 1px solid var(--stu-border-strong); border-radius: 10px; background: var(--stu-frost); color: var(--stu-navy); font: 400 14px/1.5 var(--stu-font-ui); resize: none; }
</style>
