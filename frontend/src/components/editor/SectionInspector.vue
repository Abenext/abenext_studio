<script setup>
// Settings of the selected section, in tabs. Every control comes from the component's own description.
import { computed, nextTick, ref, watch } from "vue";
import { applyToSection } from "@/lib/ai";
import { call } from "@/lib/api";
import WriteHelp from "@/components/ai/WriteHelp.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";
import { pathText } from "@/lib/editor/sections";
import SchemaField from "./SchemaField.vue";

const props = defineProps({ ed: { type: Object, required: true }, design: Boolean, focusPath: { type: Array, default: null } });
const emit = defineEmits(["focused", "share"]);
const ed = props.ed;
const tab = ref("content");
const root = ref(null);

const s = computed(() => ed.selected.value);
const schema = computed(() => ed.schemaOf(s.value));
const id = computed(() => s.value && s.value.section_id);
const byRole = (role) => Object.entries((schema.value && schema.value.props_schema.properties) || {}).filter(([, n]) => (n["x-role"] || "content") === role);
const contentProps = computed(() => byRole("content"));
const designProps = computed(() => byRole("design"));
const styleProps = computed(() => Object.entries((schema.value && schema.value.style_schema && schema.value.style_schema.properties) || {}));
const targets = computed(() => Object.entries((schema.value && schema.value.animations) || {}));
const presets = computed(() => Object.fromEntries((ed.data.value.presets || []).map((p) => [p.id, p])));
const problems = computed(() => ed.problems.value[id.value] || []);
// problems that no control on the tabs shows
const general = computed(() => problems.value.filter((p) => ["props", "style", "animation", "responsive", "component"].includes(p.path)));
const countFor = (key) => problems.value.filter((p) => (key === "content" ? /^props/.test(p.path) : key === "style" ? /^style/.test(p.path) : key === "motion" ? /^animation/.test(p.path) : /^(variant|anchor|responsive)/.test(p.path))).length;
const tabs = computed(() => {
	const list = [{ key: "content", label: "Content" }];
	if (!props.design) return list;
	list.push({ key: "layout", label: "Layout" });
	if (styleProps.value.length) list.push({ key: "style", label: "Style" });
	if (targets.value.length) list.push({ key: "motion", label: "Motion" });
	return list;
});
watch(tabs, (list) => {
	if (!list.some((t) => t.key === tab.value)) tab.value = "content";
});
function tabKey(e) {
	const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
	if (!d) return;
	const i = tabs.value.findIndex((t) => t.key === tab.value);
	tab.value = tabs.value[(i + d + tabs.value.length) % tabs.value.length].key;
	nextTick(() => root.value.querySelector(`#ed-tab-${tab.value}`).focus());
}

const set = (path, value, opts) => ed.setValue(id.value, path, value, opts);
const area = computed(() => (ed.areaOf(s.value) || "").toLowerCase()); // "header", "footer" or nothing
const block = computed(() => ed.blocks[s.value.block] || null);
const shared = computed(() => ed.sharedFor(s.value));
const mobileVariants = computed(() => ((schema.value && schema.value.responsive.mobile_variants) || []).map((v) => ({ value: v, label: (schema.value.variants.find((x) => x.id === v) || {}).name || v })));
const hideable = computed(() => Object.entries((schema.value && schema.value.responsive.hideable) || {}));
const hiddenOnPhone = computed(() => (s.value.responsive && s.value.responsive.hide_on_mobile) || []);
function hideOnPhone(key, on) {
	const next = on ? [...hiddenOnPhone.value, key] : hiddenOnPhone.value.filter((k) => k !== key);
	set(["responsive", "hide_on_mobile"], next.length ? next : undefined, { joins: false });
}
const SHOWN_ON = [
	{ value: "All", label: "All screens" },
	{ value: "Desktop and tablet", label: "Desktop and tablet" },
	{ value: "Mobile only", label: "Phones only" },
];
const problemAt = (path) => (problems.value.find((p) => p.path === path) || {}).message || null;

const motionOf = (key, t) => (s.value.animation && s.value.animation[key]) || { preset: t.default };
const choices = (t) => t.allowed.map((a) => ({ value: a, label: a === "none" ? "No motion" : (presets.value[a] || {}).name || a }));
function setPreset(key, preset) {
	set(["animation", key], { preset }, { joins: false });
	ed.replay(id.value);
}

// texts from the AI: for the section as it is now, taken over as one step that Undo reverses
const askAi = (task, notes) =>
	call("abenext_studio.api.ai.suggest_section", { component: s.value.component, component_version: s.value.component_version, props: s.value.props, task, notes, page: ed.page.value.name }, { http: "POST" });
const takeOver = (texts) => ed.patchSection(id.value, (section) => applyToSection(section, texts));

// someone clicked words or a picture on the page: open its control
watch(
	() => props.focusPath,
	async (path) => {
		if (!path || !s.value) return;
		const node = schema.value && schema.value.props_schema.properties[path[1]];
		tab.value = node && node["x-role"] === "design" && props.design ? "layout" : "content";
		await nextTick();
		await nextTick();
		const holder = root.value && root.value.querySelector(`[data-ed-path="${pathText(path).replace(/"/g, "")}"]`);
		if (holder) {
			holder.scrollIntoView({ block: "center" });
			const el = holder.querySelector("input:not([type=hidden]), textarea, select, [contenteditable=true], button");
			el && el.focus({ preventScroll: true });
		}
		emit("focused");
	}
);
</script>

<template>
	<div ref="root" class="si">
		<p class="ed-eyebrow">Section settings</p>
		<template v-if="s">
			<h2>{{ ed.nameOf(s) }}</h2>
			<p class="si-sub"><span class="stu-mono">{{ s.component }}</span> · v{{ s.component_version }}<template v-if="s.hidden"> · hidden</template></p>

			<p v-if="!s.available || !schema" class="ed-note is-bad"><StudioIcon name="CircleAlert" :size="16" /><span>This component isn't installed. The section is kept, but the page can't be published until it's replaced or deleted.</span></p>
			<template v-else>
				<div v-if="area" class="ed-note si-shared">
					<StudioIcon :name="block ? 'Layers' : 'Info'" :size="16" />
					<div>
						<p v-if="block"><b>Shared {{ area }}.</b> A change here shows on {{ block.pages === 1 ? "the 1 page" : `all ${block.pages} pages` }} that use it.</p>
						<p v-else-if="shared">This page has its own {{ area }}. Other pages use the shared one.</p>
						<p v-else>Each page has its own {{ area }}, so a change here applies to this page only.</p>
						<div v-if="design" class="ed-row">
							<StudioButton v-if="block" size="sm" @click="ed.useOwn(id)">Make a separate {{ area }} for this page</StudioButton>
							<StudioButton v-else-if="shared" size="sm" @click="ed.useShared(id)">Use the shared {{ area }}</StudioButton>
							<StudioButton v-else size="sm" variant="primary" icon="Layers" @click="emit('share', id)">Use this {{ area }} on every page</StudioButton>
							<StudioButton size="sm" variant="ghost" icon="Menu" to="/menus">Edit menus</StudioButton>
						</div>
					</div>
				</div>
				<div v-if="tabs.length > 1" class="si-tabs" role="tablist" aria-label="Settings" @keydown="tabKey">
					<button v-for="t in tabs" :id="`ed-tab-${t.key}`" :key="t.key" type="button" role="tab" :aria-selected="tab === t.key ? 'true' : 'false'" :tabindex="tab === t.key ? 0 : -1" aria-controls="ed-tabpanel" @click="tab = t.key">
						{{ t.label }}<span v-if="countFor(t.key)" class="si-dot"><span class="stu-sr-only"> needs attention</span></span>
					</button>
				</div>
				<p v-for="p in general" :key="p.message" class="ed-note is-bad" role="alert"><StudioIcon name="CircleAlert" :size="16" /><span>{{ p.message }}</span></p>

				<!-- a new section gets new controls, so nothing typed for one lands in another -->
				<fieldset id="ed-tabpanel" :key="`${id}-${tab}`" class="si-body" :role="tabs.length > 1 ? 'tabpanel' : undefined" :aria-labelledby="tabs.length > 1 ? `ed-tab-${tab}` : undefined" :disabled="!ed.can.value.edit_content">
					<template v-if="tab === 'content'">
						<WriteHelp v-if="contentProps.length && ed.can.value.edit_content" :ask="askAi" :what="`“${ed.nameOf(s)}”`" undo="Undo brings the old texts back." @apply="takeOver" />
						<SchemaField v-for="[key, node] in contentProps" :key="key" :node="node" :name="key" :path="['props', key]" :defs="schema.props_schema.$defs || {}" :value="s.props[key]" :required="(schema.props_schema.required || []).includes(key)" />
						<p v-if="!contentProps.length" class="ed-hint">This section has no text or images of its own.</p>
					</template>

					<template v-else-if="tab === 'layout'">
						<fieldset v-if="schema.variants.length > 1" class="ed-group">
							<legend class="ed-label">Layout</legend>
							<div class="si-variants">
								<label v-for="v in schema.variants" :key="v.id" :class="{ 'is-on': v.id === s.variant }">
									<input type="radio" :name="`v-${id}`" :value="v.id" :checked="v.id === s.variant" @change="set(['variant'], v.id, { joins: false })" />{{ v.name }}
								</label>
							</div>
							<p v-if="problemAt('variant')" class="ed-error">{{ problemAt("variant") }}</p>
						</fieldset>
						<SchemaField v-for="[key, node] in designProps" :key="key" :node="node" :name="key" :path="['props', key]" :defs="schema.props_schema.$defs || {}" :value="s.props[key]" :required="(schema.props_schema.required || []).includes(key)" />
						<div><StudioField label="Shown on" type="select" :options="SHOWN_ON" :model-value="s.visibility || 'All'" @update:model-value="(v) => set(['visibility'], v, { joins: false })" /></div>
						<fieldset v-if="mobileVariants.length || hideable.length" class="ed-group ed-box">
							<legend class="ed-label"><StudioIcon name="Smartphone" :size="14" /> On phones</legend>
							<StudioField v-if="mobileVariants.length" label="Layout" type="select" :options="[{ value: '', label: 'Same as desktop' }, ...mobileVariants]" :model-value="(s.responsive && s.responsive.mobile_variant) || ''" @update:model-value="(v) => set(['responsive', 'mobile_variant'], v || undefined, { joins: false })" />
							<div v-if="hideable.length" class="si-checks">
								<span class="ed-label">Hide</span>
								<label v-for="[key, name] in hideable" :key="key"><input type="checkbox" :checked="hiddenOnPhone.includes(key)" @change="hideOnPhone(key, $event.target.checked)" />{{ name }}</label>
							</div>
						</fieldset>
						<div><StudioField label="Name in this list" :maxlength="120" :model-value="s.label || ''" hint="Only shown in Studio." @update:model-value="(v) => set(['label'], v)" /></div>
						<div><StudioField label="Link name" :maxlength="63" :model-value="s.anchor || ''" placeholder="services" :error="problemAt('anchor')" hint="Lets menus and buttons link straight to this section." @update:model-value="(v) => set(['anchor'], v.toLowerCase().replace(/\s+/g, '-') || null)" /></div>
					</template>

					<template v-else-if="tab === 'style'">
						<SchemaField v-for="[key, node] in styleProps" :key="key" :node="node" :name="key" :path="['style', key]" :defs="{}" :value="s.style[key]" />
						<p class="ed-hint">Colours, fonts and spacing come from the website's theme.</p>
					</template>

					<template v-else>
						<fieldset v-for="[key, t] in targets" :key="key" class="ed-group ed-box">
							<legend class="ed-label">{{ t.label }}</legend>
							<StudioField label="Animation" type="select" :options="choices(t)" :model-value="motionOf(key, t).preset" @update:model-value="(v) => setPreset(key, v)" />
							<template v-if="presets[motionOf(key, t).preset]">
								<SchemaField v-for="(node, opt) in presets[motionOf(key, t).preset].options_schema.properties" :key="opt" :node="node" :name="opt" :path="['animation', key, 'options', opt]" :defs="{}"
									:value="(motionOf(key, t).options || {})[opt]" :fallback="presets[motionOf(key, t).preset].defaults[opt]" />
							</template>
						</fieldset>
						<div><StudioButton size="sm" icon="Play" @click="ed.replay(id)">Play again</StudioButton></div>
						<p class="ed-hint">Visitors who prefer reduced motion see the finished state straight away.</p>
					</template>
				</fieldset>
			</template>
		</template>
		<p v-else class="si-none">Choose a section in the list, or click one on the page.</p>
	</div>
</template>

<style scoped>
.si { padding: 20px 18px 40px; }
h2 { margin-top: 6px; font-size: 21px; font-weight: 800; overflow-wrap: anywhere; }
.si-sub { margin: 4px 0 14px; color: var(--stu-text-2); font-size: 12.5px; }
.si-tabs { display: flex; gap: 18px; margin-bottom: 18px; border-bottom: 1px solid var(--stu-border); }
.si-tabs button { position: relative; padding: 8px 0 10px; border: 0; border-bottom: 2px solid transparent; margin-bottom: -1px; background: none; color: var(--stu-text-2); font-size: 13.5px; font-weight: 500; cursor: pointer; }
.si-tabs button[aria-selected="true"] { border-color: var(--stu-action); color: var(--stu-action); font-weight: 600; }
.si-dot { display: inline-block; width: 7px; height: 7px; margin-left: 5px; border-radius: 50%; background: var(--stu-error); vertical-align: 1px; }
.si-body { display: grid; gap: 18px; min-width: 0; margin: 0; padding: 0; border: 0; }
.si-shared p { margin-bottom: 8px; }
.si-variants { display: grid; gap: 6px; }
.si-variants label, .si-checks label { display: flex; align-items: center; gap: 9px; font-size: 13.5px; cursor: pointer; }
.si-variants label { padding: 9px 11px; border: 1px solid var(--stu-border); border-radius: 9px; }
.si-variants label.is-on { border-color: var(--stu-action); background: var(--stu-tint); font-weight: 600; }
.si-checks { display: grid; gap: 8px; }
input[type="radio"], input[type="checkbox"] { accent-color: var(--stu-action); width: 16px; height: 16px; margin: 0; }
.si-none { margin-top: 12px; color: var(--stu-text-2); }
</style>
