<script setup>
/* Editor for a collection List field: ordered items, each with the small set of fields the collection
   describes (text, longer text, a choice, an icon or a picture). Pictures are chosen by the parent's
   media picker through the "pick" event. */
import { computed } from "vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({
	modelValue: { type: Array, default: () => [] },
	label: { type: String, required: true },
	schema: { type: Object, required: true }, // { max_items, fields: [{fieldname, label, fieldtype, options, reqd}] }
	hint: { type: String, default: null },
	icons: { type: Array, default: () => [] },
	pictures: { type: Object, default: () => ({}) },
	disabled: { type: Boolean, default: false },
});
const emit = defineEmits(["update:modelValue", "pick"]);

const items = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const full = computed(() => items.value.length >= (props.schema.max_items || 12));
const itemName = computed(() => (props.schema.fields[0] ? props.schema.fields[0].label : "Item"));

function update(next) {
	emit("update:modelValue", next);
}
function blank() {
	return Object.fromEntries(props.schema.fields.map((f) => [f.fieldname, ""]));
}
function add() {
	if (!full.value) update([...items.value, blank()]);
}
function remove(i) {
	update(items.value.filter((_x, k) => k !== i));
}
function move(i, d) {
	const j = i + d;
	if (j < 0 || j >= items.value.length) return;
	const next = items.value.slice();
	[next[i], next[j]] = [next[j], next[i]];
	update(next);
}
function set(i, field, value) {
	const next = items.value.map((it, k) => (k === i ? { ...it, [field]: value } : it));
	update(next);
}
function pick(i, field) {
	emit("pick", (asset) => set(i, field, asset ? asset.name : ""));
}
function choices(f) {
	return [{ value: "", label: "None" }, ...(f.options || "").split("\n").filter(Boolean).map((o) => ({ value: o, label: o }))];
}
function iconChoices() {
	return [{ value: "", label: "Default" }, ...props.icons.map((n) => ({ value: n, label: n }))];
}
</script>

<template>
	<fieldset class="stu-list" :disabled="disabled">
		<legend class="stu-list__label">{{ label }}<span class="stu-list__count">{{ items.length }} of {{ schema.max_items || 12 }}</span></legend>
		<p v-if="hint" class="stu-list__hint">{{ hint }}</p>
		<ol v-if="items.length" class="stu-list__items">
			<li v-for="(it, i) in items" :key="i" class="stu-list__item">
				<div class="stu-list__head">
					<span class="stu-list__num">{{ itemName }} {{ i + 1 }}</span>
					<span class="stu-list__tools">
						<StudioButton size="sm" variant="ghost" :disabled="disabled || i === 0" :aria-label="`Move ${itemName.toLowerCase()} ${i + 1} up`" @click="move(i, -1)">Up</StudioButton>
						<StudioButton size="sm" variant="ghost" :disabled="disabled || i === items.length - 1" :aria-label="`Move ${itemName.toLowerCase()} ${i + 1} down`" @click="move(i, 1)">Down</StudioButton>
						<StudioButton size="sm" variant="ghost" icon="Trash2" :disabled="disabled" :aria-label="`Remove ${itemName.toLowerCase()} ${i + 1}`" @click="remove(i)">Remove</StudioButton>
					</span>
				</div>
				<div class="stu-list__fields">
					<template v-for="f in schema.fields" :key="f.fieldname">
						<div v-if="f.fieldtype === 'Image'" class="stu-list__pic">
							<span class="stu-list__thumb">
								<img v-if="it[f.fieldname] && pictures[it[f.fieldname]] && pictures[it[f.fieldname]].thumb" :src="pictures[it[f.fieldname]].thumb" alt="" />
								<StudioIcon v-else name="Image" :size="20" />
							</span>
							<span class="stu-list__pic-text">
								<b>{{ f.label }}<template v-if="f.reqd"> *</template></b>
								<small>{{ it[f.fieldname] ? (pictures[it[f.fieldname]] && pictures[it[f.fieldname]].title) || "Chosen" : "No picture" }}</small>
							</span>
							<StudioButton size="sm" icon="Image" :disabled="disabled" @click="pick(i, f.fieldname)">{{ it[f.fieldname] ? "Change" : "Choose" }}</StudioButton>
						</div>
						<StudioField v-else-if="f.fieldtype === 'Select'" :model-value="it[f.fieldname] || ''" :label="f.label" type="select" :options="choices(f)" :disabled="disabled" @update:model-value="(v) => set(i, f.fieldname, v)" />
						<StudioField v-else-if="f.fieldtype === 'Icon'" :model-value="it[f.fieldname] || ''" :label="f.label" type="select" :options="iconChoices()" :disabled="disabled" @update:model-value="(v) => set(i, f.fieldname, v)" />
						<StudioField v-else :model-value="it[f.fieldname] || ''" :label="f.label" :type="f.fieldtype === 'Small Text' ? 'textarea' : 'text'" :required="!!f.reqd"
							:maxlength="f.fieldtype === 'Small Text' ? 1000 : 200" :disabled="disabled" @update:model-value="(v) => set(i, f.fieldname, v)" />
					</template>
				</div>
			</li>
		</ol>
		<p v-else class="stu-list__empty">Nothing added yet.</p>
		<StudioButton v-if="!disabled" size="sm" icon="Plus" :disabled="full" @click="add">Add {{ itemName.toLowerCase() }}</StudioButton>
	</fieldset>
</template>

<style scoped>
.stu-list { display: grid; gap: 10px; min-width: 0; margin: 4px 0 8px; padding: 0; border: 0; }
.stu-list__label { display: flex; justify-content: space-between; width: 100%; padding: 0; font-size: 13px; font-weight: 600; color: var(--stu-navy); }
.stu-list__count { color: var(--stu-text-2); font-weight: 500; }
.stu-list__hint, .stu-list__empty { margin: 0; color: var(--stu-text-2); font-size: 13px; }
.stu-list__items { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.stu-list__item { display: grid; gap: 8px; padding: 12px; border: 1px solid var(--stu-border); border-radius: 10px; background: var(--stu-canvas); }
.stu-list__head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px; }
.stu-list__num { font-size: 12px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; color: var(--stu-text-2); }
.stu-list__tools { display: flex; gap: 4px; }
.stu-list__fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 0 12px; }
.stu-list__pic { display: flex; align-items: center; gap: 10px; grid-column: 1 / -1; padding: 4px 0 10px; }
.stu-list__thumb { display: grid; place-items: center; flex: none; width: 56px; height: 42px; overflow: hidden; border-radius: 6px; background: var(--stu-border); color: var(--stu-text-2); }
.stu-list__thumb img { width: 100%; height: 100%; object-fit: cover; }
.stu-list__pic-text { display: grid; flex: 1; min-width: 0; font-size: 13px; }
.stu-list__pic-text small { color: var(--stu-text-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
