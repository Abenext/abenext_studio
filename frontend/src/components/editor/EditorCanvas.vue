<script setup>
// The real page in a frame of the chosen width. The frame is only scaled to fit; the page inside always has
// the device's true width.
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import StudioButton from "@/components/StudioButton.vue";

const props = defineProps({ ed: { type: Object, required: true }, width: { type: Number, required: true }, fit: Boolean, label: { type: String, required: true } });
const emit = defineEmits(["select", "shortcut"]);
const ed = props.ed;
const stage = ref(null);
const frame = ref(null);
const box = ref({ w: 0, h: 0 });
const ready = ref(false);
const slow = ref(false);
let timer = null;

const scale = computed(() => (props.fit ? Math.min(1, box.value.w / props.width) : 1));
const frameStyle = computed(() => ({ width: `${props.width}px`, height: `${Math.max(320, box.value.h) / scale.value}px`, transform: `scale(${scale.value})` }));
const holderStyle = computed(() => ({ width: `${props.width * scale.value}px`, height: `${Math.max(320, box.value.h)}px` }));

function post(message) {
	const w = frame.value && frame.value.contentWindow;
	if (w && ready.value) w.postMessage(JSON.parse(JSON.stringify({ ...message, studio: 1 })), window.location.origin);
}
const TYPES = {
	ready(m) {
		ready.value = true;
		slow.value = false;
		clearTimeout(timer);
		ed.canvasReady(m.hashes && typeof m.hashes === "object" ? m.hashes : {});
	},
	select(m) {
		if (typeof m.id === "string") emit("select", { id: m.id, text: String(m.text || ""), image: m.image === true });
	},
	hover(m) {
		ed.hoveredId.value = typeof m.id === "string" ? m.id : null;
	},
	shortcut(m) {
		if (["undo", "redo", "save"].includes(m.name)) emit("shortcut", m.name);
	},
};
function onMessage(e) {
	if (!frame.value || e.source !== frame.value.contentWindow || e.origin !== window.location.origin) return;
	const m = e.data;
	if (m && m.studio === 1 && Object.prototype.hasOwnProperty.call(TYPES, m.type)) TYPES[m.type](m);
}
function waiting() {
	ready.value = false;
	slow.value = false;
	clearTimeout(timer);
	timer = setTimeout(() => (slow.value = !ready.value), 12000);
}
watch(() => ed.canvasUrl.value, waiting, { immediate: true });

let observer = null;
onMounted(() => {
	ed.connect(post);
	window.addEventListener("message", onMessage);
	observer = new ResizeObserver(([entry]) => (box.value = { w: entry.contentRect.width, h: entry.contentRect.height - 26 }));
	observer.observe(stage.value);
});
onBeforeUnmount(() => {
	window.removeEventListener("message", onMessage);
	observer && observer.disconnect();
	clearTimeout(timer);
	ed.connect(null);
});
</script>

<template>
	<div class="cv">
		<div ref="stage" class="cv-stage" :class="{ 'is-scroll': !fit }">
			<div class="cv-cap" :style="{ width: holderStyle.width }"><span>{{ label }} · {{ width }} px</span><span>{{ scale < 1 ? `${Math.round(scale * 100)}%` : "Draft" }}</span></div>
			<div class="cv-holder" :style="holderStyle">
				<iframe ref="frame" :key="ed.canvasUrl.value" :src="ed.canvasUrl.value" :title="`${ed.page.value.title}: the page being edited`" :style="frameStyle" sandbox="allow-scripts allow-same-origin"></iframe>
				<div v-if="!ready" class="cv-wait" aria-live="polite">
					<template v-if="slow">
						<p>The page is taking longer than usual to appear.</p>
						<StudioButton size="sm" icon="RefreshCw" @click="ed.reloadCanvas()">Load it again</StudioButton>
					</template>
					<template v-else><span class="stu-skeleton"></span><span class="stu-sr-only">Loading the page</span></template>
				</div>
			</div>
		</div>
	</div>
</template>

<style scoped>
.cv { display: grid; min-width: 0; min-height: 0; padding: 14px 22px 18px; background: #e9edf3; }
.cv-stage { min-width: 0; min-height: 0; overflow: hidden; }
.cv-stage.is-scroll { overflow-x: auto; }
.cv-cap { display: flex; justify-content: space-between; height: 26px; margin: 0 auto; color: var(--stu-text-2); font: 400 12px/18px var(--stu-font-mono); white-space: nowrap; }
.cv-holder { position: relative; margin: 0 auto; overflow: hidden; border-radius: 8px; background: #fff; box-shadow: 0 10px 30px -18px rgba(0, 11, 32, 0.45); }
iframe { display: block; border: 0; background: #fff; transform-origin: 0 0; }
.cv-wait { position: absolute; inset: 0; display: grid; place-content: center; justify-items: center; gap: 12px; background: #fff; color: var(--stu-text-2); }
.cv-wait .stu-skeleton { width: min(420px, 60vw); height: 160px; border-radius: 12px; }
</style>
