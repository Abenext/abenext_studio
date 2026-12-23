<script setup>
// The website's analytics provider. It reaches visitors with the next publication (R46).
import { reactive, watch } from "vue";
import { call } from "@/lib/api";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ open: { type: Boolean, default: false } });
const emit = defineEmits(["close", "saved"]);
const an = reactive({ loading: false, saving: false, error: null, form: null });

watch(
	() => props.open,
	async (open) => {
		if (!open) return;
		Object.assign(an, { loading: true, error: null, form: null });
		try {
			const a = await call("abenext_studio.api.website.get_analytics");
			an.form = { provider: a.provider, domain: a.domain, host: a.host, measurement_id: a.id, base_rev: a.draft_rev, providers: a.providers };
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
		const { base_rev, provider, domain, host, measurement_id } = an.form;
		await call("abenext_studio.api.website.save_analytics", { base_rev, provider, domain, host, measurement_id }, { http: "POST" });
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
			<StudioField v-if="an.form.provider === 'Google Analytics 4'" v-model="an.form.measurement_id" label="Measurement ID" placeholder="G-XXXXXXXXXX" hint="Google Analytics sets cookies; you may need visitors' consent first." mono required />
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
.an-error { display: flex; gap: 7px; margin-top: 12px; font-size: 13px; color: var(--stu-error); }
</style>
