<script setup>
// Integrations: where website enquiries go, and analytics. Every state shown is what happened on this site.
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import "@/styles/screens.css";
import AiCard from "@/components/ai/AiCard.vue";
import ErpProductsCard from "@/components/erp/ErpProductsCard.vue";
import AnalyticsDialog from "@/components/publish/AnalyticsDialog.vue";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const data = ref(null);
const loadError = ref("");
const recipients = ref("");
const busy = ref("");
const mail = reactive({ error: "", done: "" });
const crm = reactive({ error: "", done: "" });
const analytics = reactive({ open: false, done: "" });
const engage = reactive({ error: "", done: "", line: "", on: false });

function show(d) {
	data.value = d;
	recipients.value = d.email.own;
	engage.on = d.engage.enabled;
	engage.line = "";
}
async function load() {
	loadError.value = "";
	try {
		show(await call("abenext_studio.api.integrations.get_integrations"));
	} catch (e) {
		loadError.value = e.message;
	}
}
onMounted(load);

async function run(name, box, method, params, done) {
	busy.value = name;
	Object.assign(box, { error: "", done: "" });
	try {
		const res = await call(`abenext_studio.api.integrations.${method}`, params, { http: "POST" });
		if (res.enquiries) show(res);
		box.done = typeof done === "function" ? done(res) : done;
	} catch (e) {
		box.error = e.message;
	} finally {
		busy.value = "";
	}
}
const saveRecipients = () => run("recipients", mail, "save_integrations", { changes: { recipients: recipients.value } }, "Saved.");
const test = () => run("test", mail, "send_test_email", {}, (r) => `Sent to ${r.sent_to.join(", ")}. Check that it arrived.`);
const setCrm = (on) => run("crm", crm, "save_integrations", { changes: { crm: on } }, on ? "On. New enquiries are added to Leads." : "Off. Enquiries stay in Studio.");
const catchUp = () => run("catchup", crm, "add_waiting_to_crm", {}, (r) => (r.added === 1 ? "1 enquiry was added." : `${r.added} enquiries were added.`));

const saveEngage = () =>
	run("engage", engage, "save_engage", { base_rev: data.value.engage.draft_rev, enabled: engage.on ? 1 : 0, line: engage.line.trim() }, () =>
		data.value.engage.published ? "Saved. Publish your website to apply it." : "Saved. It appears when you publish your website."
	);
const engageChanged = computed(() => engage.on !== data.value.engage.enabled || Boolean(engage.line.trim()));

const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const mailState = computed(() => {
	const e = data.value.email;
	if (!e.recipients.length) return { label: "No address", tone: "warning" };
	if (!e.can_send) return { label: "Can't send", tone: "warning" };
	if (e.last && e.last.status === "Error") return { label: "Last email failed", tone: "error" };
	return { label: "On", tone: "success" };
});
const crmState = computed(() => {
	const c = data.value.crm;
	if (!c.available) return { label: "Needs ERPNext", tone: "neutral" };
	if (!c.enabled) return { label: "Off", tone: "neutral" };
	return c.error ? { label: "Has a problem", tone: "error" } : { label: "On", tone: "success" };
});
const analyticsState = computed(() => {
	const a = data.value.analytics;
	if (a.provider === a.off) return a.live_provider && a.live_provider !== a.off ? { label: "Off after publishing", tone: "warning" } : { label: "Off", tone: "neutral" };
	return a.live_provider === a.provider ? { label: "On", tone: "success" } : { label: "On after publishing", tone: "warning" };
});
const engageState = computed(() => {
	const g = data.value.engage;
	if (!g.enabled) return g.live ? { label: "Off after publishing", tone: "warning" } : { label: "Off", tone: "neutral" };
	return g.live ? { label: "On", tone: "success" } : { label: "On after publishing", tone: "warning" };
});
</script>

<template>
	<div>
		<header class="sc-head">
			<div>
				<p class="stu-eyebrow">Manage</p>
				<h1>Integrations</h1>
				<p class="sc-head__lead">Where your website's enquiries go, how you measure visits, and chat with visitors. ERPNext is optional.</p>
			</div>
		</header>
		<p v-if="loadError" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ loadError }} <button type="button" class="sc-link" @click="load">Try again</button></p>
		<span v-if="!data && !loadError" class="stu-skeleton in-wait" aria-busy="true"></span>

		<template v-if="data">
			<StudioCard class="in-top">
				<h2 class="sc-h2">Enquiries from your website</h2>
				<p class="sc-text">
					<template v-if="data.enquiries.total">
						{{ plural(data.enquiries.total, "enquiry", "enquiries") }} so far, {{ data.enquiries.recent }} in the last 30 days. The last one came {{ timeAgo(data.enquiries.last) }}.
						<RouterLink to="/enquiries">Open enquiries</RouterLink>
					</template>
					<template v-else>No enquiries yet.</template>
					Every enquiry is saved here first, whatever happens to the email or ERPNext.
				</p>
				<p v-if="data.enquiries.pages.length" class="sc-text">
					Enquiry form on:
					<template v-for="(p, i) in data.enquiries.pages" :key="p.name"><RouterLink :to="`/editor/${p.name}`">{{ p.title }}</RouterLink>{{ i < data.enquiries.pages.length - 1 ? ", " : "." }}</template>
				</p>
				<p v-else class="sc-text">No page has an enquiry form yet. Add the “Enquiry form” section to a page in the <RouterLink to="/editor">visual editor</RouterLink>.</p>
			</StudioCard>

			<div class="in-grid">
				<StudioCard>
					<div class="in-head"><span class="in-icon"><StudioIcon name="Mail" :size="20" /></span><StudioBadge :tone="mailState.tone" dot>{{ mailState.label }}</StudioBadge></div>
					<h2 class="sc-h2">Email for each enquiry</h2>
					<p class="sc-text">Replies go straight to the visitor.</p>
					<StudioField v-model="recipients" class="in-field" label="Send to" :placeholder="data.email.contact_email || 'name@example.com'" :hint="data.email.contact_email ? `Up to 5 addresses, separated by commas. Empty: ${data.email.contact_email}, your contact email.` : 'Up to 5 addresses, separated by commas.'" />
					<ul class="in-facts">
						<li v-if="data.email.muted" class="is-bad"><StudioIcon name="TriangleAlert" :size="15" />Emails are switched off for this site in its configuration.</li>
						<li v-else-if="!data.email.can_send" class="is-bad"><StudioIcon name="TriangleAlert" :size="15" /><span>This site has no email account to send with. <a href="/app/email-account" target="_blank" rel="noopener">Set one up</a></span></li>
						<li v-if="data.email.scheduler_off" class="is-bad"><StudioIcon name="TriangleAlert" :size="15" />Background jobs are off, so waiting emails aren't sent.</li>
						<li v-if="data.email.last">
							<StudioIcon name="Info" :size="15" />
							<span>Last enquiry email: {{ { Sent: "sent", Error: "failed", "Not Sent": "waiting to be sent", Sending: "being sent" }[data.email.last.status] || data.email.last.status }} {{ timeAgo(data.email.last.at) }}.<template v-if="data.email.last.error"> {{ data.email.last.error }}</template></span>
						</li>
					</ul>
					<p v-if="mail.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ mail.error }}</p>
					<div class="in-actions">
						<StudioButton variant="primary" :disabled="Boolean(busy) || recipients === data.email.own" @click="saveRecipients">{{ busy === "recipients" ? "Saving…" : "Save" }}</StudioButton>
						<StudioButton :disabled="Boolean(busy) || recipients !== data.email.own || !data.email.recipients.length || !data.email.can_send" @click="test">{{ busy === "test" ? "Sending…" : "Send a test" }}</StudioButton>
						<span class="sc-small" role="status">{{ mail.done }}</span>
					</div>
				</StudioCard>

				<StudioCard>
					<div class="in-head"><span class="in-icon"><StudioIcon name="Database" :size="20" /></span><StudioBadge :tone="crmState.tone" dot>{{ crmState.label }}</StudioBadge></div>
					<h2 class="sc-h2">Enquiries to ERPNext Leads</h2>
					<p class="sc-text">A new Lead for each new email address. If the Lead exists, the message is added to it as a comment, so there are no duplicates.</p>
					<template v-if="data.crm.available">
						<StudioField class="in-field" label="Add enquiries to Leads" type="toggle" :model-value="data.crm.enabled" :disabled="Boolean(busy)" @update:model-value="setCrm" />
						<ul class="in-facts">
							<li v-if="data.crm.last"><StudioIcon name="Info" :size="15" /><span>Last added {{ timeAgo(data.crm.last.at) }}: <a :href="`/app/lead/${encodeURIComponent(data.crm.last.lead)}`" target="_blank" rel="noopener">{{ data.crm.last.lead }}</a></span></li>
							<li v-if="data.crm.waiting"><StudioIcon name="Info" :size="15" />{{ plural(data.crm.waiting, "enquiry isn't", "enquiries aren't") }} in a Lead.</li>
							<li v-if="data.crm.error" class="is-bad"><StudioIcon name="TriangleAlert" :size="15" /><span>Adding failed {{ timeAgo(data.crm.error.at) }}: {{ data.crm.error.reason }}</span></li>
						</ul>
						<p v-if="crm.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ crm.error }}</p>
						<div class="in-actions">
							<StudioButton v-if="data.crm.waiting && data.crm.enabled" :disabled="Boolean(busy)" @click="catchUp">{{ busy === "catchup" ? "Adding…" : "Add them now" }}</StudioButton>
							<span class="sc-small" role="status">{{ crm.done }}</span>
						</div>
					</template>
					<p v-else class="sc-text">ERPNext isn't installed on this site, so enquiries stay in Studio.</p>
				</StudioCard>

				<ErpProductsCard />

				<AiCard />

				<StudioCard>
					<div class="in-head"><span class="in-icon"><StudioIcon name="ChartLine" :size="20" /></span><StudioBadge :tone="analyticsState.tone" dot>{{ analyticsState.label }}</StudioBadge></div>
					<h2 class="sc-h2">Website analytics</h2>
					<p v-if="data.analytics.provider === data.analytics.off" class="sc-text">Plausible or Google Analytics 4. Without one, your website loads no tracking code.</p>
					<p v-else class="sc-text">
						<b>{{ data.analytics.provider }}</b> is chosen. <a v-if="data.analytics.report_url" :href="data.analytics.report_url" target="_blank" rel="noopener noreferrer">Open reports</a>
					</p>
					<p v-if="data.analytics.live_unasked" class="sc-text">The live website was published before the cookie banner existed and loads Google Analytics without asking. Publish again to fix this.</p>
					<p v-for="n in data.analytics.notes" :key="n" class="sc-text">{{ n }}</p>
					<div class="in-actions">
						<StudioButton :disabled="Boolean(busy)" @click="analytics.open = true">{{ data.analytics.provider === data.analytics.off ? "Set up" : "Change" }}</StudioButton>
						<span class="sc-small" role="status">{{ analytics.done }}</span>
					</div>
				</StudioCard>

				<StudioCard>
					<div class="in-head"><span class="in-icon"><StudioIcon name="MessageCircle" :size="20" /></span><StudioBadge :tone="engageState.tone" dot>{{ engageState.label }}</StudioBadge></div>
					<h2 class="sc-h2">Chat and phone (Abenext Engage)</h2>
					<p class="sc-text">Shows Engage's chat and phone buttons at the bottom right of every page. Visitors talk to your Engage assistant; conversations arrive in Engage.</p>
					<StudioField
						v-model="engage.line"
						class="in-field"
						type="textarea"
						label="Line from Engage"
						:placeholder="data.engage.configured ? `Saved: ${data.engage.host}, key …${data.engage.key_end}. Paste a new line to change it.` : '<script async src=&quot;https://…/assets/abenext_engage/chat.js&quot; data-key=&quot;…&quot;></script>'"
						hint="In Engage: Messaging Channels, Website Live Chat, Copy Code. Paste the whole line."
					/>
					<StudioField v-model="engage.on" class="in-field" label="Show on my website" type="toggle" :disabled="Boolean(busy) || (!data.engage.configured && !engage.line.trim())" />
					<ul class="in-facts">
						<li><StudioIcon name="Info" :size="15" /><span>In Engage, add <b dir="ltr">{{ data.engage.domain }}</b> to the websites allowed to use the chat. Engage answers nowhere else.</span></li>
						<li><StudioIcon name="Info" :size="15" />Changes apply when you publish again. Previews don't show the buttons.</li>
						<li><StudioIcon name="Info" :size="15" />It sets no cookies. Mention in your privacy policy that visitors can chat with an AI assistant and that Google processes voice calls.</li>
					</ul>
					<p v-if="engage.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ engage.error }}</p>
					<div class="in-actions">
						<StudioButton variant="primary" :disabled="Boolean(busy) || !engageChanged" @click="saveEngage">{{ busy === "engage" ? "Saving…" : "Save" }}</StudioButton>
						<RouterLink v-if="engage.done" to="/publish" class="sc-link">Publish</RouterLink>
						<span class="sc-small" role="status">{{ engage.done }}</span>
					</div>
				</StudioCard>
			</div>
		</template>
		<AnalyticsDialog :open="analytics.open" @close="analytics.open = false" @saved="load(); analytics.done = 'Saved. Publish to apply it.'" />
	</div>
</template>

<style scoped>
.in-wait { display: block; height: 360px; margin-top: 24px; border-radius: 14px; }
.in-top { margin-top: 24px; }
.in-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr)); gap: 20px; align-items: start; margin-top: 20px; }
.in-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
.in-icon { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 10px; background: var(--stu-tint); color: var(--stu-action); }
.in-field { margin-top: 18px; }
.in-facts { display: grid; gap: 8px; margin: 14px 0 0; padding: 0; list-style: none; font-size: 13.5px; line-height: 1.45; color: var(--stu-text-2); }
.in-facts:empty { display: none; }
.in-facts li { display: flex; gap: 8px; overflow-wrap: anywhere; }
.in-facts li > :first-child { flex: none; margin-top: 2px; }
.in-facts .is-bad { color: var(--stu-warning); }
.in-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 18px; }
</style>
