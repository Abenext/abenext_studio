<script setup>
// The website's analytics provider. It reaches visitors with the next publication (R46).
import { computed, reactive, watch } from "vue";
import { call } from "@/lib/api";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ open: { type: Boolean, default: false } });
const emit = defineEmits(["close", "saved"]);
const an = reactive({ loading: false, saving: false, error: null, form: null, info: null });
const pageOptions = computed(() => [
	{ value: "", label: "No page" },
	...(an.info?.pages || []).map((p) => ({ value: p.name, label: p.status === "Included" ? p.title : `${p.title} (not included in the website)` })),
]);

watch(
	() => props.open,
	async (open) => {
		if (!open) return;
		Object.assign(an, { loading: true, error: null, form: null });
		try {
			const a = await call("abenext_studio.api.website.get_analytics");
			an.form = { provider: a.provider, domain: a.domain, host: a.host, measurement_id: a.id, consent_text: a.consent_text || "", consent_page: a.consent_page || "", base_rev: a.draft_rev, providers: a.providers };
			an.info = { text: a.consent_default, max: a.consent_max, pages: a.pages };
		} catch (e) {
			an.error = e.message;
		} finally {
			an.loading = false;
		}
	},
);
async function save() {
	an.saving = true;
	an.error = null;
	try {
		const { base_rev, provider, domain, host, measurement_id, consent_text, consent_page } = an.form;
		await call("abenext_studio.api.website.save_analytics", { base_rev, provider, domain, host, measurement_id, consent_text, consent_page }, { http: "POST" });
		emit("close");
		emit("saved");
	} catch (e) {
		an.error = e.message;
	} finally {
		an.saving = false;
	}
}
</script>

<template>
	<StudioDialog :open="open" title="Website analytics" width="520px" @close="emit('close')">
		<p v-if="an.loading" class="an-text">Loading…</p>
		<template v-else-if="an.form">
			<p class="an-text">Optional. Choose none to load no tracking code. Changes reach visitors with the next publication, and previews never send analytics.</p>
			<StudioField v-model="an.form.provider" label="Provider" type="select" :options="an.form.providers.map((o) => ({ value: o, label: o === 'Plausible' ? 'Plausible (no cookies)' : o }))" />
			<template v-if="an.form.provider === 'Plausible'">
				<StudioField v-model="an.form.domain" label="Site domain in Plausible" placeholder="example.com" mono required />
				<StudioField v-model="an.form.host" label="Plausible address" placeholder="https://plausible.io" hint="Leave empty for plausible.io; enter your own address if you host Plausible yourself." mono />
			</template>
			<template v-if="an.form.provider === 'Google Analytics 4'">
				<StudioField v-model="an.form.measurement_id" label="Measurement ID" placeholder="G-XXXXXXXXXX" mono required />
				<p class="an-text an-note">Google Analytics sets cookies, so your website shows a banner with Accept and Decline. Nothing loads from Google until a visitor accepts, and visitors can change their choice at the end of every page.</p>
				<StudioField v-model="an.form.consent_text" label="Banner text" type="textarea" :placeholder="an.info.text" :maxlength="an.info.max" hint="Leave empty to use the text shown." />
				<StudioField v-model="an.form.consent_page" label="Privacy page" type="select" :options="pageOptions" hint="The banner links to it. Write what you collect and why on that page." />
			</template>
		</template>
		<p v-if="an.error" class="an-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ an.error }}</p>
		<template #footer>
			<StudioButton @click="emit('close')">Cancel</StudioButton>
			<StudioButton variant="primary" :disabled="an.saving || an.loading || !an.form" @click="save">{{ an.saving ? "Saving…" : "Save" }}</StudioButton>
		</template>
	</StudioDialog>
</template>

<style scoped>
.an-text { margin-bottom: 14px; font-size: 13px; line-height: 1.55; color: var(--stu-text-2); }
.an-note { margin-top: 14px; }
.an-error { display: flex; gap: 7px; margin-top: 12px; font-size: 13px; color: var(--stu-error); }
</style>
