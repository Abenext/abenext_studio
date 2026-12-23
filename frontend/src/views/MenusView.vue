<script setup>
// The header and footer menus: items with one level of sub-items.
import { computed, onBeforeUnmount, onMounted, provide, reactive, ref } from "vue";
import { onBeforeRouteLeave, useRouter } from "vue-router";
import { call } from "@/lib/api";
import { boot, can } from "@/lib/boot";
import { act, blankItem, find, problems as check, toItems, toTree } from "@/lib/menuTree";
import "@/styles/editor.css";
import IconField from "@/components/editor/IconField.vue";
import PresenceNote from "@/components/PresenceNote.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioEmptyState from "@/components/StudioEmptyState.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const canDesign = computed(() => can("design"));
const loading = ref(true);
const error = ref("");
const menus = ref([]);
const choices = ref({ pages: [], icons: {} });
const current = ref(null); // menu name
const tree = ref([]);
const selected = ref(null);
const before = ref("");
const state = reactive({ saving: false, error: "", conflict: null, saved: "", tried: false });
provide("pageEditor", { icons: computed(() => choices.value.icons) });

const menu = computed(() => menus.value.find((m) => m.name === current.value) || null);
const item = computed(() => find(tree.value, selected.value));
const now = computed(() => JSON.stringify(toItems(tree.value)));
const dirty = computed(() => now.value !== before.value);
const faults = computed(() => check(tree.value));
const pageOptions = computed(() => [{ value: "", label: "Choose a page" }, ...choices.value.pages.map((p) => ({ value: p.name, label: `${p.title} (${p.route})${p.status === "Included" ? "" : ", not in website"}` }))]);
const anchors = computed(() => {
	const p = item.value && choices.value.pages.find((x) => x.name === item.value.page);
	const list = p ? p.anchors.slice() : [];
	if (item.value && item.value.anchor && !list.includes(item.value.anchor)) list.push(item.value.anchor);
	return [{ value: "", label: "Top of the page" }, ...list.map((a) => ({ value: a, label: `#${a}` }))];
});
const KINDS = [
	{ value: "Page", label: "A page of this website" },
	{ value: "External URL", label: "Web address, email or phone" },
	{ value: "Anchor", label: "A section of the page being viewed" },
	{ value: "Heading", label: "Nothing: it only names a group" },
];
const HELP = { Header: "Shown at the top of every page. Sub-items open in a panel under their item.", Footer: "Shown at the bottom of every page. Items with sub-items become columns.", Other: "" };

function open(m) {
	current.value = m.name;
	tree.value = toTree(m.items);
	before.value = JSON.stringify(toItems(tree.value));
	selected.value = null;
	Object.assign(state, { error: "", conflict: null, saved: "", tried: false });
}
async function load(keepMenu = null) {
	loading.value = true;
	error.value = "";
	try {
		[menus.value, choices.value] = await Promise.all([call("abenext_studio.api.menus.list_menus"), call("abenext_studio.api.menus.menu_choices")]);
		menus.value.sort((a, b) => ["Header", "Footer", "Other"].indexOf(a.location) - ["Header", "Footer", "Other"].indexOf(b.location));
		const m = menus.value.find((x) => x.name === keepMenu) || menus.value[0];
		if (m) open(m);
	} catch (e) {
		error.value = e.message;
	} finally {
		loading.value = false;
	}
}
const switching = ref(null);
function choose(m) {
	if (m.name === current.value) return;
	if (dirty.value) switching.value = { menu: m };
	else open(m);
}

function linkText(n) {
	if (n.link_type === "Heading") return "Group name";
	if (n.link_type === "External URL") return n.url || "No address yet";
	if (n.link_type === "Anchor") return n.anchor ? `#${n.anchor}` : "No section yet";
	const p = choices.value.pages.find((x) => x.name === n.page);
	return p ? p.route + (n.anchor ? `#${n.anchor}` : "") : "No page yet";
}
function set(field, value) {
	if (!item.value) return;
	item.value[field] = value;
	if (field === "page") item.value.anchor = null;
	if (field === "link_type") Object.assign(item.value, { page: null, anchor: null, url: null });
}
function add(parent = null) {
	const n = blankItem();
	if (parent) find(tree.value, parent).children.push(n);
	else tree.value.push(n);
	selected.value = n.key;
}
function move(k, what) {
	tree.value = act(tree.value, k, what);
	if (what === "remove" && !find(tree.value, selected.value)) selected.value = null;
}
const removing = ref(null);
function remove(n) {
	if (n.children.length) removing.value = n;
	else move(n.key, "remove");
}
function onKey(e, n) {
	const what = { ArrowUp: "up", ArrowDown: "down", ArrowRight: "in", ArrowLeft: "out" }[e.key];
	if (!e.altKey || !what || !canDesign.value) return;
	e.preventDefault();
	move(n.key, what);
	requestAnimationFrame(() => document.querySelector(`[data-key="${n.key}"]`)?.focus());
}

async function save() {
	state.tried = true;
	state.saved = "";
	const first = Object.keys(faults.value)[0];
	if (first) {
		selected.value = first;
		state.error = "Some items need attention.";
		return false;
	}
	Object.assign(state, { saving: true, error: "" });
	try {
		const m = await call("abenext_studio.api.menus.save_menu", { name: menu.value.name, base_rev: menu.value.draft_rev, items: toItems(tree.value) }, { http: "POST" });
		menus.value = menus.value.map((x) => (x.name === m.name ? m : x));
		const at = item.value && item.value.item_id;
		open(m);
		const same = tree.value.flatMap((n) => [n, ...n.children]).find((n) => n.item_id === at);
		selected.value = same ? same.key : null;
		state.saved = "Saved. The live website shows it after you publish.";
		return true;
	} catch (e) {
		if (e.type === "conflict") state.conflict = e.conflict || {};
		state.error = e.message;
		return false;
	} finally {
		state.saving = false;
	}
}
const leaving = ref(null);
onBeforeRouteLeave((to) => {
	if (!dirty.value || leaving.value) return true;
	switching.value = { to: to.fullPath };
	return false;
});
const router = useRouter();
async function finishSwitch(keep) {
	const s = switching.value;
	if (keep && !(await save())) {
		switching.value = null;
		return;
	}
	switching.value = null;
	if (s.menu) open(menus.value.find((m) => m.name === s.menu.name));
	else {
		leaving.value = true;
		router.push(s.to);
	}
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
onBeforeUnmount(() => window.removeEventListener("beforeunload", beforeUnload));
</script>

<template>
	<div class="mn">
		<header class="mn-head">
			<div>
				<h1>Menus</h1>
				<p>The links at the top and bottom of your website.</p>
			</div>
			<div v-if="menu && canDesign" class="mn-save">
				<span class="mn-state" role="status">{{ state.saving ? "Saving…" : dirty ? "Unsaved changes" : state.saved }}</span>
				<StudioButton variant="primary" :disabled="!dirty || state.saving" @click="save">Save menu</StudioButton>
			</div>
		</header>

		<StudioCard v-if="!boot.website.exists"><StudioEmptyState icon="Menu" title="No website yet">Create a website from a template first.<template #actions><StudioButton to="/templates" variant="primary">Explore templates</StudioButton></template></StudioEmptyState></StudioCard>
		<StudioCard v-else-if="error"><StudioEmptyState icon="CircleAlert" title="The menus couldn't be loaded">{{ error }}<template #actions><StudioButton @click="load()">Try again</StudioButton></template></StudioEmptyState></StudioCard>
		<span v-else-if="loading" class="stu-skeleton mn-wait" aria-busy="true"></span>
		<template v-else-if="menu">
			<div class="mn-tabs" role="group" aria-label="Menu">
				<button v-for="m in menus" :key="m.name" type="button" :aria-pressed="m.name === current ? 'true' : 'false'" @click="choose(m)">{{ m.location === "Other" ? m.menu_name : m.location }}</button>
			</div>
			<p v-if="!canDesign" class="ed-note"><StudioIcon name="Lock" :size="16" /><span>Changing menus needs the Website Designer role.</span></p>
			<PresenceNote :place="`menu:${menu.name}`" what="this menu" :rev="menu.draft_rev" :busy="state.saving" :dirty="dirty" @reload="load(current)" />
			<p v-if="state.error" class="ed-note is-bad" role="alert"><StudioIcon name="CircleAlert" :size="16" /><span>{{ state.error }} <button v-if="state.conflict" type="button" class="mn-link" @click="load(current)">Open the newer version</button></span></p>

			<div class="mn-grid">
				<StudioCard :title="menu.menu_name" :subtitle="HELP[menu.location]">
					<div class="mn-pad">
						<ul v-if="tree.length" class="mn-list">
							<li v-for="(n, i) in tree" :key="n.key">
								<div class="mn-row" :class="{ 'is-on': n.key === selected }">
									<button type="button" class="mn-item" :data-key="n.key" :aria-current="n.key === selected ? 'true' : undefined" @click="selected = n.key" @keydown="onKey($event, n)">
										<b>{{ n.label || "New item" }}</b><small>{{ linkText(n) }}</small>
									</button>
									<StudioIcon v-if="state.tried && faults[n.key]" name="CircleAlert" :size="16" class="mn-bad" />
									<span v-if="canDesign" class="mn-tools">
										<button type="button" class="ed-tool" :disabled="i === 0" :aria-label="`Move ${n.label} up`" title="Move up (Alt + ↑)" @click="move(n.key, 'up')"><StudioIcon name="ArrowUp" :size="16" /></button>
										<button type="button" class="ed-tool" :disabled="i === tree.length - 1" :aria-label="`Move ${n.label} down`" title="Move down (Alt + ↓)" @click="move(n.key, 'down')"><StudioIcon name="ArrowDown" :size="16" /></button>
										<button type="button" class="ed-tool" :disabled="i === 0 || n.children.length > 0" :aria-label="`Put ${n.label} under the item above`" title="Put under the item above (Alt + →)" @click="move(n.key, 'in')"><StudioIcon name="ArrowRight" :size="16" /></button>
										<button type="button" class="ed-tool" :aria-label="`Add an item under ${n.label}`" title="Add a sub-item" @click="add(n.key)"><StudioIcon name="Plus" :size="16" /></button>
										<button type="button" class="ed-tool" :aria-label="`Remove ${n.label}`" title="Remove" @click="remove(n)"><StudioIcon name="Trash2" :size="16" /></button>
									</span>
								</div>
								<ul v-if="n.children.length" class="mn-sub">
									<li v-for="(c, j) in n.children" :key="c.key">
										<div class="mn-row" :class="{ 'is-on': c.key === selected }">
											<button type="button" class="mn-item" :data-key="c.key" :aria-current="c.key === selected ? 'true' : undefined" @click="selected = c.key" @keydown="onKey($event, c)">
												<b>{{ c.label || "New item" }}</b><small>{{ linkText(c) }}</small>
											</button>
											<StudioIcon v-if="state.tried && faults[c.key]" name="CircleAlert" :size="16" class="mn-bad" />
											<span v-if="canDesign" class="mn-tools">
												<button type="button" class="ed-tool" :disabled="j === 0" :aria-label="`Move ${c.label} up`" title="Move up (Alt + ↑)" @click="move(c.key, 'up')"><StudioIcon name="ArrowUp" :size="16" /></button>
												<button type="button" class="ed-tool" :disabled="j === n.children.length - 1" :aria-label="`Move ${c.label} down`" title="Move down (Alt + ↓)" @click="move(c.key, 'down')"><StudioIcon name="ArrowDown" :size="16" /></button>
												<button type="button" class="ed-tool" :aria-label="`Move ${c.label} to the main level`" title="Move to the main level (Alt + ←)" @click="move(c.key, 'out')"><StudioIcon name="ArrowLeft" :size="16" /></button>
												<button type="button" class="ed-tool" :aria-label="`Remove ${c.label}`" title="Remove" @click="remove(c)"><StudioIcon name="Trash2" :size="16" /></button>
											</span>
										</div>
									</li>
								</ul>
							</li>
						</ul>
						<p v-else class="ed-hint">This menu is empty.</p>
						<StudioButton v-if="canDesign" icon="Plus" @click="add()">Add item</StudioButton>
					</div>
				</StudioCard>

				<StudioCard :title="item ? 'Item' : 'Item settings'">
					<fieldset v-if="item" :key="item.key" class="mn-pad mn-form" :disabled="!canDesign">
						<p v-if="state.tried && faults[item.key]" class="ed-error" role="alert">{{ faults[item.key] }}</p>
						<div><StudioField label="Name" required :maxlength="140" :model-value="item.label || ''" @update:model-value="(v) => set('label', v)" /></div>
						<div><StudioField label="Opens" type="select" :options="KINDS" :model-value="item.link_type" @update:model-value="(v) => set('link_type', v)" /></div>
						<template v-if="item.link_type === 'Page'">
							<div><StudioField label="Page" type="select" :options="pageOptions" :model-value="item.page || ''" @update:model-value="(v) => set('page', v || null)" /></div>
							<div v-if="anchors.length > 1"><StudioField label="Section" type="select" :options="anchors" :model-value="item.anchor || ''" @update:model-value="(v) => set('anchor', v || null)" /></div>
						</template>
						<div v-else-if="item.link_type === 'External URL'"><StudioField label="Address" placeholder="https://, mailto:, tel: or /path" :model-value="item.url || ''" @update:model-value="(v) => set('url', v.trim())" /></div>
						<div v-else-if="item.link_type === 'Anchor'"><StudioField label="Link name of the section" placeholder="services" :model-value="item.anchor || ''" @update:model-value="(v) => set('anchor', v.trim().toLowerCase().replace(/^#/, ''))" /></div>
						<div v-if="['Page', 'External URL'].includes(item.link_type)"><StudioField label="Open in a new tab" type="toggle" :model-value="!!item.opens_new_tab" @update:model-value="(v) => set('opens_new_tab', v ? 1 : 0)" /></div>
						<div><StudioField label="Short description" :maxlength="140" hint="Shown under the name in header menus that open a panel." :model-value="item.description || ''" @update:model-value="(v) => set('description', v)" /></div>
						<IconField :id="`mn-icon-${item.key}`" label="Icon" :model-value="item.icon || ''" @update:model-value="(v) => set('icon', v || null)" />
						<div><StudioField label="Badge" :maxlength="20" placeholder="New" :model-value="item.badge_text || ''" @update:model-value="(v) => set('badge_text', v)" /></div>
					</fieldset>
					<p v-else class="mn-pad ed-hint">Choose an item in the list to change it.</p>
				</StudioCard>
			</div>
		</template>

		<StudioDialog :open="!!removing" title="Remove this item and its sub-items?" width="440px" @close="removing = null">
			<p v-if="removing">“{{ removing.label }}” has {{ removing.children.length }} sub-item{{ removing.children.length === 1 ? "" : "s" }}, which are removed with it. The pages themselves stay.</p>
			<template #footer>
				<StudioButton @click="removing = null">Keep them</StudioButton>
				<StudioButton variant="primary" icon="Trash2" @click="move(removing.key, 'remove'), (removing = null)">Remove</StudioButton>
			</template>
		</StudioDialog>
		<StudioDialog :open="!!switching" title="Save your changes to this menu?" width="440px" @close="switching = null">
			<p>You changed this menu and haven't saved it.</p>
			<template #footer>
				<StudioButton @click="finishSwitch(false)">Don't save</StudioButton>
				<StudioButton variant="primary" @click="finishSwitch(true)">Save menu</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.mn-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; position: sticky; top: var(--stu-header-height); z-index: 5; margin: -12px 0 12px; padding: 12px 0; background: var(--stu-frost); }
h1 { font-size: var(--stu-title-page); font-weight: 800; }
.mn-head p { margin-top: 6px; color: var(--stu-text-2); }
.mn-save { display: flex; align-items: center; gap: 12px; }
.mn-state { font-size: 13px; color: var(--stu-text-2); }
.mn-wait { display: block; height: 320px; border-radius: 14px; }
.mn-tabs { display: inline-flex; margin-bottom: 16px; padding: 3px; border-radius: 10px; background: var(--stu-info-bg); }
.mn-tabs button { height: 34px; padding: 0 18px; border: 0; border-radius: 8px; background: none; color: var(--stu-text-2); font-weight: 500; cursor: pointer; }
.mn-tabs button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); font-weight: 600; box-shadow: var(--stu-shadow-sm); }
.mn-grid { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(300px, 1fr); gap: 20px; align-items: start; }
.mn-pad { min-width: 0; }
.mn-form { display: grid; gap: 16px; margin: 0; padding: 0; border: 0; }
.mn-grid > :last-child { position: sticky; top: calc(var(--stu-header-height) + 104px); max-height: calc(100vh - var(--stu-header-height) - 124px); overflow-y: auto; }
.mn-list, .mn-sub { display: grid; gap: 4px; margin: 0; padding: 0; list-style: none; }
.mn-list { margin-bottom: 16px; }
.mn-sub { margin: 4px 0 6px 26px; padding-left: 10px; border-left: 2px solid var(--stu-border); }
.mn-row { display: flex; align-items: center; gap: 6px; border: 1px solid var(--stu-border); border-radius: 10px; background: #fff; }
.mn-row.is-on { border-color: var(--stu-action); background: var(--stu-tint); }
.mn-item { display: grid; flex: 1; min-width: 0; padding: 8px 12px; border: 0; background: none; text-align: left; cursor: pointer; }
.mn-item b { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
.mn-item small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--stu-text-2); }
.mn-tools { display: flex; padding-right: 4px; }
.mn-tools .ed-tool { width: 30px; }
.mn-bad { flex: none; color: var(--stu-error); }
.mn-link { padding: 0; border: 0; background: none; color: inherit; font-weight: 600; text-decoration: underline; cursor: pointer; }
@media (max-width: 1000px) {
	.mn-grid { grid-template-columns: minmax(0, 1fr); }
	.mn-grid > :last-child { position: static; max-height: none; }
}
@media (max-width: 560px) {
	.mn-row { flex-wrap: wrap; }
	.mn-item { flex-basis: 100%; }
	.mn-tools { width: 100%; justify-content: flex-end; }
	.mn-sub { margin-left: 8px; }
}
</style>
