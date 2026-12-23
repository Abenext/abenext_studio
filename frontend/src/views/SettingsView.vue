<script setup>
// Settings: the business behind the website, its address and, for administrators, limits and clean-up.
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { onBeforeRouteLeave, useRouter } from "vue-router";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { fileSize } from "@/lib/format";
import { changedFields, nextNetwork, websiteForm } from "@/lib/settings";
import "@/styles/screens.css";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const router = useRouter();
const data = ref(null);
const loadError = ref("");
const form = ref(null);
const saved = ref(null);
const state = reactive({ saving: false, error: "", conflict: false, done: "" });
const system = reactive({ form: null, saved: null, saving: false, error: "", done: "" });

function showWebsite(website) {
	data.value.website = website;
	form.value = websiteForm(website);
	saved.value = websiteForm(website);
}
function showSystem(s) {
	data.value.system = s;
	system.form = { ...s.values };
	system.saved = { ...s.values };
}
async function load() {
	loadError.value = "";
	Object.assign(state, { error: "", conflict: false, done: "" });
	try {
		data.value = await call("abenext_studio.api.settings.get_settings");
		showWebsite(data.value.website);
		if (data.value.system) showSystem(data.value.system);
	} catch (e) {
		loadError.value = e.message;
	}
}
const changes = computed(() => (form.value ? changedFields(form.value, saved.value) : {}));
const systemChanges = computed(() => (system.form ? changedFields(system.form, system.saved) : {}));
const dirty = computed(() => Object.keys(changes.value).length > 0);
const systemDirty = computed(() => Object.keys(systemChanges.value).length > 0);

async function save() {
	Object.assign(state, { saving: true, error: "", conflict: false, done: "" });
	try {
		showWebsite(await call("abenext_studio.api.website.save_website", { base_rev: data.value.website.draft_rev, changes: changes.value }, { http: "POST" }));
		boot.website = { ...boot.website, website_name: data.value.website.website_name };
		state.done = "Saved. Publish to change the live website.";
	} catch (e) {
		state.conflict = e.type === "conflict";
		state.error = state.conflict ? "Someone else changed the website details in the meantime. Your changes haven't been saved." : e.message;
	} finally {
		state.saving = false;
	}
}
async function saveSystem() {
	Object.assign(system, { saving: true, error: "", done: "" });
	try {
		showSystem(await call("abenext_studio.api.settings.save_system", { changes: systemChanges.value }, { http: "POST" }));
		system.done = "Saved. These apply straight away.";
	} catch (e) {
		system.error = e.message;
	} finally {
		system.saving = false;
	}
}

const addLink = () => form.value.social_links.push({ network: nextNetwork(data.value.networks, form.value.social_links), url: "" });
const titleExample = computed(() => `About us${form.value.title_suffix || ` · ${form.value.website_name}`}`);

const LIMIT_FIELDS = [
	["max_revisions_per_document", "Versions kept for each item", "The oldest go first. Versions from publishing are always kept."],
	["revision_checkpoint_minutes", "Keep a version every (minutes)", "While someone is editing."],
	["preview_token_ttl_minutes", "Preview links work for (minutes)", null],
	["media_max_upload_mb", "Largest picture (MB)", null],
	["media_quota_mb", "Media library limit (MB)", "0 means no limit."],
];
const range = (f) => `${data.value.system.limits[f].min} to ${data.value.system.limits[f].max.toLocaleString("en")}`;

// ---------------------------------------------------------------- leaving with unsaved changes
const leaving = ref(null);
onBeforeRouteLeave((to) => {
	if ((!dirty.value && !systemDirty.value) || leaving.value === "yes") return true;
	leaving.value = to.fullPath;
	return false;
});
function leave() {
	const to = leaving.value;
	leaving.value = "yes";
	router.push(to);
}
const beforeUnload = (e) => (dirty.value || systemDirty.value) && e.preventDefault();
onMounted(() => {
	load();
	window.addEventListener("beforeunload", beforeUnload);
});
onBeforeUnmount(() => window.removeEventListener("beforeunload", beforeUnload));
</script>

<template>
	<div>
		<header class="sc-head is-sticky">
			<div>
				<p class="stu-eyebrow">Manage</p>
				<h1>Settings</h1>
			</div>
			<div v-if="form" class="sc-save">
				<span role="status">{{ dirty ? "Unsaved changes" : state.done }}</span>
				<StudioButton variant="primary" :disabled="!dirty || state.saving" @click="save">{{ state.saving ? "Saving…" : "Save details" }}</StudioButton>
			</div>
		</header>
		<p v-if="loadError" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ loadError }} <button type="button" class="sc-link" @click="load">Try again</button></p>
		<p v-if="state.error" class="sc-problem" role="alert">
			<StudioIcon name="CircleAlert" :size="16" />
			<span>{{ state.error }} <button v-if="state.conflict" type="button" class="sc-link" @click="load">Show the latest version</button></span>
		</p>
		<span v-if="!form && !loadError" class="stu-skeleton st-wait" aria-busy="true"></span>

		<div v-if="form" class="st-grid">
			<StudioCard title="Business" subtitle="Used by headers, footers and what search engines show about you">
				<StudioField v-model="form.website_name" label="Website name" :maxlength="140" required />
				<StudioField v-model="form.language" label="Language of the website" type="select" :options="data.languages.map((l) => ({ value: l, label: l }))" :hint="form.language === 'English' ? 'Arabic and Urdu pages run from right to left.' : `Pages run from right to left, and fixed words such as form labels are in ${form.language}. The rest appears as you wrote it.`" />
				<StudioField v-model="form.company_name" label="Company name" :maxlength="140" />
				<StudioField v-model="form.tagline" label="Tagline" :maxlength="140" hint="Follows the website name in the home page's search title." />
				<StudioField v-model="form.country" label="Country" type="select" :options="[{ value: '', label: 'Not set' }, ...data.countries.map((c) => ({ value: c, label: c }))]" />
			</StudioCard>
			<StudioCard title="Contact" subtitle="Shown wherever a section uses your contact details">
				<StudioField v-model="form.contact_email" label="Email" type="email" :maxlength="140" />
				<StudioField v-model="form.contact_phone" label="Phone" type="tel" :maxlength="40" />
				<StudioField v-model="form.whatsapp" label="WhatsApp number" type="tel" :maxlength="40" hint="With the country code." />
				<StudioField v-model="form.address" label="Address" type="textarea" :maxlength="500" />
			</StudioCard>
			<StudioCard title="Social links" subtitle="Your public profiles">
				<ul v-if="form.social_links.length" class="st-links">
					<li v-for="(l, i) in form.social_links" :key="i">
						<select v-model="l.network" :aria-label="`Network of link ${i + 1}`"><option v-for="n in data.networks" :key="n">{{ n }}</option></select>
						<input v-model="l.url" type="url" :aria-label="`${l.network} address`" placeholder="https://" />
						<button type="button" class="st-remove" :aria-label="`Remove ${l.network}`" @click="form.social_links.splice(i, 1)"><StudioIcon name="Trash2" :size="16" /></button>
					</li>
				</ul>
				<p v-else class="sc-small st-none">No links yet.</p>
				<StudioButton size="sm" icon="Plus" @click="addLink">Add a link</StudioButton>
			</StudioCard>
			<StudioCard title="Address and search" subtitle="How people and search engines find the website">
				<StudioField
					v-model="form.primary_domain"
					label="Website domain"
					:placeholder="data.site_domain"
					mono
					:locked-reason="data.can.design ? null : 'Needs the Website Designer role.'"
					:hint="`Used in links for search engines and sharing. Empty: ${data.site_domain}.`"
				/>
				<p class="sc-small st-after">Check the DNS and certificate on <RouterLink to="/publish">Publish &amp; domains</RouterLink>.</p>
				<StudioField v-model="form.title_suffix" label="Title ending" :maxlength="140" :hint="`Added to page titles in search results: “${titleExample}”.`" />
			</StudioCard>

			<StudioCard v-if="system.form" title="Limits and clean-up" subtitle="For this whole site" class="st-wide">
				<div class="st-limits">
					<StudioField
						v-for="[f, label, hint] in LIMIT_FIELDS"
						:key="f"
						v-model="system.form[f]"
						:label="label"
						type="number"
						:min="data.system.limits[f].min"
						:max="data.system.limits[f].max"
						:hint="[hint, range(f) + '.'].filter(Boolean).join(' ')"
					/>
					<StudioField v-model="system.form.server_addresses" label="This server's IP addresses" type="textarea" mono hint="One per line. The domain check compares DNS with them. Empty: worked out from this site's name." />
				</div>
				<p class="sc-small st-facts">
					The media library uses {{ fileSize(data.system.media_used) }}. Publications: the live one, the last {{ data.system.publications.last }}, those from the last
					{{ data.system.publications.days }} days and any you keep on <RouterLink to="/revisions?tab=publications">Revision history</RouterLink> stay; older ones are removed.
				</p>
				<p v-if="system.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ system.error }}</p>
				<div class="sc-save st-system">
					<StudioButton :disabled="!systemDirty || system.saving" @click="saveSystem">{{ system.saving ? "Saving…" : "Save limits" }}</StudioButton>
					<span role="status">{{ systemDirty ? "Unsaved changes" : system.done }}</span>
				</div>
			</StudioCard>
			<StudioCard v-if="data.system" title="About this site" class="st-wide">
				<dl class="st-about">
					<dt>Abenext Studio</dt><dd class="stu-mono">{{ boot.environment.studio_version }}</dd>
					<dt>Frappe</dt><dd class="stu-mono">{{ boot.environment.frappe_version }}</dd>
					<dt>Who can do what</dt><dd><RouterLink to="/access">Access &amp; roles</RouterLink></dd>
					<dt>Addresses pages can't use</dt><dd class="stu-mono st-reserved">{{ data.system.reserved.join("  ") }}</dd>
				</dl>
			</StudioCard>
		</div>

		<StudioDialog :open="Boolean(leaving) && leaving !== 'yes'" title="Leave without saving?" width="420px" @close="leaving = null">
			<p class="sc-text">Your changes to the settings haven't been saved.</p>
			<template #footer>
				<StudioButton @click="leaving = null">Stay here</StudioButton>
				<StudioButton variant="primary" @click="leave">Leave</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.st-wait { display: block; height: 420px; margin-top: 20px; border-radius: 14px; }
.st-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; align-items: start; margin-top: 16px; }
.st-wide { grid-column: 1 / -1; }
.st-links { display: grid; gap: 8px; margin: 0 0 14px; padding: 0; list-style: none; }
.st-links li { display: grid; grid-template-columns: 130px minmax(0, 1fr) 40px; gap: 8px; }
.st-links select, .st-links input { width: 100%; height: 42px; padding: 0 11px; border: 1px solid var(--stu-border-strong); border-radius: var(--stu-radius-control); background: #fff; color: var(--stu-navy); font: 400 14px/1 var(--stu-font-ui); }
.st-links select:focus, .st-links input:focus { outline: none; border-color: var(--stu-brand); box-shadow: 0 0 0 3px rgba(242, 17, 92, 0.16); }
.st-remove { display: grid; place-items: center; border: 0; border-radius: 8px; background: none; color: var(--stu-text-2); cursor: pointer; }
.st-remove:hover { background: var(--stu-frost); color: var(--stu-error); }
.st-none { margin-bottom: 14px; }
.st-after { margin: 6px 0 16px; }
.st-limits { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px 20px; }
.st-limits > * { margin-top: 0 !important; }
.st-facts { margin-top: 18px; }
.st-system { margin-top: 16px; }
.st-about { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 10px 16px; margin: 0; font-size: 14px; }
.st-about dt { color: var(--stu-text-2); }
.st-about dd { margin: 0; }
.st-reserved { font-size: 12.5px; line-height: 1.7; color: var(--stu-text-2); overflow-wrap: anywhere; }
@media (max-width: 1000px) {
	.st-grid { grid-template-columns: minmax(0, 1fr); }
	.st-limits { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 560px) {
	.st-limits, .st-about { grid-template-columns: minmax(0, 1fr); }
	.st-about dt { margin-top: 6px; }
	.st-links li { grid-template-columns: minmax(0, 1fr) 40px; }
	.st-links input { grid-row: 2; }
	.st-links li { padding-bottom: 8px; }
}
</style>
