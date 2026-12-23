<script setup>
// The site's licence. This page works in every licence state: it's the way back to full use.
import { computed, onMounted, ref } from "vue";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { timeAgo } from "@/lib/format";
import { day } from "@/lib/licence";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const API = "abenext_studio.api.licence";
const data = ref(null);
const loadError = ref("");
const busy = ref("");
const error = ref("");
const notice = ref("");
const code = ref("");
const changing = ref(false);

const STATUS = {
	active: { label: "Active", tone: "success" },
	grace: { label: "Renewal due", tone: "warning" },
	read_only: { label: "View-only", tone: "error" },
};
const status = computed(() => (data.value ? (data.value.activated ? STATUS[data.value.state] : { label: "Not activated", tone: "neutral" }) : null));
const summary = computed(() => {
	const d = data.value;
	if (!d) return "";
	if (d.state === "active") return `Paid until ${day(d.paid_through)}.`;
	if (d.state === "grace") return `The licence ended on ${day(d.paid_through)}. Everything keeps working until ${day(d.grace_until)}.`;
	return d.message;
});
const showCode = computed(() => data.value && data.value.can_manage && (!data.value.activated || changing.value));

function take(next) {
	data.value = next;
	boot.licence = next;
}
async function load() {
	loadError.value = "";
	try {
		take(await call(`${API}.get_licence`));
	} catch (e) {
		loadError.value = e.message;
	}
}
onMounted(load);

async function run(kind, method, params, message) {
	busy.value = kind;
	error.value = "";
	notice.value = "";
	try {
		take(await call(`${API}.${method}`, params, { http: "POST" }));
		notice.value = message(data.value);
		code.value = "";
		changing.value = false;
	} catch (e) {
		error.value = e.message;
		load();
	} finally {
		busy.value = "";
	}
}
const activate = () => run("activate", "activate", { code: code.value }, (d) => (d.state === "read_only" ? "Studio is connected, but the licence isn't active yet." : "Studio is activated on this site."));
const check = () => run("check", "check", {}, () => "Licence checked with abenext.com.");
</script>

<template>
	<div>
		<header>
			<p class="stu-eyebrow">Manage</p>
			<h1 class="lc-title">Licence</h1>
			<p class="lc-lead">One licence covers Abenext Studio on this site. Your published website stays online whatever happens to the licence.</p>
		</header>

		<p v-if="notice" class="lc-notice" role="status"><StudioIcon name="Check" :size="16" />{{ notice }}</p>

		<div v-if="loadError" class="lc-error" role="alert">
			<StudioIcon name="CircleAlert" :size="16" />{{ loadError }}
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>
		<span v-else-if="!data" class="stu-skeleton lc-skel" aria-busy="true"></span>

		<div v-else class="lc-grid">
			<StudioCard>
				<div class="lc-state">
					<h2>Abenext Studio</h2>
					<StudioBadge :tone="status.tone" dot>{{ status.label }}</StudioBadge>
				</div>
				<p class="lc-summary">{{ summary }}</p>
				<dl v-if="data.can_manage && data.activated" class="lc-facts">
					<div><dt>Licence</dt><dd class="stu-mono">{{ data.licence_id }}</dd></div>
					<div v-if="data.plan"><dt>Plan</dt><dd>{{ data.plan }}</dd></div>
					<div><dt>Site</dt><dd class="stu-mono">{{ data.site_domain }}</dd></div>
					<div v-if="data.last_checked"><dt>Last checked</dt><dd>{{ timeAgo(data.last_checked) }}</dd></div>
				</dl>
				<p v-if="data.can_manage && data.last_error" class="lc-last"><StudioIcon name="TriangleAlert" :size="15" />Last check: {{ data.last_error }}</p>
				<div v-if="data.can_manage && data.activated" class="lc-actions">
					<StudioButton :variant="data.state === 'active' ? 'secondary' : 'primary'" icon="ExternalLink" :href="data.portal" target="_blank" rel="noopener">Renew at abenext.com</StudioButton>
					<StudioButton icon="RefreshCw" :disabled="!!busy" @click="check">{{ busy === "check" ? "Checking…" : "Check licence" }}</StudioButton>
				</div>
				<p v-if="error && !showCode" class="lc-error" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ error }}</p>
				<p v-if="!data.can_manage" class="lc-hint">A Studio Administrator manages the licence.</p>
				<button v-if="data.can_manage && data.activated && !changing" type="button" class="lc-link" @click="changing = true">Use a new activation code</button>
			</StudioCard>

			<StudioCard v-if="showCode">
				<h2>{{ data.activated ? "New activation code" : "Activate Studio" }}</h2>
				<p class="lc-summary">Enter the activation code from Abenext. It works once, within 24 hours, for <span class="stu-mono">{{ data.site_domain }}</span>.</p>
				<form @submit.prevent="activate">
					<StudioField v-model="code" label="Activation code" mono required placeholder="ABX-STUD-XXXX-XXXX-XXXX" :maxlength="40" :error="error || null" />
					<div class="lc-actions">
						<StudioButton variant="primary" type="submit" :disabled="!!busy || !code.trim()">{{ busy === "activate" ? "Activating…" : "Activate" }}</StudioButton>
						<StudioButton v-if="data.activated" @click="changing = false">Cancel</StudioButton>
					</div>
				</form>
			</StudioCard>

			<StudioCard>
				<h2>When a licence ends</h2>
				<ul class="lc-list">
					<li><StudioIcon name="Check" :size="15" />Published pages, redirects and enquiry forms keep working.</li>
					<li><StudioIcon name="Check" :size="15" />You can still view pages, content, media and enquiries.</li>
					<li><StudioIcon name="Lock" :size="15" />After the grace period, editing, uploads, publishing and restoring earlier versions stop until you renew.</li>
				</ul>
			</StudioCard>
		</div>
	</div>
</template>

<style scoped>
.lc-title {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.lc-lead {
	margin-top: 8px;
	max-width: 680px;
	font-size: 16px;
	color: var(--stu-text-2);
}
.lc-grid {
	margin-top: 24px;
	display: grid;
	grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
	gap: 20px;
	align-items: start;
}
.lc-skel {
	margin-top: 24px;
	height: 180px;
	border-radius: 16px;
}
.lc-grid h2 {
	font-size: 18px;
	font-weight: 800;
	color: var(--stu-navy);
}
.lc-state {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 10px;
}
.lc-summary {
	margin: 8px 0 0;
	font-size: 14px;
	line-height: 1.55;
	color: var(--stu-text-2);
}
.lc-facts {
	margin: 16px 0 0;
	display: grid;
	gap: 8px;
	font-size: 13.5px;
}
.lc-facts div {
	display: grid;
	grid-template-columns: 110px minmax(0, 1fr);
	gap: 10px;
}
.lc-facts dt {
	color: var(--stu-text-2);
}
.lc-facts dd {
	margin: 0;
	color: var(--stu-navy);
	overflow-wrap: anywhere;
}
.lc-actions {
	margin-top: 18px;
	display: flex;
	flex-wrap: wrap;
	gap: 8px;
}
form {
	margin-top: 16px;
}
.lc-notice,
.lc-error,
.lc-last {
	margin-top: 16px;
	display: flex;
	gap: 8px;
	align-items: flex-start;
	font-size: 13.5px;
	line-height: 1.5;
}
.lc-notice {
	padding: 10px 14px;
	border-radius: 10px;
	background: var(--stu-success-bg);
	color: var(--stu-success);
	font-weight: 600;
}
.lc-error {
	color: var(--stu-error);
}
.lc-last {
	color: var(--stu-warning);
}
.lc-hint {
	margin-top: 14px;
	font-size: 13px;
	color: var(--stu-text-2);
}
.lc-link {
	margin-top: 14px;
	padding: 0;
	border: 0;
	background: none;
	font: 600 13px/1.4 var(--stu-font-ui);
	color: var(--stu-action);
	cursor: pointer;
}
.lc-list {
	margin: 12px 0 0;
	padding: 0;
	list-style: none;
	display: grid;
	gap: 10px;
	font-size: 14px;
	line-height: 1.5;
}
.lc-list li {
	display: grid;
	grid-template-columns: 18px 1fr;
	gap: 8px;
	color: var(--stu-navy);
}
.lc-list svg {
	margin-top: 3px;
	color: var(--stu-text-2);
}
</style>
