<script setup>
// Motion: the installed animation presets, each previewed live by the same runtime public pages use.
// Settings here are for trying a preset out; choosing motion for a section happens in the editor.
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/lib/api";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const presets = ref([]);
const loading = ref(true);
const loadError = ref("");
const selectedId = ref(null);
const options = reactive({});
const replayKey = ref(0);
const reduced = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const CATEGORY = { entrance: "Entrance", text: "Text", number: "Numbers", loop: "Loop", interaction: "Interaction", scroll: "Scroll" };

async function load() {
	loading.value = true;
	loadError.value = "";
	try {
		presets.value = await call("abenext_studio.api.components.list_presets");
		if (presets.value.length) select(presets.value[0].id);
	} catch (e) {
		loadError.value = e.message;
	} finally {
		loading.value = false;
	}
}
onMounted(load);

const selected = computed(() => presets.value.find((p) => p.id === selectedId.value) || null);

function select(id) {
	selectedId.value = id;
	const p = presets.value.find((x) => x.id === id);
	for (const k of Object.keys(options)) delete options[k];
	Object.assign(options, p ? p.defaults : {});
	replayKey.value++;
}

const fields = computed(() => {
	if (!selected.value) return [];
	return Object.entries(selected.value.options_schema.properties).map(([key, s]) => ({
		key,
		label: s.title || key,
		kind: s.enum ? "select" : s.type === "boolean" ? "toggle" : "number",
		options: (s.enum || []).map((v) => ({ value: v, label: v === s.default ? `${v} · default` : v })),
		min: s.minimum ?? null,
		max: s.maximum ?? null,
		step: s.type === "integer" ? 1 : 0.05,
		integer: s.type === "integer",
	}));
});

function fieldError(f) {
	if (f.kind !== "number") return null;
	const v = options[f.key];
	if (v === "" || v === null || Number.isNaN(Number(v))) return "Enter a number.";
	if (f.min !== null && Number(v) < f.min) return `Use at least ${f.min}.`;
	if (f.max !== null && Number(v) > f.max) return `Use at most ${f.max}.`;
	return null;
}
const valid = computed(() => fields.value.every((f) => !fieldError(f)));

function setOption(f, value) {
	options[f.key] = f.kind === "number" ? (value === "" ? "" : f.integer ? parseInt(value, 10) : parseFloat(value)) : value;
}

function demoUrl(p, withOptions) {
	if (!withOptions || !valid.value) return p.demo_url;
	return `${p.demo_url}?options=${encodeURIComponent(JSON.stringify(options))}`;
}
function replay() {
	replayKey.value++;
}
</script>

<template>
	<div>
		<header class="mo-head">
			<div>
				<p class="stu-eyebrow">Motion studio</p>
				<h1>Bring your website to life.</h1>
				<p class="mo-lead">Curated animation presets, previewed live. Pick one to tune its timing and replay the effect.</p>
			</div>
		</header>

		<div v-if="loadError" class="mo-error" role="alert">
			<StudioIcon name="CircleAlert" :size="18" />
			<div><b>We couldn't load the animation presets.</b><p>{{ loadError }}</p></div>
			<StudioButton size="sm" @click="load">Try again</StudioButton>
		</div>

		<div v-else class="mo-layout">
			<ul class="mo-grid" role="list" aria-label="Animation presets">
				<template v-if="loading">
					<li v-for="n in 4" :key="n"><span class="stu-skeleton" style="height: 230px; border-radius: 16px"></span></li>
				</template>
				<li v-for="p in presets" :key="p.id">
					<div class="mo-card" :class="{ 'is-selected': p.id === selectedId }" @click="select(p.id)">
						<span class="mo-stage">
							<iframe
								:key="`${p.id}-${p.id === selectedId ? replayKey : 0}`"
								:src="demoUrl(p, p.id === selectedId)"
								:title="`${p.name} preview`"
								loading="lazy"
								tabindex="-1"
							></iframe>
						</span>
						<button type="button" class="mo-card__name" :aria-pressed="p.id === selectedId ? 'true' : 'false'" @click.stop="select(p.id)">{{ p.name }}</button>
						<span class="mo-card__meta">{{ CATEGORY[p.category] || p.category }} · {{ p.targets.join(" or ") }}<template v-if="p.loops"> · loops</template></span>
					</div>
				</li>
			</ul>

			<StudioCard v-if="selected" class="mo-panel">
				<p class="mo-panel__eyebrow">Preset settings</p>
				<h2>{{ selected.name }}</h2>
				<p class="mo-panel__desc">{{ selected.description }}</p>
				<div class="mo-badges">
					<StudioBadge tone="info">v{{ selected.version }}</StudioBadge>
					<StudioBadge v-if="selected.loops" tone="warning">Loops · pause control added</StudioBadge>
					<StudioBadge tone="neutral">{{ selected.reduced_motion === "final-state" ? "Reduced motion: final state" : "Reduced motion: static" }}</StudioBadge>
				</div>
				<form class="mo-form" @submit.prevent="replay">
					<StudioField
						v-for="f in fields"
						:key="f.key"
						:label="f.label"
						:type="f.kind"
						:options="f.options"
						:min="f.min"
						:max="f.max"
						:step="f.step"
						:model-value="options[f.key]"
						:error="fieldError(f)"
						:hint="f.kind === 'number' && f.min !== null ? `${f.min} to ${f.max}` : null"
						@update:model-value="setOption(f, $event)"
					/>
					<StudioButton class="mo-replay" variant="primary" icon="Play" type="submit" :disabled="!valid">Replay animation</StudioButton>
				</form>
				<p class="mo-note"><StudioIcon name="Info" :size="16" />Presets are registered code, not editor-supplied JavaScript. Content stays visible if motion fails or scripts are blocked.</p>
				<p class="mo-small">
					<template v-if="reduced">Your device asks for reduced motion, so previews show the final state, exactly as visitors with this setting will see it.</template>
					<template v-else>Visitors who prefer reduced motion see the final state instead. Choosing motion for a section comes with the visual editor.</template>
				</p>
			</StudioCard>
		</div>
	</div>
</template>

<style scoped>
.mo-head h1 {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.mo-lead {
	margin-top: 8px;
	font-size: 16px;
	color: var(--stu-text-2);
}
.mo-layout {
	margin-top: 26px;
	display: grid;
	grid-template-columns: minmax(0, 1fr) 380px;
	gap: 20px;
	align-items: start;
}
.mo-grid {
	display: grid;
	grid-template-columns: repeat(2, minmax(0, 1fr));
	gap: 16px;
	list-style: none;
	margin: 0;
	padding: 0;
}
.mo-card {
	display: flex;
	flex-direction: column;
	width: 100%;
	padding: 12px 12px 16px;
	border: 1px solid var(--stu-border);
	border-radius: 16px;
	background: #fff;
	text-align: left;
	cursor: pointer;
	font: inherit;
	transition: border-color var(--stu-fast) ease, box-shadow var(--stu-fast) ease;
}
.mo-card:hover {
	border-color: var(--stu-border-strong, #cbd5e1);
}
.mo-card.is-selected {
	border-color: var(--stu-action);
	box-shadow: 0 0 0 1px var(--stu-action);
}
.mo-stage {
	display: block;
	height: 130px;
	border-radius: 10px;
	overflow: hidden;
	background: #f5f7fa;
}
.mo-stage iframe {
	width: 100%;
	height: 100%;
	border: 0;
	display: block;
	pointer-events: none;
}
.mo-card.is-selected .mo-stage iframe {
	pointer-events: auto;
}
.mo-card__name {
	align-self: flex-start;
	margin-top: 14px;
	padding: 0 2px;
	border: 0;
	background: none;
	cursor: pointer;
	text-align: left;
	font: 700 17px/1.2 var(--stu-font-ui);
	color: var(--stu-navy);
}
.mo-card__meta {
	margin-top: 4px;
	padding-inline: 2px;
	font-size: 13px;
	color: var(--stu-text-2);
}
.mo-panel {
	position: sticky;
	top: 88px;
}
.mo-panel__eyebrow {
	font: 700 11.5px/1 var(--stu-font-ui);
	letter-spacing: 0.14em;
	text-transform: uppercase;
	color: var(--stu-action);
}
.mo-panel h2 {
	margin-top: 10px;
	font-size: 24px;
	font-weight: 800;
	letter-spacing: -0.02em;
	color: var(--stu-navy);
}
.mo-panel__desc {
	margin-top: 6px;
	font-size: 14px;
	line-height: 1.5;
	color: var(--stu-text-2);
}
.mo-badges {
	display: flex;
	flex-wrap: wrap;
	gap: 6px;
	margin-top: 12px;
}
.mo-form {
	margin-top: 18px;
}
.mo-replay {
	margin-top: 18px;
	width: 100%;
}
.mo-note {
	margin-top: 16px;
	display: flex;
	gap: 8px;
	padding: 12px 14px;
	border: 1px solid var(--stu-border);
	border-radius: 10px;
	background: #f8fafc;
	font-size: 13px;
	line-height: 1.5;
	color: var(--stu-text-2);
}
.mo-note :deep(svg) {
	flex: none;
	margin-top: 2px;
	color: var(--stu-action);
}
.mo-small {
	margin-top: 12px;
	font-size: 12.5px;
	line-height: 1.5;
	color: var(--stu-text-2);
}
.mo-error {
	margin-top: 24px;
	display: flex;
	gap: 12px;
	align-items: flex-start;
	padding: 16px 18px;
	border-radius: 12px;
	background: var(--stu-error-bg);
	color: var(--stu-error);
}
.mo-error > div {
	flex: 1;
}
.mo-error p {
	color: var(--stu-navy);
	font-size: 13px;
	margin-top: 4px;
}
@media (max-width: 1100px) {
	.mo-layout {
		grid-template-columns: minmax(0, 1fr);
	}
	.mo-panel {
		position: static;
	}
}
@media (max-width: 560px) {
	.mo-grid {
		grid-template-columns: minmax(0, 1fr);
	}
}
</style>
