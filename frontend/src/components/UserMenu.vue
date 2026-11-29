<script setup>
import { nextTick, onBeforeUnmount, ref } from "vue";
import { boot } from "@/lib/boot";
import { call } from "@/lib/api";
import StudioIcon from "./StudioIcon.vue";

const open = ref(false);
const root = ref(null);
const firstItem = ref(null);
const signingOut = ref(false);

async function toggle() {
	open.value = !open.value;
	if (open.value) {
		await nextTick();
		firstItem.value && firstItem.value.focus();
	}
}
function close() {
	open.value = false;
}
function onDocClick(e) {
	if (open.value && root.value && !root.value.contains(e.target)) close();
}
function onKey(e) {
	if (e.key === "Escape" && open.value) {
		close();
		root.value && root.value.querySelector(".stu-user__btn").focus();
	}
}
document.addEventListener("click", onDocClick);
document.addEventListener("keydown", onKey);
onBeforeUnmount(() => {
	document.removeEventListener("click", onDocClick);
	document.removeEventListener("keydown", onKey);
});

async function logout() {
	signingOut.value = true;
	try {
		await call("logout", {}, { http: "POST" });
	} finally {
		window.location.href = "/login";
	}
}
</script>

<template>
	<div ref="root" class="stu-user">
		<button
			class="stu-user__btn"
			type="button"
			aria-haspopup="menu"
			:aria-expanded="open ? 'true' : 'false'"
			aria-controls="stu-user-menu"
			:aria-label="`Account menu for ${boot.user.full_name}`"
			@click="toggle"
		>
			<img v-if="boot.user.image" :src="boot.user.image" alt="" class="stu-user__avatar" />
			<span v-else class="stu-user__avatar" aria-hidden="true">{{ boot.user.initials }}</span>
		</button>
		<transition name="stu-pop">
			<div v-if="open" id="stu-user-menu" class="stu-user__menu" role="menu">
				<div class="stu-user__who">
					<strong>{{ boot.user.full_name }}</strong>
					<span>{{ boot.user.name }}</span>
				</div>
				<a ref="firstItem" class="stu-user__item" role="menuitem" href="/app/abenext-studio">
					<StudioIcon name="ExternalLink" :size="16" />Open Desk
				</a>
				<button class="stu-user__item" role="menuitem" type="button" :disabled="signingOut" @click="logout">
					<StudioIcon name="LogOut" :size="16" />{{ signingOut ? "Signing out…" : "Log out" }}
				</button>
			</div>
		</transition>
	</div>
</template>

<style scoped>
.stu-user {
	position: relative;
}
.stu-user__btn {
	width: 40px;
	height: 40px;
	padding: 0;
	border: 1px solid var(--stu-border);
	border-radius: 50%;
	background: var(--stu-canvas);
	cursor: pointer;
	display: grid;
	place-items: center;
}
.stu-user__avatar {
	width: 32px;
	height: 32px;
	border-radius: 50%;
	display: grid;
	place-items: center;
	background: var(--stu-frost);
	color: var(--stu-navy);
	font: 700 12.5px/1 var(--stu-font-ui);
	object-fit: cover;
}
.stu-user__menu {
	position: absolute;
	right: 0;
	top: calc(100% + 8px);
	min-width: 240px;
	padding: 6px;
	background: var(--stu-canvas);
	border: 1px solid var(--stu-border);
	border-radius: 12px;
	box-shadow: var(--stu-shadow-float);
	z-index: 50;
}
.stu-user__who {
	display: flex;
	flex-direction: column;
	gap: 2px;
	padding: 10px 10px 12px;
	border-bottom: 1px solid var(--stu-border);
	margin-bottom: 6px;
}
.stu-user__who strong {
	font-size: 14px;
}
.stu-user__who span {
	font-size: 12.5px;
	color: var(--stu-text-2);
	overflow-wrap: anywhere;
}
.stu-user__item {
	width: 100%;
	display: flex;
	align-items: center;
	gap: 10px;
	height: 38px;
	padding: 0 10px;
	border: 0;
	border-radius: 8px;
	background: transparent;
	color: var(--stu-navy);
	font: 500 14px/1 var(--stu-font-ui);
	text-decoration: none;
	cursor: pointer;
}
.stu-user__item:hover {
	background: var(--stu-frost);
}
.stu-pop-enter-active,
.stu-pop-leave-active {
	transition:
		opacity var(--stu-fast) ease,
		transform var(--stu-fast) ease;
}
.stu-pop-enter-from,
.stu-pop-leave-to {
	opacity: 0;
	transform: translateY(-4px);
}
</style>
