<script setup>
// Modal dialog (centred) or side drawer (variant="drawer"). Traps focus, closes on Escape and on the scrim,
// and returns focus to the element that opened it.
import { nextTick, onBeforeUnmount, ref, watch } from "vue";
import { trapFocus } from "@/lib/focusTrap";
import StudioIcon from "./StudioIcon.vue";

const props = defineProps({
	open: { type: Boolean, default: false },
	title: { type: String, required: true },
	subtitle: { type: String, default: null },
	variant: { type: String, default: "dialog" }, // dialog | drawer | drawer-left
	initialFocus: { type: String, default: null },
	closeable: { type: Boolean, default: true },
	width: { type: String, default: null },
});
const emit = defineEmits(["close"]);
const panel = ref(null);
let release = null;
const titleId = `stu-dlg-${Math.random().toString(36).slice(2, 8)}`;

watch(
	() => props.open,
	async (open) => {
		if (open) {
			await nextTick();
			if (panel.value) release = trapFocus(panel.value, { initial: props.initialFocus });
			document.body.style.overflow = "hidden";
			document.addEventListener("keydown", onKey);
		} else {
			release && release();
			release = null;
			document.body.style.overflow = "";
			document.removeEventListener("keydown", onKey);
		}
	},
	{ immediate: true }
);
onBeforeUnmount(() => {
	release && release();
	document.body.style.overflow = "";
	document.removeEventListener("keydown", onKey);
});
// Listens on the document while open, so Escape works even if the focused element was removed.
function onKey(e) {
	if (e.key === "Escape" && props.closeable && props.open) {
		e.stopPropagation();
		emit("close");
	}
}
defineExpose({ panel });
</script>

<template>
	<teleport to="body">
		<transition :name="variant.startsWith('drawer') ? 'stu-drawer' : 'stu-dialog'">
			<div v-if="open" class="stu-dlg" :class="`stu-dlg--${variant}`">
				<div class="stu-dlg__scrim" aria-hidden="true" @click="closeable && emit('close')"></div>
				<section
					ref="panel"
					class="stu-dlg__panel"
					role="dialog"
					aria-modal="true"
					:aria-labelledby="titleId"
					:style="width ? { width } : null"
				>
					<header class="stu-dlg__head">
						<div>
							<h2 :id="titleId">{{ title }}</h2>
							<p v-if="subtitle">{{ subtitle }}</p>
						</div>
						<button v-if="closeable" class="stu-dlg__close" type="button" aria-label="Close" @click="emit('close')">
							<StudioIcon name="X" :size="18" />
						</button>
					</header>
					<div class="stu-dlg__body"><slot /></div>
					<footer v-if="$slots.footer" class="stu-dlg__foot"><slot name="footer" /></footer>
				</section>
			</div>
		</transition>
	</teleport>
</template>

<style scoped>
.stu-dlg {
	position: fixed;
	inset: 0;
	z-index: 200;
	display: flex;
	align-items: center;
	justify-content: center;
	padding: 24px;
}
.stu-dlg--drawer {
	justify-content: flex-end;
	align-items: stretch;
	padding: 0;
}
.stu-dlg__scrim {
	position: absolute;
	inset: 0;
	background: rgba(0, 11, 32, 0.42);
}
.stu-dlg__panel {
	position: relative;
	width: min(520px, 100%);
	max-height: calc(100vh - 48px);
	display: flex;
	flex-direction: column;
	background: var(--stu-canvas);
	border: 1px solid var(--stu-border);
	border-radius: 16px;
	box-shadow: var(--stu-shadow-float);
}
.stu-dlg--drawer .stu-dlg__panel {
	width: min(480px, 100vw);
	max-height: none;
	height: 100%;
	border-radius: 0;
	border-width: 0 0 0 1px;
}
.stu-dlg__head {
	display: flex;
	align-items: flex-start;
	justify-content: space-between;
	gap: 16px;
	padding: 20px 22px 14px;
	border-bottom: 1px solid var(--stu-border);
}
.stu-dlg__head h2 {
	font-size: 19px;
	font-weight: 800;
}
.stu-dlg__head p {
	margin-top: 4px;
	font-size: 13px;
	color: var(--stu-text-2);
	overflow-wrap: anywhere;
}
.stu-dlg__close {
	width: 34px;
	height: 34px;
	flex: none;
	display: grid;
	place-items: center;
	border: 1px solid var(--stu-border);
	border-radius: 8px;
	background: var(--stu-canvas);
	cursor: pointer;
}
.stu-dlg__body {
	padding: 18px 22px;
	overflow-y: auto;
	flex: 1;
}
.stu-dlg__foot {
	display: flex;
	align-items: center;
	justify-content: flex-end;
	gap: 10px;
	padding: 14px 22px;
	border-top: 1px solid var(--stu-border);
	background: #fbfcfd;
	border-radius: 0 0 16px 16px;
}
.stu-dlg--drawer .stu-dlg__foot {
	border-radius: 0;
}
.stu-dialog-enter-active,
.stu-dialog-leave-active,
.stu-drawer-enter-active,
.stu-drawer-leave-active {
	transition: opacity var(--stu-panel) ease;
}
.stu-dialog-enter-active .stu-dlg__panel,
.stu-dialog-leave-active .stu-dlg__panel {
	transition: transform var(--stu-panel) var(--stu-ease);
}
.stu-drawer-enter-active .stu-dlg__panel,
.stu-drawer-leave-active .stu-dlg__panel {
	transition: transform var(--stu-panel) var(--stu-ease);
}
.stu-dialog-enter-from,
.stu-dialog-leave-to,
.stu-drawer-enter-from,
.stu-drawer-leave-to {
	opacity: 0;
}
.stu-dialog-enter-from .stu-dlg__panel {
	transform: translateY(8px) scale(0.98);
}
.stu-drawer-enter-from .stu-dlg__panel,
.stu-drawer-leave-to .stu-dlg__panel {
	transform: translateX(24px);
}
.stu-drawer-enter-from.stu-dlg--drawer-left .stu-dlg__panel,
.stu-drawer-leave-to.stu-dlg--drawer-left .stu-dlg__panel {
	transform: translateX(-24px);
}
.stu-dlg--drawer-left {
	justify-content: flex-start;
	align-items: stretch;
	padding: 0;
}
.stu-dlg--drawer-left .stu-dlg__panel {
	width: min(560px, 100vw);
	max-height: none;
	height: 100%;
	border-radius: 0;
	border-width: 0 1px 0 0;
}
.stu-dlg--drawer-left .stu-dlg__foot {
	border-radius: 0;
}
</style>
