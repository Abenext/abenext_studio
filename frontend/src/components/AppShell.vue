<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { trapFocus } from "@/lib/focusTrap";
import { useRoute } from "vue-router";
import { boot } from "@/lib/boot";
import LicenceBanner from "./LicenceBanner.vue";
import SideNav from "./SideNav.vue";
import StudioBadge from "./StudioBadge.vue";
import StudioIcon from "./StudioIcon.vue";
import UserMenu from "./UserMenu.vue";

const route = useRoute();
const COLLAPSE_KEY = "abenext-studio:nav-collapsed";

function readCollapsed() {
	try {
		return localStorage.getItem(COLLAPSE_KEY) === "1";
	} catch (e) {
		return false;
	}
}

const collapsed = ref(readCollapsed());
const mq = window.matchMedia("(max-width: 900px)");
const mobile = ref(mq.matches);
const drawerOpen = ref(false);
const onMq = (e) => {
	mobile.value = e.matches;
	drawerOpen.value = false;
};
mq.addEventListener("change", onMq);

function toggleCollapse() {
	collapsed.value = !collapsed.value;
	try {
		localStorage.setItem(COLLAPSE_KEY, collapsed.value ? "1" : "0");
	} catch (e) {
		/* storage unavailable: keep the in-memory value */
	}
}

function onKey(e) {
	if (e.key === "Escape" && drawerOpen.value) drawerOpen.value = false;
}
document.addEventListener("keydown", onKey);
onBeforeUnmount(() => {
	mq.removeEventListener("change", onMq);
	document.removeEventListener("keydown", onKey);
});

// Keep keyboard focus inside the phone navigation drawer while it's open (known issue K1).
let releaseNav = null;
watch(drawerOpen, async (open) => {
	if (open) {
		await nextTick();
		const nav = document.getElementById("studio-nav");
		if (nav) releaseNav = trapFocus(nav);
	} else if (releaseNav) {
		releaseNav();
		releaseNav = null;
	}
});

watch(
	() => route.fullPath,
	() => {
		drawerOpen.value = false;
	}
);

const crumb = computed(() => route.meta.title || "Overview");
</script>

<template>
	<a class="stu-skip" href="#stu-main">Skip to content</a>
	<div class="stu-shell" :class="{ 'is-mobile': mobile }">
		<SideNav
			:collapsed="collapsed"
			:mobile="mobile"
			:open="drawerOpen"
			@toggle-collapse="toggleCollapse"
			@close="drawerOpen = false"
			@navigate="drawerOpen = false"
		/>
		<div v-if="mobile && drawerOpen" class="stu-scrim" aria-hidden="true" @click="drawerOpen = false"></div>

		<div class="stu-frame">
			<header class="stu-top">
				<button
					v-if="mobile"
					class="stu-top__menu"
					type="button"
					aria-controls="studio-nav"
					:aria-expanded="drawerOpen ? 'true' : 'false'"
					aria-label="Open navigation"
					@click="drawerOpen = true"
				>
					<StudioIcon name="Menu" :size="20" />
				</button>
				<nav class="stu-crumbs" aria-label="Breadcrumb">
					<ol>
						<li><router-link to="/">Studio</router-link></li>
						<li aria-current="page">{{ crumb }}</li>
					</ol>
				</nav>
				<div class="stu-top__right">
					<StudioBadge v-if="boot.environment.developer_mode" tone="info">Development build</StudioBadge>
					<UserMenu />
				</div>
			</header>
			<LicenceBanner />
			<main id="stu-main" class="stu-main" tabindex="-1">
				<router-view v-slot="{ Component }">
					<transition name="stu-page" mode="out-in">
						<component :is="Component" :key="route.path" />
					</transition>
				</router-view>
			</main>
		</div>
	</div>
</template>

<style scoped>
.stu-shell {
	display: flex;
	min-height: 100vh;
}
.stu-frame {
	flex: 1;
	min-width: 0;
	display: flex;
	flex-direction: column;
}
.stu-top {
	position: sticky;
	top: 0;
	z-index: 20;
	height: var(--stu-header-height);
	display: flex;
	align-items: center;
	gap: 14px;
	padding: 0 32px;
	background: rgba(255, 255, 255, 0.92);
	backdrop-filter: saturate(1.4) blur(8px);
	border-bottom: 1px solid var(--stu-border);
}
.stu-top__menu {
	width: 40px;
	height: 40px;
	display: grid;
	place-items: center;
	border: 1px solid var(--stu-border);
	border-radius: 8px;
	background: var(--stu-canvas);
	cursor: pointer;
}
.stu-crumbs ol {
	list-style: none;
	margin: 0;
	padding: 0;
	display: flex;
	align-items: center;
	gap: 10px;
	font-size: 14px;
}
.stu-crumbs li + li::before {
	content: "/";
	margin-right: 10px;
	color: var(--stu-border-strong);
}
.stu-crumbs a {
	color: var(--stu-text-2);
	text-decoration: none;
}
.stu-crumbs a:hover {
	color: var(--stu-navy);
}
.stu-crumbs [aria-current] {
	font-weight: 600;
	color: var(--stu-navy);
}
.stu-top__right {
	margin-left: auto;
	display: flex;
	align-items: center;
	gap: 12px;
}
.stu-main {
	flex: 1;
	outline: none;
	padding: 40px 40px 64px;
	max-width: 1360px;
	width: 100%;
	margin: 0 auto;
}
.stu-scrim {
	position: fixed;
	inset: 0;
	background: rgba(0, 11, 32, 0.42);
	z-index: 55;
}
.stu-page-enter-active,
.stu-page-leave-active {
	transition:
		opacity 180ms ease,
		transform 180ms var(--stu-ease);
}
.stu-page-enter-from {
	opacity: 0;
	transform: translateY(6px);
}
.stu-page-leave-to {
	opacity: 0;
}
@media (max-width: 900px) {
	.stu-top {
		padding: 0 16px;
	}
	.stu-main {
		padding: 28px 18px 48px;
	}
}
@media (max-width: 560px) {
	.stu-top__right :deep(.stu-badge) {
		display: none;
	}
}
@media (prefers-reduced-motion: reduce) {
	.stu-page-enter-active,
	.stu-page-leave-active {
		transition: none;
	}
}
</style>
