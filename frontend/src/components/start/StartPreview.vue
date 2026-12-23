<script setup>
// The website the wizard is preparing, drawn by the page engine from the saved answers.
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { previewPage, previewUrl } from "@/lib/start";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ version: { type: Number, required: true }, ready: Boolean, busy: Boolean });
const phone = ref(false);
const page = ref("home");
const stage = ref(null);
const frame = ref(null);
const loading = ref(true);
const box = ref({ w: 600, h: 600 });
const width = computed(() => (phone.value ? 390 : 1280));
const scale = computed(() => Math.min(1, box.value.w / width.value));
const src = computed(() => (props.ready ? previewUrl(page.value, props.version) : ""));
let scroll = 0;

function keepScroll() {
	try {
		scroll = frame.value ? frame.value.contentWindow.scrollY : 0;
	} catch (e) {
		scroll = 0;
	}
}
watch(
	() => props.version,
	() => {
		keepScroll();
		loading.value = true;
	},
	{ flush: "pre" }
);
function loaded() {
	loading.value = false;
	try {
		const shown = previewPage(frame.value.contentWindow.location);
		if (!shown) page.value = "home"; // a part that was turned off, or a link that leads elsewhere
		else if (shown !== page.value) page.value = shown;
		else frame.value.contentWindow.scrollTo(0, scroll);
	} catch (e) {
		/* another website: not readable */
	}
	scroll = 0;
}
let observer = null;
onMounted(() => {
	observer = new ResizeObserver(([entry]) => (box.value = { w: entry.contentRect.width, h: entry.contentRect.height }));
	observer.observe(stage.value);
});
onBeforeUnmount(() => observer && observer.disconnect());
</script>

<template>
	<section class="sp" aria-label="Preview">
		<header class="sp-head">
			<span>Preview<small v-if="busy" role="status"> · Updating…</small></span>
			<div class="sp-seg" role="group" aria-label="Screen size">
				<button type="button" aria-label="Desktop" :aria-pressed="!phone ? 'true' : 'false'" @click="phone = false"><StudioIcon name="Monitor" :size="17" /></button>
				<button type="button" aria-label="Phone" :aria-pressed="phone ? 'true' : 'false'" @click="phone = true"><StudioIcon name="Smartphone" :size="17" /></button>
			</div>
		</header>
		<div ref="stage" class="sp-stage" :aria-busy="ready && loading ? 'true' : 'false'">
			<p v-if="!ready" class="sp-empty"><StudioIcon name="PanelsTopLeft" :size="26" />The preview appears once a template is chosen.</p>
			<div v-else class="sp-frame" :style="{ width: `${width * scale}px` }">
				<iframe ref="frame" :src="src" title="Preview of your website" :style="{ width: `${width}px`, height: `${box.h / scale}px`, transform: `scale(${scale})` }" sandbox="allow-scripts allow-same-origin" @load="loaded"></iframe>
			</div>
		</div>
	</section>
</template>

<style scoped>
.sp { display: flex; flex-direction: column; height: 100%; min-width: 0; overflow: hidden; border: 1px solid var(--stu-border); border-radius: 16px; background: #fff; }
.sp-head { display: flex; align-items: center; justify-content: space-between; min-height: 50px; padding: 0 14px; border-bottom: 1px solid var(--stu-border); font-size: 13.5px; font-weight: 700; }
.sp-head small { font-size: 12.5px; font-weight: 500; color: var(--stu-text-2); }
.sp-seg { display: flex; padding: 3px; border-radius: 9px; background: var(--stu-info-bg); }
.sp-seg button { display: grid; place-items: center; width: 36px; height: 30px; border: 0; border-radius: 7px; background: none; color: var(--stu-text-2); cursor: pointer; }
.sp-seg button[aria-pressed="true"] { background: #fff; color: var(--stu-navy); box-shadow: var(--stu-shadow-sm); }
.sp-stage { position: relative; flex: 1; min-height: 0; overflow: hidden; background: var(--stu-frost); }
.sp-frame { height: 100%; margin-inline: auto; overflow: hidden; }
.sp-frame iframe { display: block; border: 0; background: #fff; transform-origin: 0 0; }
.sp-empty { display: grid; justify-items: center; gap: 12px; margin: 90px 24px; color: var(--stu-text-2); text-align: center; }
</style>
