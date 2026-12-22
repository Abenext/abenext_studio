<script setup>
// The home page or a sample page, drawn by the page engine, with the unsaved theme on top.
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { call } from "@/lib/api";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ css: { type: String, default: "" }, homePage: { type: String, default: null }, version: { type: Number, default: 0 } });
const view = ref(props.homePage ? "home" : "sample");
const phone = ref(false);
const src = ref("");
const stage = ref(null);
const frame = ref(null);
const box = ref({ w: 600, h: 600 });
const ready = ref(false);
const error = ref("");
const width = computed(() => (phone.value ? 390 : 1280));
const scale = computed(() => Math.min(1, box.value.w / width.value));

async function load() {
	ready.value = false;
	error.value = "";
	if (view.value === "sample") {
		src.value = `/studio-preview/brand/sample?v=${Date.now()}`;
		return;
	}
	try {
		src.value = (await call("abenext_studio.api.editor.canvas_link", { name: props.homePage })).url;
	} catch (e) {
		error.value = e.message;
	}
}
watch([view, () => props.version], load, { immediate: true });
function send() {
	const w = frame.value && frame.value.contentWindow;
	if (w && ready.value && props.css) w.postMessage({ studio: 1, type: "theme", css: props.css }, window.location.origin);
}
watch(() => props.css, send);
function onMessage(e) {
	if (!frame.value || e.source !== frame.value.contentWindow || e.origin !== window.location.origin) return;
	if (e.data && e.data.studio === 1 && e.data.type === "ready") {
		ready.value = true;
		send();
	}
}
let observer = null;
onMounted(() => {
	window.addEventListener("message", onMessage);
	observer = new ResizeObserver(([entry]) => (box.value = { w: entry.contentRect.width, h: entry.contentRect.height }));
	observer.observe(stage.value);
});
onBeforeUnmount(() => {
	window.removeEventListener("message", onMessage);
	observer && observer.disconnect();
});
</script>

<template>
	<section class="bp" aria-label="Preview">
		<header class="bp-head">
			<div class="bp-seg" role="group" aria-label="What to preview">
				<button v-if="homePage" type="button" :aria-pressed="view === 'home' ? 'true' : 'false'" @click="view = 'home'">Home page</button>
				<button type="button" :aria-pressed="view === 'sample' ? 'true' : 'false'" @click="view = 'sample'">Buttons and text</button>
			</div>
			<div class="bp-seg" role="group" aria-label="Screen size">
				<button type="button" aria-label="Desktop" title="Desktop" :aria-pressed="!phone ? 'true' : 'false'" @click="phone = false"><StudioIcon name="Monitor" :size="17" /></button>
				<button type="button" aria-label="Phone" title="Phone" :aria-pressed="phone ? 'true' : 'false'" @click="phone = true"><StudioIcon name="Smartphone" :size="17" /></button>
			</div>
		</header>
		<div ref="stage" class="bp-stage">
			<p v-if="error" class="ed-error" role="alert">{{ error }}</p>
			<div v-else class="bp-frame" :style="{ width: `${width * scale}px` }">
				<iframe v-if="src" ref="frame" :key="src" :src="src" title="Preview of the website with these brand settings" :style="{ width: `${width}px`, height: `${box.h / scale}px`, transform: `scale(${scale})` }" sandbox="allow-scripts allow-same-origin"></iframe>
				<span v-if="!ready" class="stu-skeleton bp-wait"></span>
			</div>
		</div>
	</section>
</template>

<style scoped>
.bp { display: flex; flex-direction: column; min-width: 0; height: 100%; overflow: hidden; border: 1px solid var(--stu-border); border-radius: var(--stu-radius-card); background: #fff; }
.bp-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; padding: 10px 12px; border-bottom: 1px solid var(--stu-border); }
.bp-seg { display: flex; padding: 3px; border-radius: 9px; background: var(--stu-info-bg); }
.bp-seg button { display: grid; place-items: center; height: 30px; padding: 0 12px; border: 0; border-radius: 7px; background: none; color: var(--stu-text-2); font: 500 13px/1 var(--stu-font-ui); cursor: pointer; }
.bp-seg button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); font-weight: 600; box-shadow: var(--stu-shadow-sm); }
.bp-stage { flex: 1; min-height: 0; overflow: hidden; background: #e9edf3; }
.bp-frame { position: relative; height: 100%; margin: 0 auto; overflow: hidden; background: #fff; }
iframe { display: block; border: 0; transform-origin: 0 0; }
.bp-wait { position: absolute; inset: 0; }
</style>
