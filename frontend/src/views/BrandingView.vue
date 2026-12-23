<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { onBeforeRouteLeave, useRouter } from "vue-router";
import { call } from "@/lib/api";
import { boot } from "@/lib/boot";
import { COLOR_GROUPS, PRESET_NAMES, applyPreset, colorName, firstFont, presetOf, sameData } from "@/lib/branding";
import "@/styles/editor.css";
import BrandImage from "@/components/branding/BrandImage.vue";
import OwnFonts from "@/components/branding/OwnFonts.vue";
import BrandPreview from "@/components/branding/BrandPreview.vue";
import ColorField from "@/components/branding/ColorField.vue";
import MediaPicker from "@/components/editor/MediaPicker.vue";
import PresenceNote from "@/components/PresenceNote.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const router = useRouter();
const loading = ref(true);
const error = ref("");
const data = ref(null);
const identity = ref({});
const tokens = ref(null);
const images = ref({});
const check = ref(null); // css, contrast report and suggestions for the tokens on screen
const state = reactive({ saving: false, error: "", conflict: false, done: "", adjusted: false });
const version = ref(0);
let fontStyle = null;

function show(d) {
	data.value = d;
	identity.value = { ...d.identity };
	tokens.value = JSON.parse(JSON.stringify(d.theme.tokens));
	images.value = { ...images.value, ...d.images };
	check.value = d.check;
	Object.assign(state, { error: "", conflict: false, adjusted: false });
}
function showFaces(css) {
	if (!fontStyle) fontStyle = document.head.appendChild(document.createElement("style"));
	fontStyle.textContent = css;
}
async function load() {
	loading.value = true;
	error.value = "";
	try {
		const d = await call("abenext_studio.api.branding.get_branding");
		showFaces(d.font_faces);
		show(d);
	} catch (e) {
		error.value = e.message;
	} finally {
		loading.value = false;
	}
}
const canDesign = computed(() => Boolean(data.value && data.value.can.design));
const canEdit = computed(() => Boolean(data.value && data.value.can.edit_content));
const identityChanges = computed(() => (data.value ? Object.fromEntries(Object.entries(identity.value).filter(([k, v]) => (v || null) !== (data.value.identity[k] || null))) : {}));
const themeDirty = computed(() => Boolean(data.value) && !sameData(tokens.value, data.value.theme.tokens));
const dirty = computed(() => themeDirty.value || Object.keys(identityChanges.value).length > 0);

// ---------------------------------------------------------------- changing the theme
let timer = null;
let seq = 0;
function change(next) {
	tokens.value = next;
	state.done = "";
	clearTimeout(timer);
	timer = setTimeout(refresh, 120);
}
async function refresh() {
	const mine = ++seq;
	try {
		const r = await call("abenext_studio.api.branding.check_tokens", { tokens: tokens.value }, { http: "POST" });
		if (mine === seq) check.value = r;
	} catch (e) {
		if (mine === seq) state.error = e.message;
	}
}
const setColor = (key, value) => change({ ...tokens.value, colors: { ...tokens.value.colors, [key]: value } });
let paletteTimer = null;
let paletteSeq = 0;
const picked = reactive({ brand: null, ink: null });
function palette(which, value) {
	picked[which] = value;
	clearTimeout(paletteTimer);
	paletteTimer = setTimeout(async () => {
		const mine = ++paletteSeq;
		try {
			const params = { brand_color: picked.brand || tokens.value.colors.brand };
			if (picked.ink) params.ink = picked.ink;
			const r = await call("abenext_studio.api.branding.make_palette", params);
			if (mine !== paletteSeq) return;
			state.adjusted = r.adjusted;
			change({ ...tokens.value, colors: r.colors });
		} catch (e) {
			state.error = e.message;
		}
	}, 90);
}
function setFont(role, stack) {
	change({ ...tokens.value, type: { ...tokens.value.type, families: { ...tokens.value.type.families, [role]: stack } } });
}
const preset = (kind) => presetOf(kind, tokens.value, data.value.presets);
const setPreset = (kind, name) => change(applyPreset(kind, name, tokens.value, data.value.presets));
const setEyebrow = (v) => change({ ...tokens.value, details: { ...(tokens.value.details || {}), eyebrow: v } });

const SYSTEM = { sans: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif", mono: "ui-monospace, SFMono-Regular, Menlo, monospace" };
const fontLabel = (f) => f.name + (f.own ? " (your font)" : f.scripts.includes("arabic") ? " (Arabic and Latin letters)" : f.kind === "serif" ? " (serif)" : "");
// On an Arabic or Urdu website: the fonts whose Arabic letters come from the language's own font.
const completed = computed(() => {
	const l = data.value.language;
	if (!l.script) return [];
	return ["heading", "body"].map((r) => data.value.fonts.find((f) => f.name === firstFont(tokens.value.type.families[r]))).filter((f, i, all) => f && (!f.scripts.includes(l.script) || f.lacks.includes(l.code)) && all.indexOf(f) === i).map((f) => f.name);
});
const SAMPLE = { Arabic: "نص تجريبي: كلمات بسيطة وسهلة القراءة. 0123456789", Urdu: "نمونہ متن: سادہ الفاظ، پڑھنے میں آسان۔ 0123456789" };
const sampleFont = (role) => (data.value.language.font ? tokens.value.type.families[role].replace(/^([^,]+)/, `$1, '${data.value.language.font}'`) : tokens.value.type.families[role]);
// Fonts were added or removed: unsaved choices on this screen stay.
function fontsChanged(r) {
	Object.assign(data.value, { fonts: r.fonts, own_fonts: r.own_fonts });
	showFaces(r.font_faces);
	refresh();
}
function fontOptions(role) {
	const mono = role === "mono";
	const list = data.value.fonts.filter((f) => (f.kind === "mono") === mono);
	const now = tokens.value.type.families[role];
	const name = firstFont(now);
	const own = !list.some((f) => f.name === name) && name !== firstFont(mono ? SYSTEM.mono : SYSTEM.sans);
	return [
		...(own ? [{ value: now, label: `${name} (not part of Studio)` }] : []),
		{ value: mono ? SYSTEM.mono : SYSTEM.sans, label: "Standard font of each device" },
		...list.map((f) => ({ value: f.stack, label: fontLabel(f) })),
	];
}
function fontValue(role) {
	const name = firstFont(tokens.value.type.families[role]);
	const f = data.value.fonts.find((x) => x.name === name);
	if (f) return f.stack;
	return name === firstFont(SYSTEM.sans) ? SYSTEM.sans : name === firstFont(SYSTEM.mono) ? SYSTEM.mono : tokens.value.type.families[role];
}

// ---------------------------------------------------------------- readability
const failing = computed(() => (check.value && check.value.report ? check.value.report.checks.filter((c) => !c.pass) : []));
const passing = computed(() => (check.value && check.value.report ? check.value.report.checks.filter((c) => c.pass) : []));
const suggestions = computed(() => (check.value && check.value.suggestions) || []);
function fix(list) {
	const colors = { ...tokens.value.colors };
	for (const s of list) colors[s.token] = s.to;
	change({ ...tokens.value, colors });
}

// ---------------------------------------------------------------- images
const picker = reactive({ open: false, field: null });
function pickedImage(a) {
	images.value = { ...images.value, [a.name]: a };
	identity.value[picker.field] = a.name;
	picker.open = false;
	state.done = "";
}
const imageOf = (field) => images.value[identity.value[field]] || null;

// ---------------------------------------------------------------- saving and leaving
async function save() {
	Object.assign(state, { saving: true, error: "", conflict: false, done: "" });
	try {
		const d = await call(
			"abenext_studio.api.branding.save_branding",
			{
				website_rev: data.value.website_rev,
				identity: Object.keys(identityChanges.value).length ? identityChanges.value : null,
				theme_rev: data.value.theme.draft_rev,
				tokens: themeDirty.value ? tokens.value : null,
			},
			{ http: "POST" }
		);
		show(d);
		picked.brand = picked.ink = null;
		version.value++;
		state.done = "Saved. The live website shows it after you publish.";
		return true;
	} catch (e) {
		state.error = e.message;
		state.conflict = e.type === "conflict";
		return false;
	} finally {
		state.saving = false;
	}
}
function discard() {
	show(data.value);
	picked.brand = picked.ink = null;
	check.value = data.value.check;
}
const leaving = ref(null);
let sure = false;
onBeforeRouteLeave((to) => {
	if (!dirty.value || sure) return true;
	leaving.value = to.fullPath;
	return false;
});
async function leave(keep) {
	const to = leaving.value;
	leaving.value = null;
	if (keep && !(await save())) return;
	sure = true;
	router.push(to);
}
function beforeUnload(e) {
	if (!dirty.value) return;
	e.preventDefault();
	e.returnValue = "";
}
onMounted(() => {
	window.addEventListener("beforeunload", beforeUnload);
	if (boot.website.exists) load();
	else loading.value = false;
});
onBeforeUnmount(() => {
	window.removeEventListener("beforeunload", beforeUnload);
	clearTimeout(timer);
	clearTimeout(paletteTimer);
	fontStyle && fontStyle.remove();
});
</script>

<template>
	<div class="br">
		<header class="br-head">
			<div>
				<h1>Branding</h1>
				<p>Your logo, colours and fonts, on every page.</p>
			</div>
			<div v-if="data && canEdit" class="br-save">
				<span role="status">{{ state.saving ? "Saving…" : dirty ? "Unsaved changes" : state.done }}</span>
				<StudioButton v-if="dirty" :disabled="state.saving" @click="discard">Discard</StudioButton>
				<StudioButton variant="primary" :disabled="!dirty || state.saving" @click="save">Save branding</StudioButton>
			</div>
		</header>

		<StudioCard v-if="!boot.website.exists"><StudioEmptyState icon="Palette" title="No website yet">Create a website from a template first.<template #actions><StudioButton to="/templates" variant="primary">Explore templates</StudioButton></template></StudioEmptyState></StudioCard>
		<StudioCard v-else-if="error"><StudioEmptyState icon="CircleAlert" title="Branding couldn't be loaded">{{ error }}<template #actions><StudioButton @click="load">Try again</StudioButton></template></StudioEmptyState></StudioCard>
		<span v-else-if="loading" class="stu-skeleton br-wait" aria-busy="true"></span>
		<template v-else>
			<p v-if="state.error" class="ed-note is-bad" role="alert"><StudioIcon name="CircleAlert" :size="16" /><span>{{ state.error }} <button v-if="state.conflict" type="button" class="br-link" @click="load">Open the newer version</button></span></p>
			<p v-if="!canDesign" class="ed-note"><StudioIcon name="Lock" :size="16" /><span>Changing the logo, colours and fonts needs the Website Designer role.</span></p>
			<PresenceNote :place="`branding:${data.website}`" what="the branding" :rev="data.website_rev + data.theme.draft_rev" :busy="state.saving" :dirty="dirty" @reload="load" />
			<div class="br-grid">
				<div class="br-forms">
					<StudioCard title="Name and logo">
						<div class="br-two">
							<StudioField label="Website name" required :maxlength="140" :disabled="!canEdit" :model-value="identity.website_name || ''" @update:model-value="(v) => (identity.website_name = v)" />
							<StudioField label="Tagline" :maxlength="140" :disabled="!canEdit" :model-value="identity.tagline || ''" @update:model-value="(v) => (identity.tagline = v)" />
						</div>
						<div class="br-images">
							<BrandImage label="Logo" :image="imageOf('organization_logo')" :disabled="!canDesign" @choose="Object.assign(picker, { open: true, field: 'organization_logo' })" @remove="identity.organization_logo = null" />
							<BrandImage label="Logo on dark" dark :image="imageOf('logo_on_dark')" :disabled="!canDesign" @choose="Object.assign(picker, { open: true, field: 'logo_on_dark' })" @remove="identity.logo_on_dark = null" />
							<BrandImage label="Browser icon" square :image="imageOf('favicon')" :disabled="!canDesign" @choose="Object.assign(picker, { open: true, field: 'favicon' })" @remove="identity.favicon = null" />
						</div>
						<p class="ed-hint">Headers and footers that have a logo of their own keep it; remove it in the visual editor to use this one. The browser icon works best as a square image of at least 180 × 180 pixels.</p>
						<p v-if="imageOf('favicon') && imageOf('favicon').vector" class="ed-hint">Your browser icon is an SVG. Browser tabs show it, but phones that add the website to their home screen don't. Choose a PNG if that matters.</p>
					</StudioCard>

					<StudioCard title="Colours">
						<div class="br-two">
							<ColorField label="Main colour" hint="Buttons, links and highlights. All other colours follow." :model-value="picked.brand || tokens.colors.brand" :disabled="!canDesign" @update:model-value="(v) => palette('brand', v)" />
							<ColorField label="Text and dark areas" :model-value="picked.ink || tokens.colors.ink" :disabled="!canDesign" @update:model-value="(v) => palette('ink', v)" />
						</div>
						<p v-if="state.adjusted" class="ed-note"><StudioIcon name="Info" :size="16" /><span>That colour is hard to read as text or on buttons, so Studio uses a darker shade of it: <b>{{ tokens.colors.brand }}</b>.</span></p>
						<ul class="br-swatches" aria-hidden="true"><li v-for="k in ['brand', 'action-hover', 'surface-tint', 'surface-alt', 'ink-muted', 'surface-dark']" :key="k" :style="{ background: tokens.colors[k] }"></li></ul>

						<div class="br-check" :class="failing.some((c) => c.blocking) ? 'is-bad' : 'is-ok'" role="status">
							<StudioIcon :name="failing.some((c) => c.blocking) ? 'CircleAlert' : 'CircleCheck'" :size="18" />
							<div>
								<b>{{ failing.some((c) => c.blocking) ? "Some text would be hard to read" : "All text is easy to read" }}</b>
								<ul v-if="failing.length">
									<li v-for="c in failing" :key="c.fg + c.bg">{{ colorName(c.fg) }} on {{ colorName(c.bg).toLowerCase() }}: {{ c.ratio }} to 1, {{ c.blocking ? "needs" : "better" }} {{ c.required }}</li>
								</ul>
								<StudioButton v-if="suggestions.length && canDesign" size="sm" icon="WandSparkles" @click="fix(suggestions)">Fix {{ suggestions.length === 1 ? "it" : "them" }} with the nearest shades</StudioButton>
								<p v-if="failing.some((c) => c.blocking)">You can save this, but not publish it.</p>
							</div>
						</div>
						<details class="br-more">
							<summary>All colours</summary>
							<fieldset v-for="g in COLOR_GROUPS" :key="g.label"><legend>{{ g.label }}</legend>
								<div class="br-colors"><ColorField v-for="(name, key) in g.keys" :key="key" small :label="name" :model-value="tokens.colors[key]" :disabled="!canDesign" @update:model-value="(v) => setColor(key, v)" /></div>
							</fieldset>
							<details class="br-more"><summary>{{ passing.length }} readability checks passed</summary><ul class="br-passed"><li v-for="c in passing" :key="c.fg + c.bg">{{ colorName(c.fg) }} on {{ colorName(c.bg).toLowerCase() }}: {{ c.ratio }} to 1</li></ul></details>
						</details>
					</StudioCard>

					<StudioCard title="Fonts" subtitle="Sent from your own website, so they look the same for every visitor.">
						<div class="br-sample" aria-hidden="true" :dir="data.language.script ? 'rtl' : undefined">
							<p :style="{ fontFamily: sampleFont('heading'), fontWeight: 700 }">{{ identity.website_name || "Your website" }}</p>
							<p :style="{ fontFamily: sampleFont('body') }">{{ SAMPLE[data.language.name] || "Body text: simple words, easy to read. 0123456789" }}</p>
						</div>
						<div class="br-two">
							<StudioField label="Headings" type="select" :options="fontOptions('heading')" :model-value="fontValue('heading')" :disabled="!canDesign" @update:model-value="(v) => setFont('heading', v)" />
							<StudioField label="Text" type="select" :options="fontOptions('body')" :model-value="fontValue('body')" :disabled="!canDesign" @update:model-value="(v) => setFont('body', v)" />
						</div>
						<p v-if="completed.length" class="ed-hint">{{ completed.join(" and ") }} {{ completed.length === 1 ? "doesn't" : "don't" }} have all {{ data.language.name }} letters, so {{ data.language.font }} is used for those. Names in Latin letters keep your font.</p>
						<p v-if="check && check.missing_fonts.length" class="ed-note"><StudioIcon name="TriangleAlert" :size="16" /><span>{{ check.missing_fonts.join(" and ") }} {{ check.missing_fonts.length === 1 ? "isn't" : "aren't" }} part of Studio. Visitors who don't have {{ check.missing_fonts.length === 1 ? "it" : "them" }} see a standard font.</span></p>
						<div class="br-two">
							<StudioField label="Technical text" type="select" hint="Codes and numbers in a typewriter style." :options="fontOptions('mono')" :model-value="fontValue('mono')" :disabled="!canDesign" @update:model-value="(v) => setFont('mono', v)" />
							<fieldset class="br-pick" :disabled="!canDesign"><legend>Text size</legend>
								<div><button v-for="(name, key) in PRESET_NAMES.scale" :key="key" type="button" :aria-pressed="preset('scale') === key ? 'true' : 'false'" @click="setPreset('scale', key)">{{ name }}</button></div>
								<p v-if="!preset('scale')" class="ed-hint">This website has its own sizes.</p>
							</fieldset>
						</div>
					</StudioCard>

					<OwnFonts :fonts="data.own_fonts" :disabled="!canDesign" @changed="fontsChanged" />

					<StudioCard title="Shape and spacing">
						<fieldset class="br-pick" :disabled="!canDesign"><legend>Corners</legend>
							<div><button v-for="(name, key) in PRESET_NAMES.corners" :key="key" type="button" :aria-pressed="preset('corners') === key ? 'true' : 'false'" @click="setPreset('corners', key)"><i :style="{ borderTopLeftRadius: `${Math.min(14, data.presets.corners[key].md)}px` }"></i>{{ name }}</button></div>
							<p v-if="!preset('corners')" class="ed-hint">This website has its own corners.</p>
						</fieldset>
						<fieldset class="br-pick" :disabled="!canDesign"><legend>Space between sections</legend>
							<div><button v-for="(name, key) in PRESET_NAMES.density" :key="key" type="button" :aria-pressed="preset('density') === key ? 'true' : 'false'" @click="setPreset('density', key)">{{ name }}</button></div>
							<p v-if="!preset('density')" class="ed-hint">This website has its own spacing.</p>
						</fieldset>
						<fieldset class="br-pick" :disabled="!canDesign"><legend>Small headings</legend>
							<div>
								<button type="button" :aria-pressed="(tokens.details || {}).eyebrow !== 'dash' ? 'true' : 'false'" @click="setEyebrow('plain')">In the main colour</button>
								<button type="button" :aria-pressed="(tokens.details || {}).eyebrow === 'dash' ? 'true' : 'false'" @click="setEyebrow('dash')">With a short line</button>
							</div>
						</fieldset>
					</StudioCard>
				</div>
				<div class="br-preview"><BrandPreview :css="(check && check.css) || ''" :home-page="data.home_page" :version="version" /></div>
			</div>
		</template>

		<MediaPicker :open="picker.open" @close="picker.open = false" @pick="pickedImage" />
		<StudioDialog :open="!!leaving" title="Save your branding changes?" width="440px" @close="leaving = null">
			<p>You changed the branding and haven't saved it.</p>
			<template #footer>
				<StudioButton @click="leave(false)">Don't save</StudioButton>
				<StudioButton variant="primary" @click="leave(true)">Save branding</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.br-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; position: sticky; top: var(--stu-header-height); z-index: 5; margin: -12px 0 12px; padding: 12px 0; background: var(--stu-frost); }
h1 { font-size: var(--stu-title-page); font-weight: 800; }
.br-head p { margin-top: 6px; color: var(--stu-text-2); }
.br-save { display: flex; align-items: center; gap: 10px; font-size: 13px; color: var(--stu-text-2); }
.br-wait { display: block; height: 420px; border-radius: 14px; }
.br-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.08fr); gap: 20px; align-items: start; }
.br-forms { display: grid; gap: 18px; min-width: 0; }
.br-preview { position: sticky; top: calc(var(--stu-header-height) + 104px); height: calc(100vh - var(--stu-header-height) - 124px); min-height: 420px; }
.br-two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; align-items: start; margin-bottom: 16px; }
.br-two :deep(.stu-field + .stu-field) { margin-top: 0; }
.br-images { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-bottom: 14px; }
.br-swatches { display: flex; height: 34px; margin: 0 0 14px; padding: 0; overflow: hidden; border: 1px solid var(--stu-border); border-radius: 9px; list-style: none; }
.br-swatches li { flex: 1; }
.br-check { display: flex; gap: 10px; padding: 12px 14px; border-radius: 10px; font-size: 13px; }
.br-check > :deep(svg) { flex: none; margin-top: 1px; }
.br-check.is-ok { background: var(--stu-success-bg); color: var(--stu-success); }
.br-check.is-bad { background: var(--stu-error-bg); color: #7a1710; }
.br-check ul { margin: 6px 0 10px; padding-left: 18px; }
.br-check p { margin-top: 8px; }
.br-more { margin-top: 14px; }
.br-more summary { font-weight: 600; font-size: 13.5px; cursor: pointer; }
.br-more fieldset { min-width: 0; margin: 14px 0 0; padding: 0; border: 0; }
.br-more legend { margin-bottom: 8px; font: 700 12px/1.3 var(--stu-font-ui); color: var(--stu-text-2); }
.br-colors { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
.br-passed { margin: 8px 0 0; padding-left: 18px; color: var(--stu-text-2); font-size: 12.5px; }
.br-sample { margin-bottom: 16px; padding: 16px 18px; border-radius: 10px; background: var(--stu-frost); }
.br-sample p:first-child { font-size: 28px; line-height: 1.2; overflow-wrap: anywhere; }
.br-sample p:last-child { margin-top: 6px; font-size: 15px; color: var(--stu-text-2); }
.br-pick { min-width: 0; margin: 0; padding: 0; border: 0; }
.br-pick + .br-pick { margin-top: 18px; }
.br-pick legend { margin-bottom: 6px; padding: 0; font: 600 13px/1.3 var(--stu-font-ui); }
.br-pick div { display: flex; padding: 3px; border-radius: 9px; background: var(--stu-info-bg); }
.br-pick button { flex: 1; display: flex; align-items: center; justify-content: center; gap: 7px; min-height: 36px; padding: 0 8px; border: 0; border-radius: 7px; background: none; color: var(--stu-text-2); font: 500 13px/1.2 var(--stu-font-ui); cursor: pointer; }
.br-pick button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); font-weight: 600; box-shadow: var(--stu-shadow-sm); }
.br-pick i { width: 14px; height: 14px; border: solid currentColor; border-width: 2px 0 0 2px; }
.br-pick .ed-hint { margin-top: 6px; }
.br-link { padding: 0; border: 0; background: none; color: inherit; font-weight: 600; text-decoration: underline; cursor: pointer; }
@media (max-width: 1100px) {
	.br-grid { grid-template-columns: minmax(0, 1fr); }
	.br-preview { position: static; order: -1; height: 440px; }
	.br-head { position: static; }
}
@media (max-width: 560px) { .br-two { grid-template-columns: minmax(0, 1fr); } .br-images { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
