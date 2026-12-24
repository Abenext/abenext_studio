<script setup>
// The website's address, and asking for a domain of one's own. The server's owner connects it (engine/own_domain.py).
import { reactive, ref } from "vue";
import { call } from "@/lib/api";
import { copyText } from "@/lib/clipboard";
import "@/styles/screens.css";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

defineProps({ canCheck: Boolean, canAsk: Boolean });
const emit = defineEmits(["check"]);
const s = ref(null);
const loadError = ref("");
const d = reactive({ open: false, domain: "", names: [], busy: false, error: "", copied: "" });
const ICON = { ok: "CircleCheck", missing: "Info", unknown: "TriangleAlert", mixed: "TriangleAlert", elsewhere: "TriangleAlert" };

call("abenext_studio.api.domains.get_state").then((r) => (s.value = r), (e) => (loadError.value = e.message));

async function run(method, params = {}) {
	Object.assign(d, { busy: true, error: "" });
	try {
		const r = await call(`abenext_studio.api.domains.${method}`, params, { http: "POST" });
		s.value = r;
		d.names = r.names || [];
		return true;
	} catch (e) {
		d.error = e.message;
		return false;
	} finally {
		d.busy = false;
	}
}
function open() {
	Object.assign(d, { open: true, domain: "", names: [], error: "" });
	if (s.value.request) run("look");
}
async function withdraw() {
	if (await run("withdraw")) d.open = false;
}
async function copy(text) {
	await copyText(text);
	d.copied = text;
}
</script>

<template>
	<div>
		<p class="dc-label">Domain</p>
		<p v-if="loadError" class="sc-problem" role="alert">{{ loadError }}</p>
		<template v-if="s">
			<p class="dc-main"><span class="stu-mono">{{ s.main }}</span></p>
			<p v-if="s.publish_again" class="dc-note is-warn"><StudioIcon name="TriangleAlert" :size="15" /><span>The domain is connected. Publish once more, so search engines learn the new address.</span></p>
			<p v-if="s.request" class="dc-note"><StudioIcon name="Globe" :size="15" /><span><b class="stu-mono">{{ s.request.domain }}</b>: {{ s.request.status === "Ready" ? "the DNS is right. We've passed it on, and it's connected soon." : "waiting for your DNS records." }}</span></p>
			<p v-else-if="!s.connected.length" class="sc-small">Your website can have a domain of its own, such as example.com.</p>
			<div class="dc-actions">
				<StudioButton v-if="canAsk" size="sm" :variant="s.request || !s.connected.length ? 'primary' : undefined" @click="open">{{ s.request ? "See what to do" : s.connected.length ? "Connect another domain" : "Connect your domain" }}</StudioButton>
				<StudioButton v-if="canCheck" size="sm" icon="Globe" @click="emit('check')">Check domain</StudioButton>
			</div>
		</template>

		<StudioDialog :open="d.open" :title="s && s.request ? `Connect ${s.request.domain}` : 'Connect your domain'" width="640px" @close="d.open = false">
			<form v-if="s && !s.request" class="dc-form" @submit.prevent="d.domain.trim() && run('ask', { domain: d.domain })">
				<StudioField v-model="d.domain" label="Your domain" mono placeholder="example.com" :maxlength="253" hint="Buy it from any domain provider first. Your present address keeps working." />
				<button type="submit" hidden></button>
			</form>
			<div v-else-if="s" class="dc-form">
				<section>
					<h3>1. Set these records at your domain provider</h3>
					<div class="dc-scroll">
						<table>
							<thead><tr><th scope="col">Type</th><th scope="col">Name</th><th scope="col">Value</th><th><span class="stu-sr-only">Copy</span></th></tr></thead>
							<tbody>
								<tr v-for="r in s.records" :key="r.type + r.name">
									<td class="stu-mono">{{ r.type }}</td>
									<td class="stu-mono">{{ r.name }}</td>
									<td class="stu-mono">{{ r.value }}</td>
									<td><button type="button" class="sc-link" :aria-label="`Copy the value for ${r.name}`" @click="copy(r.value)">{{ d.copied === r.value ? "Copied" : "Copy" }}</button></td>
								</tr>
							</tbody>
						</table>
					</div>
					<p class="sc-small">“@” means the domain itself. Remove other A or AAAA records with the same names. Leave the records for email (MX, TXT) as they are.</p>
				</section>
				<section>
					<h3>2. Wait until they work</h3>
					<p v-if="d.busy && !d.names.length" class="sc-small" role="status">Looking…</p>
					<ul class="dc-names" aria-live="polite">
						<li v-for="n in d.names" :key="n.name" :class="`is-${n.state}`"><StudioIcon :name="ICON[n.state]" :size="17" /><span><b class="stu-mono">{{ n.name }}</b> {{ n.text }}</span></li>
					</ul>
					<p class="sc-small">This takes from a few minutes to a day. Studio looks every hour, so you can close this.</p>
				</section>
				<section>
					<h3>3. We connect it <StudioBadge v-if="s.request.status === 'Ready'" tone="success">Ready for this</StudioBadge></h3>
					<p class="sc-small">With a certificate for a secure connection. You see it here when it's done.</p>
				</section>
			</div>
			<p v-if="d.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ d.error }}</p>
			<template #footer>
				<template v-if="s && s.request">
					<StudioButton variant="ghost" class="dc-left" :disabled="d.busy" @click="withdraw">Take the request back</StudioButton>
					<StudioButton @click="d.open = false">Close</StudioButton>
					<StudioButton variant="primary" icon="RefreshCw" :disabled="d.busy" @click="run('look')">{{ d.busy ? "Looking…" : "Look again" }}</StudioButton>
				</template>
				<template v-else>
					<StudioButton @click="d.open = false">Cancel</StudioButton>
					<StudioButton variant="primary" :disabled="d.busy || !d.domain.trim()" @click="run('ask', { domain: d.domain })">{{ d.busy ? "Looking…" : "Continue" }}</StudioButton>
				</template>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.dc-label { font: 700 11.5px/1 var(--stu-font-ui); letter-spacing: 0.14em; text-transform: uppercase; color: var(--stu-action); margin-bottom: 12px; }
.dc-main { margin: 6px 0; font-weight: 600; overflow-wrap: anywhere; }
.dc-note { display: flex; gap: 8px; margin: 8px 0; font-size: 13.5px; line-height: 1.5; overflow-wrap: anywhere; }
.dc-note :deep(svg) { flex: none; margin-top: 3px; }
.dc-note.is-warn { color: var(--stu-warning); }
.dc-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.dc-form { display: grid; gap: 22px; }
.dc-form h3 { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; font-size: 15px; font-weight: 700; }
.dc-scroll { overflow-x: auto; margin-bottom: 8px; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
th, td { padding: 9px 10px 9px 0; border-bottom: 1px solid var(--stu-border); text-align: start; }
th { color: var(--stu-text-2); font-weight: 600; }
.dc-names { display: grid; gap: 10px; margin: 0 0 10px; padding: 0; list-style: none; font-size: 14px; }
.dc-names li { display: flex; gap: 9px; overflow-wrap: anywhere; }
.dc-names li :deep(svg) { flex: none; margin-top: 2px; color: var(--stu-text-2); }
.dc-names .is-ok :deep(svg) { color: var(--stu-success); }
.dc-names .is-mixed :deep(svg), .dc-names .is-elsewhere :deep(svg), .dc-names .is-unknown :deep(svg) { color: var(--stu-warning); }
.dc-left { margin-right: auto; }
</style>
