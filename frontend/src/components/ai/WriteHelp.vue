<script setup>
// "Write with AI": ask, compare, tick, take over. Nothing changes until the person takes it over, and then only the draft.
import { computed, reactive } from "vue";
import { readable, taskOptions, useAi, withTicks } from "@/lib/ai";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({
	ask: { type: Function, required: true }, // (task, notes) => the server's suggestions
	what: { type: String, required: true }, // "this section"
	undo: { type: String, default: "You still save it yourself." },
	disabled: Boolean,
});
const emit = defineEmits(["apply"]);
const ai = useAi();
const d = reactive({ open: false, task: "write", notes: "", busy: false, error: "", result: null });
let turn = 0;

function start() {
	Object.assign(d, { open: true, busy: false, error: "", result: null });
}
function close() {
	turn++; // an answer that is still on its way is ignored
	d.open = false;
}
async function send() {
	const mine = ++turn;
	Object.assign(d, { busy: true, error: "" });
	try {
		const r = await props.ask(d.task, d.notes);
		if (mine === turn) d.result = { ...r, texts: withTicks(r.texts) };
	} catch (e) {
		if (mine === turn) d.error = e.message;
	} finally {
		if (mine === turn) d.busy = false;
	}
}
const chosen = computed(() => (d.result ? d.result.texts.filter((t) => t.take) : []));
function apply() {
	emit("apply", chosen.value.map(({ key, before, after }) => ({ key, before, after })));
	close();
}
</script>

<template>
	<div v-if="ai && ai.ready" class="wh">
		<StudioButton size="sm" icon="WandSparkles" :disabled="disabled" @click="start">Write with AI</StudioButton>
		<StudioDialog :open="d.open" title="Write with AI" :subtitle="`For ${what}`" width="720px" @close="close">
			<form v-if="!d.result" class="wh-form" @submit.prevent="send">
				<StudioField v-model="d.task" label="What should it do?" type="select" :options="taskOptions(ai.language)" />
				<StudioField v-model="d.notes" type="textarea" :maxlength="2000" :label="d.task === 'write' ? 'Your notes' : 'Anything to keep in mind? (optional)'" :hint="d.task === 'write' ? 'What visitors should know, in your own words. Numbers, prices and names must come from you.' : null" />
				<p class="wh-small">These texts, your notes and the description of your business are sent to {{ ai.provider }}. Leave out personal and secret details.</p>
				<button type="submit" hidden></button>
			</form>
			<div v-else class="wh-result">
				<p v-if="!d.result.texts.length">The AI has no better suggestion.</p>
				<p v-else class="wh-small">Read each text before you take it over. The AI can be wrong.</p>
				<ul v-if="d.result.texts.length" class="wh-list">
					<li v-for="(t, i) in d.result.texts" :key="i" :class="{ 'is-on': t.take }">
						<label><input v-model="t.take" type="checkbox" :disabled="t.too_long" /><b>{{ t.label }}</b></label>
						<p v-if="t.before" class="wh-before" dir="auto"><span class="stu-sr-only">Now: </span>{{ readable(t.before, t.rich) }}</p>
						<p class="wh-after" dir="auto"><span class="stu-sr-only">Suggestion: </span>{{ readable(t.after, t.rich) }}</p>
						<p v-if="t.too_long" class="wh-check"><StudioIcon name="TriangleAlert" :size="15" />Too long: {{ t.after.length }} characters, and {{ t.limit }} fit here.</p>
						<p v-if="t.doubts.length" class="wh-check"><StudioIcon name="TriangleAlert" :size="15" /><span>You didn't write this, so check it: <b>{{ t.doubts.join(", ") }}</b></span></p>
					</li>
				</ul>
				<div v-if="d.result.missing.length" class="wh-missing">
					<b>It would be better with:</b>
					<ul><li v-for="m in d.result.missing" :key="m" dir="auto">{{ m }}</li></ul>
				</div>
			</div>
			<p v-if="d.error" class="wh-error" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ d.error }}</p>
			<p class="stu-sr-only" role="status">{{ d.busy ? "Writing" : d.result ? `${d.result.texts.length} suggestions` : "" }}</p>
			<template #footer>
				<template v-if="d.result">
					<span class="wh-small wh-left">{{ undo }}</span>
					<StudioButton @click="d.result = null">Back</StudioButton>
					<StudioButton v-if="d.result.texts.length" variant="primary" :disabled="!chosen.length" @click="apply">{{ chosen.length === 1 ? "Take over 1 text" : `Take over ${chosen.length} texts` }}</StudioButton>
				</template>
				<template v-else>
					<StudioButton @click="close">Cancel</StudioButton>
					<StudioButton variant="primary" :disabled="d.busy" @click="send">{{ d.busy ? "Writing…" : "Suggest texts" }}</StudioButton>
				</template>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.wh-form, .wh-result { display: grid; gap: 16px; }
.wh-small { color: var(--stu-text-2); font-size: 13px; }
.wh-left { margin-right: auto; }
.wh-list { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.wh-list > li { padding: 12px 14px; border: 1px solid var(--stu-border); border-radius: 10px; }
.wh-list > li.is-on { border-color: var(--stu-action); }
.wh-list label { display: flex; align-items: center; gap: 9px; cursor: pointer; }
input[type="checkbox"] { flex: none; width: 17px; height: 17px; margin: 0; accent-color: var(--stu-action); }
.wh-before, .wh-after { margin-top: 8px; white-space: pre-line; overflow-wrap: anywhere; }
.wh-before { color: var(--stu-text-2); font-size: 13.5px; text-decoration: line-through; text-decoration-color: var(--stu-border); }
.wh-check { display: flex; gap: 7px; margin-top: 9px; color: var(--stu-warning); font-size: 13.5px; overflow-wrap: anywhere; }
.wh-check :deep(svg) { flex: none; margin-top: 2px; }
.wh-missing { padding: 12px 14px; border-radius: 10px; background: var(--stu-info-bg); font-size: 13.5px; }
.wh-missing ul { margin: 6px 0 0; padding-inline-start: 18px; }
.wh-error { display: flex; gap: 8px; margin-top: 14px; padding: 10px 14px; border-radius: 9px; background: var(--stu-error-bg); color: var(--stu-error); font-size: 14px; }
.wh-error :deep(svg) { flex: none; margin-top: 2px; }
</style>
