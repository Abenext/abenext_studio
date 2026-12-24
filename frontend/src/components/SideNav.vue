<script setup>
import { navGroups } from "@/lib/nav";
import { boot, can } from "@/lib/boot";
import StudioIcon from "./StudioIcon.vue";
import StudioLogo from "./StudioLogo.vue";

const props = defineProps({
	collapsed: { type: Boolean, default: false },
	mobile: { type: Boolean, default: false },
	open: { type: Boolean, default: false },
});
const emit = defineEmits(["toggle-collapse", "close", "navigate"]);

function locked(item) {
	return item.capability && !can(item.capability);
}
</script>

<template>
	<nav
		id="studio-nav"
		class="stu-nav"
		:class="{ 'is-collapsed': collapsed && !mobile, 'is-mobile': mobile, 'is-open': open }"
		aria-label="Studio"
	>
		<div class="stu-nav__top">
			<router-link to="/" class="stu-nav__brand" aria-label="Abenext Studio overview" @click="emit('navigate')">
				<StudioLogo :compact="collapsed && !mobile" />
			</router-link>
			<button v-if="mobile" class="stu-nav__close" type="button" aria-label="Close navigation" @click="emit('close')">
				<StudioIcon name="X" :size="20" />
			</button>
		</div>

		<div class="stu-nav__scroll">
			<div v-for="group in navGroups(boot)" :key="group.label" class="stu-nav__group">
				<p class="stu-nav__label" :aria-hidden="collapsed && !mobile ? 'true' : undefined">{{ group.label }}</p>
				<ul role="list">
					<li v-for="item in group.items" :key="item.key">
						<router-link
							:to="item.path"
							class="stu-nav__item"
							:class="{ 'is-locked': locked(item) }"
							:title="collapsed && !mobile ? item.label : undefined"
							:aria-label="collapsed && !mobile ? item.label + (item.badge && boot[item.badge] ? `, ${boot[item.badge]} new` : '') : undefined"
							exact-active-class="is-active"
							@click="emit('navigate')"
						>
							<StudioIcon :name="item.icon" :size="18" />
							<span class="stu-nav__text">{{ item.label }}</span>
							<span v-if="item.badge && boot[item.badge]" class="stu-nav__count">{{ boot[item.badge] > 99 ? "99+" : boot[item.badge] }}<span class="stu-sr-only"> new</span></span>
							<StudioIcon v-if="locked(item) && !(collapsed && !mobile)" name="Lock" :size="13" class="stu-nav__lock" />
						</router-link>
					</li>
				</ul>
			</div>
		</div>

		<div v-if="!mobile" class="stu-nav__foot">
			<button
				class="stu-nav__item stu-nav__collapse"
				type="button"
				:aria-expanded="collapsed ? 'false' : 'true'"
				aria-controls="studio-nav"
				:title="collapsed ? 'Expand navigation' : undefined"
				@click="emit('toggle-collapse')"
			>
				<StudioIcon :name="collapsed ? 'PanelLeftOpen' : 'PanelLeftClose'" :size="18" />
				<span class="stu-nav__text">{{ collapsed ? "Expand" : "Collapse navigation" }}</span>
			</button>
		</div>
	</nav>
</template>

<style scoped>
.stu-nav {
	position: sticky;
	top: 0;
	height: 100vh;
	width: var(--stu-nav-width);
	display: flex;
	flex-direction: column;
	background: var(--stu-canvas);
	border-right: 1px solid var(--stu-border);
	transition: width var(--stu-panel) var(--stu-ease);
	z-index: 30;
}
.stu-nav.is-collapsed {
	width: var(--stu-nav-collapsed);
}
.stu-nav__top {
	height: 72px;
	flex: none;
	display: flex;
	align-items: center;
	justify-content: space-between;
	padding: 0 20px;
}
.is-collapsed .stu-nav__top {
	padding: 0;
	justify-content: center;
}
.stu-nav__brand {
	display: inline-flex;
	border-radius: 8px;
	text-decoration: none;
}
.stu-nav__close {
	width: 36px;
	height: 36px;
	display: grid;
	place-items: center;
	border: 1px solid var(--stu-border);
	background: var(--stu-canvas);
	border-radius: 8px;
	cursor: pointer;
}
.stu-nav__scroll {
	flex: 1;
	min-height: 0;
	overflow-y: auto;
	padding: 6px 12px 12px;
	scrollbar-width: thin;
}
.stu-nav__group + .stu-nav__group {
	margin-top: 18px;
}
.stu-nav__label {
	padding: 0 10px 8px;
	font: 700 11px/1 var(--stu-font-ui);
	letter-spacing: 0.12em;
	text-transform: uppercase;
	color: var(--stu-text-2);
	white-space: nowrap;
	overflow: hidden;
}
.is-collapsed .stu-nav__label {
	visibility: hidden;
	height: 0;
	padding: 0;
	margin: 0;
}
.is-collapsed .stu-nav__group + .stu-nav__group {
	margin-top: 10px;
	padding-top: 10px;
	border-top: 1px solid var(--stu-border);
}
ul {
	list-style: none;
	margin: 0;
	padding: 0;
	display: flex;
	flex-direction: column;
	gap: 2px;
}
.stu-nav__item {
	width: 100%;
	display: flex;
	align-items: center;
	gap: 11px;
	height: 38px;
	padding: 0 10px;
	border: 0;
	border-radius: 8px;
	background: transparent;
	color: #33445f;
	font: 500 14px/1 var(--stu-font-ui);
	text-decoration: none;
	cursor: pointer;
	white-space: nowrap;
	transition:
		background var(--stu-fast) ease,
		color var(--stu-fast) ease;
}
.stu-nav__item:hover {
	background: var(--stu-frost);
	color: var(--stu-navy);
}
.stu-nav__item.is-active {
	background: var(--stu-tint);
	color: var(--stu-action);
	font-weight: 600;
}
.stu-nav__item.is-locked {
	color: #66758c;
}
.stu-nav__text {
	flex: 1;
	text-align: left;
	overflow: hidden;
	text-overflow: ellipsis;
}
.stu-nav__count {
	flex: none;
	min-width: 20px;
	padding: 4px 6px;
	border-radius: 10px;
	background: var(--stu-action);
	color: #fff;
	font: 700 11px/1 var(--stu-font-ui);
	text-align: center;
}
.is-collapsed .stu-nav__item {
	position: relative;
}
.is-collapsed .stu-nav__count {
	position: absolute;
	top: 2px;
	right: 2px;
	min-width: 16px;
	padding: 3px 4px;
	font-size: 10px;
}
.stu-nav__lock {
	flex: none;
	color: #8796ab;
}
.is-collapsed .stu-nav__item {
	justify-content: center;
	padding: 0;
}
.is-collapsed .stu-nav__text {
	position: absolute;
	width: 1px;
	height: 1px;
	overflow: hidden;
	clip: rect(0, 0, 0, 0);
}
.stu-nav__foot {
	flex: none;
	padding: 10px 12px 14px;
	border-top: 1px solid var(--stu-border);
}
.stu-nav__collapse {
	color: var(--stu-text-2);
}

/* phones and small tablets: off-canvas drawer */
.stu-nav.is-mobile {
	position: fixed;
	left: 0;
	top: 0;
	width: min(300px, 86vw);
	transform: translateX(-105%);
	box-shadow: var(--stu-shadow-float);
	transition: transform var(--stu-panel) var(--stu-ease);
	z-index: 60;
}
.stu-nav.is-mobile.is-open {
	transform: none;
}
</style>
