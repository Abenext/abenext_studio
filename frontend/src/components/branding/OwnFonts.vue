<script setup>
// The business's own font files: add, see and remove. They're saved at once, apart from the rest of Branding.
import { reactive, ref } from "vue";
import { call } from "@/lib/api";
import { fileSize } from "@/lib/format";
import { weightName } from "@/lib/branding";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioIcon from "@/components/StudioIcon.vue";

defineProps({ fonts: { type: Array, required: true }, disabled: Boolean });
const emit = defineEmits(["changed"]);
const input = ref(null);
const add = reactive({ open: false, files: [], sure: false, busy: false, error: "", failed: [] });
const del = reactive({ font: null, busy: false, error: "" });
const done = ref("");
const alone = (f) => f.files.length === 1 && !f.files[0].weight.includes(" ");

function start() {
	Object.assign(add, { open: true, files: [], sure: false, error: "", failed: [] });
	done.value = "";
}
function choose(e) {
	add.files = Array.from(e.target.files || []);
	add.error = "";
	add.failed = [];
}
async function send() {
	Object.assign(add, { busy: true, error: "", failed: [] });
	try {
		const body = new FormData();
		for (const f of add.files) body.append("file", f, f.name);
		body.append("confirmed", add.sure ? "1" : "0");
		const r = await call("abenext_studio.api.branding.upload_fonts", body, { http: "POST" });
		emit("changed", r);
		add.failed = r.failed;
		const names = r.own_fonts.filter((f) => r.added.includes(f.id)).map((f) => f.name);
		if (names.length) done.value = `${names.join(" and ")} added. Choose ${names.length === 1 ? "it" : "them"} under Fonts above.`;
		if (!r.failed.length) add.open = false;
	} catch (e) {
		add.error = e.message;
	} finally {
		add.busy = false;
	}
}
async function remove() {
	Object.assign(del, { busy: true, error: "" });
	try {
		emit("changed", await call("abenext_studio.api.branding.delete_font", { name: del.font.id }, { http: "POST" }));
		done.value = `${del.font.name} removed.`;
		del.font = null;
	} catch (e) {
		del.error = e.message;
	} finally {
		del.busy = false;
	}
}
</script>

<template>
	<StudioCard title="Your own fonts" subtitle="For a brand font that isn't in the list.">
		<ul v-if="fonts.length" class="of-list">
			<li v-for="f in fonts" :key="f.id">
				<div>
					<p class="of-name" :style="{ fontFamily: `'${f.name}'` }">{{ f.name }}<span v-if="f.arabic" lang="ar" dir="rtl"> أهلًا وسهلًا</span></p>
					<p class="of-files">{{ f.files.map((x) => weightName(x.weight, x.style)).join(", ") }} · {{ fileSize(f.files.reduce((n, x) => n + x.bytes, 0)) }}</p>
					<p v-if="alone(f)" class="ed-hint">Only one weight, so browsers make bold text themselves. Add the bold file for better letters.</p>
				</div>
				<StudioButton v-if="!disabled" size="sm" variant="ghost" :disabled="f.in_use" :aria-label="`Remove ${f.name}`" @click="Object.assign(del, { font: f, error: '' })">{{ f.in_use ? "In use" : "Remove" }}</StudioButton>
			</li>
		</ul>
		<StudioButton icon="Upload" :disabled="disabled" @click="start">Add a font</StudioButton>
		<p class="of-done" role="status">{{ done }}</p>

		<StudioDialog :open="add.open" title="Add a font" width="500px" @close="add.open = false">
			<div class="of-form">
				<p>Choose the font's files, such as regular and bold. WOFF2, WOFF, TTF and OTF work, up to 5 MB each.</p>
				<input ref="input" type="file" class="stu-sr-only" accept=".woff2,.woff,.ttf,.otf" multiple tabindex="-1" aria-hidden="true" @change="choose" />
				<StudioButton @click="input.click()">{{ add.files.length ? "Choose other files" : "Choose files" }}</StudioButton>
				<ul v-if="add.files.length" class="of-chosen"><li v-for="f in add.files" :key="f.name">{{ f.name }} <span>{{ fileSize(f.size) }}</span></li></ul>
				<label class="of-sure"><input v-model="add.sure" type="checkbox" /><span>Our licence allows this font on this website. A font bought for documents often doesn't.</span></label>
				<ul v-if="add.failed.length" class="of-failed" role="alert"><li v-for="(f, i) in add.failed" :key="i"><b>{{ f.file }}</b>: {{ f.message }}</li></ul>
				<p v-if="add.error" class="ed-error" role="alert"><StudioIcon name="CircleAlert" :size="15" /> {{ add.error }}</p>
			</div>
			<template #footer>
				<StudioButton @click="add.open = false">{{ add.failed.length ? "Close" : "Cancel" }}</StudioButton>
				<StudioButton variant="primary" :disabled="!add.files.length || !add.sure || add.busy" @click="send">{{ add.busy ? "Adding…" : "Add font" }}</StudioButton>
			</template>
		</StudioDialog>
		<StudioDialog :open="!!del.font" :title="del.font ? `Remove ${del.font.name}?` : ''" width="440px" @close="del.font = null">
			<p>Its files are deleted from Studio. Published versions of the website keep their own copy.</p>
			<p v-if="del.error" class="ed-error" role="alert"><StudioIcon name="CircleAlert" :size="15" /> {{ del.error }}</p>
			<template #footer>
				<StudioButton @click="del.font = null">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="del.busy" @click="remove">{{ del.busy ? "Removing…" : "Remove font" }}</StudioButton>
			</template>
		</StudioDialog>
	</StudioCard>
</template>

<style scoped>
.of-list { display: grid; gap: 10px; margin: 0 0 16px; padding: 0; list-style: none; }
.of-list li { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 12px 14px; border: 1px solid var(--stu-border); border-radius: 12px; }
.of-list li > div { min-width: 0; }
.of-name { margin: 0; font-size: 20px; line-height: 1.4; overflow-wrap: anywhere; }
.of-files { margin: 2px 0 0; font-size: 13px; color: var(--stu-text-2); }
.of-done { min-height: 1.4em; margin: 8px 0 0; font-size: 13.5px; color: var(--stu-text-2); }
.of-form { display: grid; justify-items: start; gap: 14px; }
.of-form p { margin: 0; }
.of-chosen, .of-failed { width: 100%; margin: 0; padding: 0; list-style: none; font-size: 14px; line-height: 1.6; overflow-wrap: anywhere; }
.of-chosen span { color: var(--stu-text-2); }
.of-failed { padding: 10px 12px; border: 1px solid currentColor; border-radius: 10px; color: var(--stu-error); }
.of-sure { display: flex; align-items: flex-start; gap: 10px; font-size: 14px; line-height: 1.5; }
.of-sure input { flex: none; width: 18px; height: 18px; margin-top: 2px; }
</style>
