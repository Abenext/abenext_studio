<script setup>
// Simple formatting only: the server keeps the same small set of tags and removes everything else.
import { onMounted, ref, watch } from "vue";
import StudioIcon from "@/components/StudioIcon.vue";
import StudioButton from "@/components/StudioButton.vue";

const props = defineProps({ modelValue: { type: String, default: "" }, label: { type: String, required: true }, id: { type: String, required: true }, error: { type: String, default: null }, hint: { type: String, default: null }, disabled: Boolean });
const emit = defineEmits(["update:modelValue"]);
const box = ref(null);
const linking = ref(false);
const address = ref("");
const linkError = ref("");
let range = null;
let own = null;

function show(html) {
	if (box.value && box.value.innerHTML !== html) box.value.innerHTML = html;
}
onMounted(() => {
	show(props.modelValue || "");
	document.execCommand("defaultParagraphSeparator", false, "p");
});
watch(
	() => props.modelValue,
	(v) => {
		// While someone types, only a change from outside (undo) replaces what they see.
		if (v !== own) show(v || "");
	}
);
function changed() {
	const text = box.value.textContent.trim();
	own = text ? box.value.innerHTML.replace(/<(\/?)div>/g, "<$1p>") : "";
	emit("update:modelValue", own);
}
function run(command, value = null) {
	box.value.focus();
	document.execCommand(command, false, value);
	changed();
}
function heading() {
	const now = String(document.queryCommandValue("formatBlock") || "").toLowerCase();
	run("formatBlock", now === "h3" ? "p" : "h3");
}
function startLink() {
	const sel = window.getSelection();
	if (!sel.rangeCount || !box.value.contains(sel.anchorNode) || sel.isCollapsed) {
		linkError.value = "Select the words to link first.";
		return;
	}
	range = sel.getRangeAt(0).cloneRange();
	const a = sel.anchorNode.parentElement.closest("a");
	address.value = a ? a.getAttribute("href") : "";
	linkError.value = "";
	linking.value = true;
}
function applyLink() {
	const url = address.value.trim();
	if (url && !/^(https?:\/\/|mailto:|tel:|\/)/i.test(url)) {
		linkError.value = "Start with https://, mailto:, tel: or / for a page here.";
		return;
	}
	const sel = window.getSelection();
	box.value.focus();
	sel.removeAllRanges();
	sel.addRange(range);
	run(url ? "createLink" : "unlink", url || null);
	linking.value = false;
	linkError.value = "";
}
function paste(e) {
	e.preventDefault();
	document.execCommand("insertText", false, (e.clipboardData || window.clipboardData).getData("text/plain"));
}
const TOOLS = [
	{ icon: "Bold", label: "Bold", go: () => run("bold") },
	{ icon: "Italic", label: "Italic", go: () => run("italic") },
	{ icon: "Heading", label: "Heading", go: heading },
	{ icon: "List", label: "Bulleted list", go: () => run("insertUnorderedList") },
	{ icon: "ListOrdered", label: "Numbered list", go: () => run("insertOrderedList") },
	{ icon: "Link", label: "Link", go: startLink },
];
</script>

<template>
	<div>
		<span :id="`${id}-l`" class="ed-label">{{ label }}</span>
		<div class="ed-rich" :class="{ 'has-error': error }">
			<div class="ed-rich__tools" role="toolbar" :aria-label="`Formatting for ${label}`">
				<button v-for="t in TOOLS" :key="t.icon" type="button" :title="t.label" :aria-label="t.label" :disabled="disabled" @mousedown.prevent @click="t.go"><StudioIcon :name="t.icon" :size="16" /></button>
			</div>
			<div v-if="linking" class="ed-rich__link">
				<input v-model="address" class="ed-input" type="text" aria-label="Link address" placeholder="https://" @keydown.enter.prevent="applyLink" @keydown.esc.stop="linking = false" />
				<StudioButton size="sm" @click="applyLink">{{ address.trim() ? "Link" : "Remove link" }}</StudioButton>
			</div>
			<div :id="id" ref="box" class="ed-rich__box" dir="auto" role="textbox" aria-multiline="true" :aria-labelledby="`${id}-l`" :aria-invalid="error ? 'true' : undefined" :contenteditable="disabled ? 'false' : 'true'" @input="changed" @paste="paste"></div>
		</div>
		<p v-if="linkError" class="ed-error" role="alert">{{ linkError }}</p>
		<p v-if="hint" class="ed-hint">{{ hint }}</p>
		<p v-if="error" class="ed-error" role="alert">{{ error }}</p>
	</div>
</template>

<style scoped>
.ed-rich { border: 1px solid var(--stu-border-strong); border-radius: var(--stu-radius-control); overflow: hidden; }
.ed-rich:focus-within { border-color: var(--stu-brand); box-shadow: 0 0 0 3px rgba(242, 17, 92, 0.16); }
.ed-rich.has-error { border-color: var(--stu-error); }
.ed-rich__tools { display: flex; gap: 2px; padding: 4px; border-bottom: 1px solid var(--stu-border); background: var(--stu-frost); }
.ed-rich__tools button { display: grid; place-items: center; width: 32px; height: 30px; border: 0; border-radius: 6px; background: none; color: var(--stu-navy); cursor: pointer; }
.ed-rich__tools button:hover { background: #fff; }
.ed-rich__link { display: flex; gap: 6px; padding: 6px; border-bottom: 1px solid var(--stu-border); }
.ed-rich__box { min-height: 130px; max-height: 340px; overflow-y: auto; padding: 10px 12px; font-size: 14px; line-height: 1.55; outline: none; overflow-wrap: anywhere; }
.ed-rich__box :deep(p) { margin: 0 0 8px; }
.ed-rich__box :deep(h2), .ed-rich__box :deep(h3), .ed-rich__box :deep(h4) { margin: 10px 0 6px; font-size: 16px; }
.ed-rich__box :deep(ul), .ed-rich__box :deep(ol) { margin: 0 0 8px; padding-left: 20px; }
</style>
