<script setup>
// Integrations: writing help. Which AI service, whose key, and what it may say about the business.
import { computed, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { setAi } from "@/lib/ai";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const data = ref(null);
const loadError = ref("");
const note = reactive({ busy: false, error: "", done: "" });
const edit = reactive({ open: false, form: {}, busy: false, error: "" });
const KEYS = {
	"Google Gemini": { url: "https://aistudio.google.com/apikey", hint: "On Google's free plan, Google may use what you send to improve its products. Use a key with billing for client websites." },
	"Anthropic Claude": { url: "https://platform.claude.com/settings/keys", hint: "Needs an account with credit." },
};
const s = computed(() => data.value.settings);
const u = computed(() => data.value.usage);
const badge = computed(() => (data.value.ready ? { label: "On", tone: "success" } : s.value.enabled ? { label: "Needs a key", tone: "warning" } : { label: "Off", tone: "neutral" }));
const providers = computed(() => Object.keys(data.value.choices.providers).map((p) => ({ value: p, label: p })));
const needsKey = computed(() => !s.value.managed && !edit.form.api_key && (!s.value.has_key || edit.form.provider !== s.value.provider));

function show(d) {
	data.value = d;
	setAi(d);
}
call("abenext_studio.api.ai.get_state").then(show, (e) => (loadError.value = e.message));

function start() {
	const { enabled, provider, model, facts, tone, daily_limit } = s.value;
	const usual = data.value.choices.providers[provider];
	Object.assign(edit, { open: true, error: "", form: { enabled: enabled || !data.value.ready, provider, model: model === usual ? "" : model, api_key: "", facts, tone, daily_limit } });
	Object.assign(note, { error: "", done: "" });
}
function setProvider(p) {
	Object.assign(edit.form, { provider: p, model: "", api_key: "" });
}
async function save() {
	Object.assign(edit, { busy: true, error: "" });
	try {
		show(await call("abenext_studio.api.ai.save_settings", { changes: edit.form }, { http: "POST" }));
		edit.open = false;
		note.done = "Saved.";
	} catch (e) {
		edit.error = e.message;
	} finally {
		edit.busy = false;
	}
}
async function test() {
	Object.assign(note, { busy: true, error: "", done: "" });
	try {
		const r = await call("abenext_studio.api.ai.test", {}, { http: "POST" });
		note.done = `It works: ${r.model} answered.`;
		show(await call("abenext_studio.api.ai.get_state"));
	} catch (e) {
		note.error = e.message;
	} finally {
		note.busy = false;
	}
}
</script>

<template>
	<StudioCard>
		<div class="in-head"><span class="in-icon"><StudioIcon name="WandSparkles" :size="20" /></span><StudioBadge v-if="data" :tone="badge.tone" dot>{{ badge.label }}</StudioBadge></div>
		<h2 class="sc-h2">Writing help from AI</h2>
		<p v-if="loadError" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ loadError }}</p>
		<template v-if="data && s">
			<p class="sc-text">Suggests texts for sections, products and search results. A person reads them and decides; nothing is saved or published by itself.</p>
			<ul v-if="s.enabled" class="in-facts">
				<li><StudioIcon name="Info" :size="15" /><span>{{ s.provider }}, {{ s.model }}.<template v-if="s.managed"> The key is provided by your hosting.</template></span></li>
				<li><StudioIcon name="Info" :size="15" /><span>{{ u.today }} of {{ s.daily_limit }} requests today, {{ u.month }} in the last 30 days ({{ (u.tokens_read + u.tokens_written).toLocaleString() }} tokens).</span></li>
				<li v-if="!s.facts" class="is-bad"><StudioIcon name="TriangleAlert" :size="15" /><span>Describe the business, so the suggestions fit it.</span></li>
			</ul>
			<p v-if="note.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ note.error }}</p>
			<div class="in-actions">
				<StudioButton @click="start">{{ s.enabled ? "Change" : "Set up" }}</StudioButton>
				<StudioButton v-if="data.ready" :disabled="note.busy" @click="test">{{ note.busy ? "Testing…" : "Test" }}</StudioButton>
				<span class="sc-small" role="status">{{ note.done }}</span>
			</div>
		</template>

		<StudioDialog :open="edit.open" title="Writing help from AI" width="560px" @close="edit.open = false">
			<form v-if="edit.open" class="ai-form" @submit.prevent="save">
				<StudioField v-model="edit.form.enabled" label="Offer writing help in Studio" type="toggle" />
				<template v-if="edit.form.enabled">
					<template v-if="!s.managed">
						<StudioField :model-value="edit.form.provider" label="AI service" type="select" :options="providers" @update:model-value="setProvider" />
						<div>
							<StudioField v-model="edit.form.api_key" label="API key" mono autocomplete="off" :placeholder="needsKey ? '' : 'Saved. Enter a new one to replace it.'" :hint="`You pay the service directly. ${KEYS[edit.form.provider].hint}`" />
							<a class="sc-small" :href="KEYS[edit.form.provider].url" target="_blank" rel="noopener noreferrer">Get a key</a>
						</div>
						<StudioField v-model="edit.form.model" label="Model" mono :placeholder="data.choices.providers[edit.form.provider]" hint="Leave empty for the usual one." />
						<StudioField v-model="edit.form.daily_limit" label="Requests per day" type="number" :min="1" :max="5000" :step="1" hint="For everyone on this website together." />
					</template>
					<StudioField v-model="edit.form.facts" label="About the business" type="textarea" :maxlength="data.choices.max_facts" hint="What you do, for whom, where, since when, what makes you different. The AI may only use what's written here and in your notes, so write only what's true." />
					<StudioField v-model="edit.form.tone" label="Tone" type="select" :options="data.choices.tones.map((t) => ({ value: t, label: t }))" />
				</template>
				<button type="submit" hidden></button>
			</form>
			<p v-if="edit.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ edit.error }}</p>
			<template #footer>
				<StudioButton @click="edit.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="edit.busy || Boolean(edit.form.enabled && needsKey)" @click="save">{{ edit.busy ? "Saving…" : "Save" }}</StudioButton>
			</template>
		</StudioDialog>
	</StudioCard>
</template>

<style scoped>
.in-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
.in-icon { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 10px; background: var(--stu-tint); color: var(--stu-action); }
.in-facts { display: grid; gap: 8px; margin: 14px 0 0; padding: 0; list-style: none; font-size: 13.5px; line-height: 1.45; color: var(--stu-text-2); }
.in-facts:empty { display: none; }
.in-facts li { display: flex; gap: 8px; overflow-wrap: anywhere; }
.in-facts li > :first-child { flex: none; margin-top: 2px; }
.in-facts .is-bad { color: var(--stu-warning); }
.in-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 18px; }
.ai-form { display: grid; gap: 16px; }
</style>
