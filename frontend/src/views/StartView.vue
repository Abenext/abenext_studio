<script setup>
/* The start wizard: business, template, look, parts, review. Every answer is saved as it is given, so the wizard
   can be closed and continued, and the preview beside it shows exactly what will be created. */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { call } from "@/lib/api";
import { refreshBoot } from "@/lib/boot";
import { COLOURS, STEPS, stepIndex, toForm, togglePart } from "@/lib/start";
import "@/styles/editor.css";
import "@/styles/screens.css";
import BrandImage from "@/components/branding/BrandImage.vue";
import ColorField from "@/components/branding/ColorField.vue";
import MediaPicker from "@/components/editor/MediaPicker.vue";
import StartPreview from "@/components/start/StartPreview.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const API = "abenext_studio.api.start.";
const route = useRoute();
const loading = ref(true);
const loadError = ref("");
const info = ref(null);
const form = ref(null);
const step = ref("business");
const rev = ref(0);
const images = ref({});
const unanswered = ref([]);
const state = reactive({ saving: 0, error: "", conflict: false, asked: false, creating: false, created: null, resumed: false, askRestart: false });
const heading = ref(null);
let fontStyle = null;

function take(s) {
	rev.value = s.rev;
	images.value = { ...images.value, ...s.images };
	unanswered.value = s.unanswered;
}
async function load() {
	loading.value = true;
	loadError.value = "";
	Object.assign(state, { error: "", conflict: false });
	try {
		const d = await call(API + "get_start");
		if (d.state) {
			quiet = true;
			form.value = toForm(d.state.data, { country: d.country });
			take(d.state);
			step.value = d.state.step;
			state.resumed = d.state.rev > 0;
			state.error = d.state.last_error || "";
			if (!fontStyle) {
				fontStyle = document.createElement("style");
				fontStyle.textContent = d.font_faces;
				document.head.appendChild(fontStyle);
			}
		}
		info.value = d;
		await nextTick();
		quiet = false;
		const usable = (d.templates || []).filter((t) => t.installable);
		const wanted = usable.find((t) => t.id === route.query.template) || (usable.length === 1 && !form.value.template.id ? usable[0] : null);
		if (wanted) form.value.template.id = wanted.id;
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}

// ---------------------------------------------------------------- saving
const dirty = new Set();
let timer = null;
let quiet = false;
let queue = Promise.resolve();
for (const key of ["business", "template", "look", "parts"]) {
	watch(
		() => form.value && form.value[key],
		() => {
			if (quiet || !form.value) return;
			dirty.add(key);
			clearTimeout(timer);
			// While someone is typing, an unfinished address isn't a mistake yet: errors show on Continue.
			timer = setTimeout(() => flush().catch(() => {}), 500);
		},
		{ deep: true }
	);
}
function flush(goTo = null) {
	clearTimeout(timer);
	queue = queue.catch(() => {}).then(() => send(goTo));
	return queue;
}
async function send(goTo) {
	const keys = [...dirty];
	if (!keys.length && !goTo) return;
	state.saving++;
	try {
		for (const key of keys) {
			dirty.delete(key);
			try {
				take(await call(API + "save_step", { base_rev: rev.value, step: key, data: form.value[key] }, { http: "POST" }));
			} catch (e) {
				dirty.add(key);
				throw e;
			}
		}
		if (goTo) take(await call(API + "save_step", { base_rev: rev.value, go_to: goTo }, { http: "POST" }));
		state.error = "";
	} catch (e) {
		if (e.type === "conflict") Object.assign(state, { conflict: true, error: e.message });
		throw e;
	} finally {
		state.saving--;
	}
}

// ---------------------------------------------------------------- steps
const index = computed(() => stepIndex(step.value));
const current = computed(() => STEPS[index.value]);
const missing = (key) => unanswered.value.filter((u) => u.step === key);
const fieldError = (word) => (state.asked && missing("business").find((u) => u.message.includes(word)) || {}).message;
async function go(key) {
	state.asked = false;
	try {
		await flush();
		const forward = stepIndex(key) > index.value;
		if (forward && missing(step.value).length) {
			state.asked = true;
			state.error = step.value === "business" ? "" : missing(step.value)[0].message;
			await nextTick();
			const bad = document.querySelector(".st-form [aria-invalid='true']");
			bad && bad.focus();
			return;
		}
		await flush(key);
		step.value = key;
		state.resumed = false;
		window.scrollTo(0, 0);
		await nextTick();
		heading.value && heading.value.focus({ preventScroll: true });
	} catch (e) {
		state.error = e.message;
	}
}
async function restart() {
	state.askRestart = false;
	clearTimeout(timer);
	dirty.clear();
	try {
		await queue.catch(() => {});
		await call(API + "start_over", {}, { http: "POST" });
		images.value = {};
		await load();
	} catch (e) {
		state.error = e.message;
	}
}
async function create() {
	state.creating = true;
	state.error = "";
	try {
		await flush();
		state.created = await call(API + "create_draft", {}, { http: "POST" });
		await refreshBoot().catch(() => {});
		await nextTick();
		heading.value && heading.value.focus();
	} catch (e) {
		state.error = e.message;
		if (e.type !== "network") {
			const s = await call(API + "get_start").catch(() => null);
			if (s && s.state) take(s.state);
		}
	} finally {
		state.creating = false;
	}
}

// ---------------------------------------------------------------- choices
const template = computed(() => (info.value && info.value.templates || []).find((t) => t.id === (form.value && form.value.template.id)) || null);
const noTemplate = computed(() => Boolean(info.value && info.value.templates) && !info.value.templates.some((t) => t.installable));
const brand = computed(() => form.value.look.brand || (template.value && template.value.swatches.brand) || "#1d4ed8");
const fontOptions = computed(() => [{ value: "", label: "As in the template" }, ...info.value.fonts.filter((f) => f.kind !== "mono").map((f) => ({ value: f.stack, label: f.name + (f.own ? " (your font)" : f.scripts.includes("arabic") ? " (Arabic and Latin letters)" : f.kind === "serif" ? " (serif)" : "") }))]);
const isOn = (key) => !form.value.parts.off.includes(key);
const partNames = computed(() => ((template.value && template.value.parts) || []).filter((p) => isOn(p.key)).map((p) => p.label));
const picker = reactive({ open: false, field: null });
function picked(a) {
	images.value = { ...images.value, [a.name]: a };
	form.value.look[picker.field] = a.name;
	picker.open = false;
}
const company = ref("");
async function copyCompany() {
	try {
		const c = await call(API + "company_details", { company: company.value });
		for (const [k, v] of Object.entries(c)) if (v) form.value.business[k] = v;
	} catch (e) {
		state.error = e.message;
	}
}

onMounted(load);
onBeforeUnmount(() => {
	flush().catch(() => {});
	fontStyle && fontStyle.remove();
});
</script>

<template>
	<div class="st">
		<span v-if="loading" class="stu-skeleton st-wait" aria-busy="true"></span>
		<StudioCard v-else-if="loadError"><StudioEmptyState icon="CircleAlert" title="The start wizard couldn't be loaded">{{ loadError }}<template #actions><StudioButton @click="load">Try again</StudioButton></template></StudioEmptyState></StudioCard>
		<StudioCard v-else-if="!info.allowed"><StudioEmptyState icon="Lock" title="A Studio Administrator creates the website">Ask an administrator of this site to start it, or to give you that role.</StudioEmptyState></StudioCard>
		<StudioCard v-else-if="state.created"><div class="st-done">
			<StudioIcon name="CircleCheck" :size="40" />
			<h1 ref="heading" tabindex="-1">{{ state.created.website_name }} has a draft website.</h1>
			<p>Only your team can see it. Next, replace the sample texts and records with your own, read every page, then publish.</p>
			<div class="st-done__go">
				<StudioButton variant="primary" icon="PanelsTopLeft" :to="`/editor/${state.created.home_page}`">Edit the home page</StudioButton>
				<StudioButton to="/content" icon="Database">Replace sample content</StudioButton>
				<StudioButton to="/">See what's left to do</StudioButton>
			</div>
		</div></StudioCard>
		<StudioCard v-else-if="info.has_website"><StudioEmptyState icon="CircleCheck" title="This site already has a website">Each site has one Studio website.<template #actions><StudioButton variant="primary" to="/editor">Edit website</StudioButton></template></StudioEmptyState></StudioCard>
		<template v-else>
			<header class="st-head">
				<p class="stu-eyebrow">Create your website</p>
				<ol class="st-steps" aria-label="Steps">
					<li v-for="(s, i) in STEPS" :key="s.key" :class="{ 'is-done': i < index, 'is-now': i === index }">
						<button type="button" :disabled="i > index || state.creating" :aria-current="i === index ? 'step' : undefined" @click="i < index && go(s.key)"><i aria-hidden="true"><StudioIcon v-if="i < index" name="Check" :size="13" /><template v-else>{{ i + 1 }}</template></i><span>{{ s.label }}</span></button>
					</li>
				</ol>
			</header>
			<p v-if="state.resumed" class="st-resume"><StudioIcon name="History" :size="16" />Your earlier answers are still here. <button type="button" class="sc-link" @click="state.askRestart = true">Start over</button></p>
			<div class="st-grid">
				<form class="st-form" novalidate @submit.prevent="step === 'review' ? create() : go(STEPS[index + 1].key)">
					<h1 ref="heading" tabindex="-1">{{ current.title }}</h1>
					<p class="st-lead">{{ current.lead }}</p>

					<div v-if="step === 'business'" class="st-fields">
						<div v-if="info.companies.length" class="st-company">
							<StudioField v-model="company" label="Copy from ERPNext" type="select" :options="[{ value: '', label: 'Choose a company' }, ...info.companies.map((c) => ({ value: c, label: c }))]" hint="Fills in the name, country, email and phone. ERPNext isn't changed." />
							<StudioButton :disabled="!company" @click="copyCompany">Copy</StudioButton>
						</div>
						<StudioField v-model="form.business.language" label="Language of the website" type="select" :options="info.languages.map((l) => ({ value: l, label: l }))" :hint="form.business.language === 'English' ? null : `Pages run from right to left, with ${form.business.language} fonts and form labels. The template's sample texts stay in English until you replace them.`" />
						<StudioField v-model="form.business.name" label="Business name" required :maxlength="info.limits.name" :error="fieldError('name')" />
						<StudioField v-model="form.business.description" label="What does it do?" type="textarea" :maxlength="info.limits.description" hint="One or two sentences, shown at the end of every page and in search results." />
						<StudioField v-model="form.business.tagline" label="Tagline" :maxlength="info.limits.tagline" hint="Optional. A few words that go with the name." />
						<div class="st-two">
							<StudioField v-model="form.business.email" label="Email for visitors" type="email" required :maxlength="info.limits.email" :error="fieldError('email')" />
							<StudioField v-model="form.business.phone" label="Phone" type="tel" :maxlength="info.limits.phone" />
							<StudioField v-model="form.business.whatsapp" label="WhatsApp" type="tel" :maxlength="info.limits.whatsapp" />
							<StudioField v-model="form.business.country" label="Country" type="select" :options="[{ value: '', label: 'Not chosen' }, ...info.countries.map((c) => ({ value: c, label: c }))]" />
						</div>
						<StudioField v-model="form.business.address" label="Address" :maxlength="info.limits.address" />
					</div>

					<div v-else-if="step === 'template'">
						<p v-if="noTemplate" class="sc-problem"><StudioIcon name="CircleAlert" :size="16" />No template can be used on this site yet. Concept templates can only be previewed.</p>
						<ul class="st-templates" role="list">
							<li v-for="t in info.templates" :key="t.id">
								<label :class="{ 'is-on': form.template.id === t.id, 'is-off': !t.installable }">
									<input v-model="form.template.id" type="radio" name="template" :value="t.id" :disabled="!t.installable" />
									<img v-if="t.thumbnail" class="st-swatch" :src="t.thumbnail" alt="" width="960" height="600" />
									<span v-else class="st-swatch" aria-hidden="true" :style="{ background: `linear-gradient(135deg, ${(t.swatches || {})['surface-dark'] || '#0b1530'}, ${(t.swatches || {}).brand || '#4f46e5'})` }"></span>
									<span><b>{{ t.name }}</b><small>{{ t.summary }}</small><small v-if="!t.installable" class="st-why">{{ [...(t.errors || []), ...(t.missing || [])][0] || "Concept: it can be previewed but not used yet." }}</small></span>
								</label>
							</li>
						</ul>
					</div>

					<div v-else-if="step === 'look'" class="st-fields">
						<div class="st-images">
							<BrandImage label="Logo" :image="images[form.look.logo]" @choose="Object.assign(picker, { open: true, field: 'logo' })" @remove="form.look.logo = null" />
							<BrandImage label="Logo for dark areas" dark :image="images[form.look.logo_on_dark]" @choose="Object.assign(picker, { open: true, field: 'logo_on_dark' })" @remove="form.look.logo_on_dark = null" />
						</div>
						<p class="ed-hint">No logo yet? The website shows the name instead.</p>
						<div class="st-colours" role="group" aria-label="Suggested colours">
							<button v-for="c in COLOURS" :key="c" type="button" :style="{ background: c }" :aria-label="`Use the colour ${c}`" :aria-pressed="form.look.brand === c ? 'true' : 'false'" @click="form.look.brand = c"></button>
						</div>
						<ColorField label="Main colour" hint="Buttons, links and highlights. A colour that is hard to read is darkened a little." :model-value="brand" @update:model-value="(v) => (form.look.brand = v)" />
						<button v-if="form.look.brand" type="button" class="sc-link st-reset" @click="form.look.brand = null">Use the template's colours</button>
						<div class="st-two">
							<StudioField label="Headings" type="select" :options="fontOptions" :model-value="form.look.heading || ''" @update:model-value="(v) => (form.look.heading = v || null)" />
							<StudioField label="Text" type="select" :options="fontOptions" :model-value="form.look.body || ''" @update:model-value="(v) => (form.look.body = v || null)" />
						</div>
					</div>

					<ul v-else-if="step === 'parts'" class="st-parts" role="list">
						<li><span class="st-fixed"><StudioIcon name="Check" :size="16" /></span><span><b>Home page, contact page with an enquiry form</b><small>Always included</small></span></li>
						<li v-for="p in (template && template.parts) || []" :key="p.key">
							<label><input type="checkbox" :checked="isOn(p.key)" @change="form.parts.off = togglePart(form.parts.off, p.key, $event.target.checked)" /><span><b>{{ p.label }}</b><small>{{ p.description }}</small></span></label>
						</li>
					</ul>

					<div v-else>
						<dl class="st-review">
							<div><dt>Business</dt><dd><bdi>{{ form.business.name }}</bdi><small>{{ [form.business.language, form.business.email, form.business.phone].filter(Boolean).join(" · ") }}</small></dd><dd><button type="button" class="sc-link" @click="go('business')">Change<span class="stu-sr-only"> the business details</span></button></dd></div>
							<div><dt>Template</dt><dd>{{ template ? template.name : "Not chosen" }}</dd><dd><button type="button" class="sc-link" @click="go('template')">Change<span class="stu-sr-only"> the template</span></button></dd></div>
							<div><dt>Look</dt><dd class="st-look"><i :style="{ background: brand }" aria-hidden="true"></i>{{ form.look.logo ? "Your logo" : "Name instead of a logo" }}</dd><dd><button type="button" class="sc-link" @click="go('look')">Change<span class="stu-sr-only"> the look</span></button></dd></div>
							<div><dt>Parts</dt><dd>{{ ["Home", "Contact", ...partNames].join(", ") }}</dd><dd><button type="button" class="sc-link" @click="go('parts')">Change<span class="stu-sr-only"> the parts</span></button></dd></div>
						</dl>
						<p class="sc-small">The template brings sample texts, services and projects. Studio won't publish sample records until you replace them. Before you publish, it also lists the pages that still have the template's texts, so you can check that they're true for you.</p>
					</div>

					<p v-if="state.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" /><span>{{ state.error }} <button v-if="state.conflict" type="button" class="sc-link" @click="load">Load the answers</button></span></p>
					<footer class="st-foot">
						<StudioButton v-if="index" :disabled="state.creating" @click="go(STEPS[index - 1].key)">Back</StudioButton>
						<StudioButton v-if="step !== 'review'" type="submit" variant="primary" icon-right="ArrowRight" :disabled="step === 'template' && noTemplate">Continue</StudioButton>
						<StudioButton v-else type="submit" variant="primary" icon="WandSparkles" :disabled="state.creating || unanswered.length > 0">{{ state.creating ? "Creating your website…" : "Create draft website" }}</StudioButton>
					</footer>
				</form>
				<div class="st-preview"><StartPreview :version="rev" :ready="Boolean(template) && rev > 0" :busy="state.saving > 0" /></div>
			</div>
		</template>

		<MediaPicker :open="picker.open" @close="picker.open = false" @pick="picked" />
		<StudioDialog :open="state.askRestart" title="Start over?" width="420px" @close="state.askRestart = false">
			<p>This clears your answers and the logo you uploaded here.</p>
			<template #footer><StudioButton @click="state.askRestart = false">Keep my answers</StudioButton><StudioButton variant="primary" @click="restart">Start over</StudioButton></template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.st-wait { display: block; height: 520px; border-radius: 16px; }
.st-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 24px; margin-bottom: 18px; }
.st-steps { display: flex; gap: 6px; margin: 0; padding: 0; list-style: none; }
.st-steps button { display: flex; align-items: center; gap: 8px; min-height: 40px; padding: 0 12px 0 8px; border: 0; border-radius: 999px; background: none; color: var(--stu-text-2); font: 600 13.5px/1 var(--stu-font-ui); }
.st-steps .is-done button { cursor: pointer; }
.st-steps .is-done button:hover { background: #fff; }
.st-steps .is-now button { background: #fff; color: var(--stu-navy); box-shadow: var(--stu-shadow-sm); }
.st-steps i { display: grid; place-items: center; width: 24px; height: 24px; border: 1.5px solid var(--stu-border); border-radius: 50%; font-style: normal; font-size: 12px; }
.st-steps .is-now i { border-color: var(--stu-action); background: var(--stu-action); color: #fff; }
.st-steps .is-done i { border-color: var(--stu-success); color: var(--stu-success); }
.st-resume { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 14px; font-size: 14px; color: var(--stu-text-2); }
.st-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: 22px; align-items: start; }
.st-form { min-width: 0; padding: 26px; border: 1px solid var(--stu-border); border-radius: 16px; background: #fff; }
.st-form h1, .st-done h1 { font-size: 26px; font-weight: 800; letter-spacing: -0.02em; outline: none; }
.st-lead { margin: 6px 0 22px; color: var(--stu-text-2); line-height: 1.55; }
.st-two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin: 16px 0; align-items: start; }
.st-two :deep(.stu-field + .stu-field) { margin-top: 0; }
.st-company { display: grid; grid-template-columns: 1fr auto; gap: 10px; align-items: center; margin-bottom: 18px; padding: 14px 16px; border-radius: 12px; background: var(--stu-frost); }
.st-images { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 10px; }
.st-colours { display: flex; flex-wrap: wrap; gap: 10px; margin: 20px 0 14px; }
.st-colours button { width: 36px; height: 36px; border: 3px solid #fff; border-radius: 50%; box-shadow: 0 0 0 1px var(--stu-border); cursor: pointer; }
.st-colours button[aria-pressed="true"] { box-shadow: 0 0 0 2px var(--stu-navy); }
.st-reset { margin-top: 8px; font-size: 13px; }
.st-templates, .st-parts { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.st-templates label { display: grid; grid-template-columns: auto 132px 1fr; gap: 14px; align-items: center; padding: 14px; border: 1.5px solid var(--stu-border); border-radius: 12px; cursor: pointer; }
.st-templates .is-on { border-color: var(--stu-action); }
.st-templates .is-off { cursor: not-allowed; }
.st-swatch { display: block; width: 132px; height: 82px; border: 1px solid var(--stu-border); border-radius: 8px; object-fit: cover; object-position: top; }
small { display: block; margin-top: 3px; font-size: 13px; line-height: 1.5; font-weight: 400; color: var(--stu-text-2); }
.st-why { color: var(--stu-warning); }
.st-parts li > label, .st-parts li:first-child { display: flex; gap: 12px; align-items: flex-start; padding: 12px 14px; border: 1px solid var(--stu-border); border-radius: 12px; }
.st-parts label { cursor: pointer; }
.st-parts input, .st-templates input { width: 18px; height: 18px; margin-top: 2px; accent-color: var(--stu-action); }
.st-fixed { color: var(--stu-success); }
.st-review { margin: 0 0 16px; }
.st-review > div { display: grid; grid-template-columns: 92px 1fr auto; gap: 14px; padding: 13px 0; border-bottom: 1px solid var(--stu-border); }
.st-review dt { font-weight: 700; font-size: 13.5px; }
.st-review dd { min-width: 0; margin: 0; font-size: 14.5px; overflow-wrap: anywhere; }
.st-look { display: flex; align-items: center; gap: 9px; }
.st-look i { width: 20px; height: 20px; border-radius: 6px; }
.st-foot { display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px; }
.st-preview { position: sticky; top: calc(var(--stu-header-height) + 16px); height: calc(100vh - var(--stu-header-height) - 40px); min-height: 440px; }
.st-done { padding: 44px 0; text-align: center; }
.st-done h1 { margin-top: 12px; }
.st-done > :deep(.stu-icon) { color: var(--stu-success); }
.st-done p { max-width: 520px; margin: 10px auto 22px; color: var(--stu-text-2); line-height: 1.6; }
.st-done__go { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; }
@media (max-width: 1080px) {
	.st-grid { grid-template-columns: minmax(0, 1fr); }
	.st-preview { position: static; height: 560px; }
}
@media (max-width: 640px) {
	.st-form { padding: 18px; }
	.st-templates label { grid-template-columns: auto 1fr; }
	.st-swatch { grid-column: 2; }
	.st-templates label > :last-child { grid-column: 1 / -1; }
	.st-two { grid-template-columns: minmax(0, 1fr); }
	.st-steps span { display: none; }
	.st-steps .is-now span { display: inline; }
	.st-steps button { padding: 0 6px; }
}
</style>
