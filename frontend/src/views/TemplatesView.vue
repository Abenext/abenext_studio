<script setup>
/* Template library (ui-ux §6.2–6.3): the template packages installed with Studio, each with an honest
   compatibility report, where its pages will go on this site, and creating the website from one. */
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { call } from "@/lib/api";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioIcon from "@/components/StudioIcon.vue";
import TemplatePreview from "@/components/TemplatePreview.vue";

const router = useRouter();
const data = ref(null);
const loading = ref(true);
const loadError = ref("");
const filter = ref("All");

async function load() {
	loading.value = true;
	loadError.value = "";
	try {
		data.value = await call("abenext_studio.api.templates.list_templates");
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}
onMounted(load);

const categories = computed(() => {
	const all = new Set();
	for (const t of data.value?.templates || []) for (const c of t.categories || []) all.add(c);
	return ["All", ...[...all].sort()];
});
const shown = computed(() => (data.value?.templates || []).filter((t) => filter.value === "All" || (t.categories || []).includes(filter.value)));

function status(t) {
	if (t.installed_version) return { label: `Installed ${t.installed_version}`, tone: "success" };
	if (t.errors && t.errors.length) return { label: "Has problems", tone: "error" };
	if (t.status === "production") return { label: "Production", tone: "brand" };
	return { label: "Concept", tone: "warning" };
}
function heroStyle(t) {
	const s = t.swatches || {};
	return { background: `linear-gradient(135deg, ${s["surface-dark"] || "#0b1530"} 0%, ${s.brand || "#4f46e5"} 120%)` };
}
const motionLabel = { none: "No motion", low: "Calm motion", medium: "Standard motion", high: "Expressive motion" };

// ---------------------------------------------------------------- preview
const previewing = ref(null);
const canPreview = (t) => !(t.errors || []).length && (t.pages || []).length > 0;
function openPreview(t) {
	previewing.value = t;
}

// ---------------------------------------------------------------- detail
const detail = reactive({ open: false, loading: false, error: "", t: null, confirm: false, installing: false, installError: "" });
async function openDetail(t) {
	Object.assign(detail, { open: true, loading: true, error: "", t: { ...t }, confirm: false, installing: false, installError: "" });
	try {
		detail.t = await call("abenext_studio.api.templates.get_template", { template: t.id });
		detail.t.installed_version = t.installed_version;
	} catch (e) {
		detail.error = e.message;
	} finally {
		detail.loading = false;
	}
}
const moved = computed(() => Object.values(detail.t?.route_plan || {}).filter((r) => r.route !== r.wanted));
const blockReason = computed(() => {
	const t = detail.t;
	if (!t || !data.value) return "";
	if (!data.value.can_install) return "Only a Studio Administrator can create the website from a template.";
	if (data.value.has_website) return "This site already has a Studio website. Templates create a new website, so this is available only on a site without one.";
	if ((t.errors || []).length) return "This template has problems, listed above, and can't be used until they're fixed.";
	if ((t.missing || []).length) return "This site is missing something the template needs, listed above.";
	if (!t.installable) return "Concept design: it can be reviewed but not installed yet.";
	return "";
});
async function install() {
	detail.installing = true;
	detail.installError = "";
	try {
		await call("abenext_studio.api.templates.create_website_from_template", { template: detail.t.id }, { http: "POST" });
		detail.open = false;
		await router.push({ path: "/pages", query: { created: detail.t.name } });
	} catch (e) {
		detail.installError = e.message;
		await load();
	} finally {
		detail.installing = false;
	}
}
function when(s) {
	return s ? new Date(s.replace(" ", "T")).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "";
}
</script>

<template>
	<div>
		<header class="tp-head">
			<p class="stu-eyebrow">Templates</p>
			<h1>Start from a template.</h1>
			<p class="tp-lead">Complete websites with pages, sample content, branding and motion. A template creates your website as drafts: nothing goes live until you publish.</p>
		</header>

		<div v-if="loadError" class="tp-error" role="alert">
			<StudioIcon name="CircleAlert" :size="18" />
			<div><b>We couldn't load the templates.</b><p>{{ loadError }}</p></div>
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>
		<template v-else>
			<div v-if="categories.length > 2" class="tp-filters" role="group" aria-label="Filter by category">
				<button v-for="c in categories" :key="c" type="button" class="tp-chip" :aria-pressed="filter === c ? 'true' : 'false'" @click="filter = c">{{ c }}</button>
			</div>
			<ul class="tp-grid" role="list" aria-label="Templates">
				<template v-if="loading">
					<li v-for="n in 2" :key="n"><span class="stu-skeleton tp-skel"></span></li>
				</template>
				<li v-for="t in shown" v-else :key="t.id">
					<article class="tp-card">
						<div class="tp-hero" :style="heroStyle(t)">
							<span class="tp-hero__name">{{ t.name }}</span>
							<span class="tp-hero__pages" aria-hidden="true">
								<span v-for="p in (t.pages || []).slice(0, 5)" :key="p.key">{{ p.title || p.key }}</span>
							</span>
						</div>
						<div class="tp-body">
							<div class="tp-meta">
								<StudioBadge :tone="status(t).tone" dot>{{ status(t).label }}</StudioBadge>
								<span v-if="t.motion_level" class="tp-small"><StudioIcon name="Sparkles" :size="14" />{{ motionLabel[t.motion_level] || t.motion_level }}</span>
								<span class="tp-small">Version {{ t.version }}</span>
							</div>
							<h2 class="tp-title">{{ t.name }}</h2>
							<p class="tp-summary">{{ t.summary }}</p>
							<p class="tp-small">{{ (t.pages || []).length }} pages<template v-for="(n, k) in t.collections" :key="k"> · {{ n }} {{ (t.collection_labels || {})[k] || k }} {{ n === 1 ? "record" : "records" }}</template></p>
							<ul v-if="(t.categories || []).length" class="tp-cats" role="list"><li v-for="c in t.categories" :key="c">{{ c }}</li></ul>
							<div class="tp-open">
								<StudioButton v-if="canPreview(t)" variant="primary" icon="Eye" :aria-label="`Preview ${t.name}`" @click="openPreview(t)">Preview</StudioButton>
								<StudioButton icon="PanelsTopLeft" :aria-label="`Review ${t.name}`" @click="openDetail(t)">Review template</StudioButton>
							</div>
						</div>
					</article>
				</li>
			</ul>
			<p v-if="!loading && !shown.length" class="tp-empty">No templates are installed with Studio yet.</p>

			<StudioCard v-if="data && data.installations && data.installations.length" title="Template history" class="tp-history">
				<ul class="tp-hist" role="list">
					<li v-for="i in data.installations" :key="i.name">
						<StudioBadge :tone="i.status === 'Installed' ? 'success' : i.status === 'Failed' ? 'error' : 'neutral'" dot>{{ i.status }}</StudioBadge>
						<span><b>{{ i.template_id }}</b> {{ i.template_version }}</span>
						<span class="tp-small">{{ when(i.finished_at) }}</span>
						<span v-if="i.error" class="tp-hist__err">{{ i.error }}</span>
					</li>
				</ul>
			</StudioCard>
		</template>

		<StudioDialog :open="detail.open" :title="detail.t ? detail.t.name : 'Template'" width="760px" @close="detail.open = false">
			<p v-if="detail.loading" class="tp-small">Checking this template against your site…</p>
			<p v-else-if="detail.error" class="tp-alert is-bad" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ detail.error }}</p>
			<template v-else-if="detail.t">
				<p class="tp-summary tp-summary--detail">{{ detail.t.summary }}</p>
				<div v-if="(detail.t.errors || []).length || (detail.t.missing || []).length" class="tp-alert is-bad" role="alert">
					<StudioIcon name="CircleAlert" :size="16" />
					<div>
						<b>This template can't be used yet.</b>
						<ul><li v-for="e in [...(detail.t.errors || []), ...(detail.t.missing || [])]" :key="e">{{ e }}</li></ul>
					</div>
				</div>
				<div v-else class="tp-alert is-good"><StudioIcon name="CircleCheck" :size="16" />Everything this template needs is installed on this site.</div>

				<section class="tp-sec" aria-labelledby="tp-pages">
					<h3 id="tp-pages">Pages</h3>
					<ul class="tp-rows" role="list">
						<li v-for="(r, key) in detail.t.route_plan" :key="key">
							<span>{{ r.title || key }}</span>
							<code>{{ r.route || "no free address" }}</code>
							<span v-if="r.route !== r.wanted" class="tp-moved">Moved from <code>{{ r.wanted }}</code></span>
						</li>
					</ul>
					<p v-if="moved.length" class="tp-small">Some addresses on this site are already used by another app or page, so these pages get the address shown. Links inside the template follow automatically, and you can change any address later in Pages.</p>
				</section>

				<section class="tp-sec" aria-labelledby="tp-parts">
					<h3 id="tp-parts">What it uses</h3>
					<ul class="tp-rows" role="list">
						<li v-for="c in detail.t.components" :key="c.id">
							<StudioIcon :name="c.have ? 'CircleCheck' : 'CircleX'" :size="16" :class="c.have ? 'tp-ok' : 'tp-bad'" />
							<code>{{ c.id }}</code>
							<span class="tp-small">needs {{ c.wants }} · {{ c.have ? `has ${c.have}` : "not installed" }}</span>
						</li>
						<li v-for="p in detail.t.presets" :key="p.id">
							<StudioIcon :name="p.have ? 'CircleCheck' : 'CircleX'" :size="16" :class="p.have ? 'tp-ok' : 'tp-bad'" />
							<code>{{ p.id }}</code>
							<span class="tp-small">animation · needs {{ p.wants }} · {{ p.have ? `has ${p.have}` : "not installed" }}</span>
						</li>
					</ul>
				</section>

				<section class="tp-sec tp-two">
					<div>
						<h3>Sample content</h3>
						<p class="tp-small">Marked as samples, so the launch checklist reminds you to replace them.</p>
						<ul class="tp-rows" role="list"><li v-for="(n, k) in detail.t.collections" :key="k"><span>{{ (detail.t.collection_labels || {})[k] || k }}</span><span class="tp-small">{{ n }} sample records</span></li></ul>
					</div>
					<div>
						<h3>Colours</h3>
						<ul class="tp-swatches" role="list"><li v-for="(v, k) in detail.t.swatches" :key="k"><span class="tp-swatch" :style="{ background: v }"></span><span class="tp-small">{{ k }}</span></li></ul>
						<p v-if="detail.t.licence && detail.t.licence.name" class="tp-small">Licence: {{ detail.t.licence.name }}</p>
					</div>
				</section>

				<div v-if="detail.confirm" class="tp-confirm">
					<b>Create your Studio website from {{ detail.t.name }}?</b>
					<p>This adds {{ Object.keys(detail.t.route_plan || {}).length }} draft pages, menus, branding and sample content. Your live website doesn't change until you publish. If anything goes wrong, everything is undone.</p>
				</div>
				<p v-if="detail.installError" class="tp-alert is-bad" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ detail.installError }}</p>
				<p v-if="blockReason" class="tp-small tp-reason"><StudioIcon name="Info" :size="15" />{{ blockReason }}</p>
			</template>
			<template #footer>
				<StudioButton @click="detail.open = false">Close</StudioButton>
				<StudioButton v-if="detail.t && !detail.loading && !detail.confirm && canPreview(detail.t)" icon="Eye" @click="openPreview(detail.t); detail.open = false">Preview</StudioButton>
				<StudioButton v-if="detail.t && !blockReason && !detail.confirm" variant="primary" icon="WandSparkles" :disabled="detail.loading" @click="detail.confirm = true">Use this template</StudioButton>
				<StudioButton v-if="detail.confirm" variant="primary" :disabled="detail.installing" @click="install">{{ detail.installing ? "Creating your website…" : "Create website" }}</StudioButton>
			</template>
		</StudioDialog>

		<TemplatePreview v-if="previewing" :template="previewing" @close="previewing = null" @review="openDetail(previewing); previewing = null" />
	</div>
</template>

<style scoped>
.tp-head { max-width: 760px; margin-bottom: 24px; }
.tp-head h1 { margin: 6px 0 8px; }
.tp-lead { margin: 0; color: var(--stu-text-2); font-size: 16px; line-height: 1.6; }
.tp-error, .tp-alert { display: flex; gap: 10px; align-items: flex-start; padding: 12px 14px; border-radius: 10px; font-size: 14px; }
.tp-error { justify-content: space-between; border: 1px solid #fecaca; background: #fef2f2; }
.tp-error p { margin: 2px 0 0; }
.tp-alert { margin: 0 0 16px; }
.tp-alert.is-bad { background: #fef2f2; color: #991b1b; }
.tp-alert.is-good { background: #ecfdf5; color: #065f46; }
.tp-alert ul { margin: 6px 0 0; padding-left: 18px; }
.tp-filters { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
.tp-chip { padding: 6px 14px; border: 1px solid var(--stu-border); border-radius: 999px; background: #fff; color: var(--stu-navy); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
.tp-chip[aria-pressed="true"] { border-color: var(--stu-navy); background: var(--stu-navy); color: #fff; }
.tp-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 20px; margin: 0; padding: 0; list-style: none; }
.tp-skel { display: block; height: 380px; border-radius: 16px; }
.tp-card { display: flex; flex-direction: column; height: 100%; overflow: hidden; border: 1px solid var(--stu-border); border-radius: 16px; background: #fff; transition: box-shadow 200ms, transform 200ms; }
.tp-card:hover { transform: translateY(-2px); box-shadow: 0 14px 34px rgb(15 23 42 / 0.1); }
.tp-hero { position: relative; display: grid; align-content: space-between; gap: 18px; min-height: 170px; padding: 22px; color: #fff; }
.tp-hero__name { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; }
.tp-hero__pages { display: flex; flex-wrap: wrap; gap: 6px; }
.tp-hero__pages span { padding: 3px 9px; border-radius: 999px; background: rgb(255 255 255 / 0.16); font-size: 12px; font-weight: 600; }
.tp-body { display: grid; flex: 1; align-content: start; gap: 10px; padding: 18px 20px 20px; }
.tp-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.tp-small { display: inline-flex; align-items: center; gap: 5px; margin: 0; color: var(--stu-text-2); font-size: 13px; }
.tp-title { margin: 2px 0 0; font-size: 20px; }
.tp-summary { margin: 0; color: var(--stu-text-2); line-height: 1.55; }
.tp-summary--detail { margin-bottom: 14px; }
.tp-cats { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; padding: 0; list-style: none; }
.tp-cats li { padding: 2px 8px; border-radius: 6px; background: var(--stu-canvas); font-size: 12px; font-weight: 600; color: var(--stu-text-2); }
.tp-open { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 6px; }
.tp-empty { color: var(--stu-text-2); }
.tp-history { margin-top: 28px; }
.tp-hist { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.tp-hist li { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; font-size: 14px; }
.tp-hist__err { flex-basis: 100%; color: #991b1b; font-size: 13px; }
.tp-sec { margin-top: 18px; }
.tp-sec h3 { margin: 0 0 8px; font-size: 14px; }
.tp-rows { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
.tp-rows li { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 14px; }
.tp-rows code { padding: 1px 6px; border-radius: 5px; background: var(--stu-canvas); font-size: 12.5px; }
.tp-moved { color: #92400e; font-size: 12.5px; }
.tp-ok { color: #059669; }
.tp-bad { color: #dc2626; }
.tp-two { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
.tp-swatches { display: flex; flex-wrap: wrap; gap: 12px; margin: 0 0 8px; padding: 0; list-style: none; }
.tp-swatches li { display: grid; justify-items: center; gap: 4px; }
.tp-swatch { width: 34px; height: 34px; border-radius: 10px; border: 1px solid var(--stu-border); }
.tp-confirm { margin-top: 18px; padding: 14px 16px; border: 1px solid var(--stu-border); border-radius: 10px; background: var(--stu-canvas); }
.tp-confirm p { margin: 6px 0 0; color: var(--stu-text-2); font-size: 14px; }
.tp-reason { margin-top: 16px; }
@media (max-width: 640px) {
	.tp-grid { grid-template-columns: 1fr; }
	.tp-two { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) {
	.tp-card, .tp-card:hover { transition: none; transform: none; }
}
</style>
