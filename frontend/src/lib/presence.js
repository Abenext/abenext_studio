// Who else is here: tells the server every few seconds where this screen is and learns who else is there.
// Only while the tab is visible and used, so a forgotten tab doesn't look like someone working.
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { call } from "./api";

const ALONE = 15000;
const TOGETHER = 5000;
export const IDLE = 5 * 60 * 1000;

const names = (list) => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`);

/** One sentence about the others, or "". `spot` and `spotName` are for screens with sections. */
export function describe(people, { what = "this page", spot = null, spotName = () => "", blocks = [] } = {}) {
	const here = people.filter((p) => p.here && !p.me);
	const who = [...new Set(here.map((p) => p.name))];
	const verb = who.length === 1 ? "is" : "are";
	const same = here.filter((p) => spot && p.spot === spot);
	if (same.length) return `${names([...new Set(same.map((p) => p.name))])} ${same.length === 1 ? "is" : "are"} in this section too. Agree who goes first, because only one of you can save.`;
	const at = who.length === 1 && here.length === 1 && here[0].spot ? spotName(here[0].spot) : "";
	if (who.length) return `${names(who)} ${verb} also editing ${what}${at ? `, in “${at}”` : ""}.`;
	const elsewhere = [...new Set(people.filter((p) => !p.here && !p.me && blocks.includes(p.block)).map((p) => p.name))];
	if (elsewhere.length) return `${names(elsewhere)} ${elsewhere.length === 1 ? "is" : "are"} changing the shared header or footer from another page.`;
	if (people.some((p) => p.here && p.me)) return `You have ${what} open in another tab or window too.`;
	return "";
}

/** `where()` gives {place, spot, block}; place null means nothing is being edited. `heard` gets every answer. */
export function usePresence(where, heard = () => {}) {
	const people = ref([]);
	const tab = Array.from(crypto.getRandomValues(new Uint8Array(10)), (b) => b.toString(16).padStart(2, "0")).join("");
	let timer = null;
	let seq = 0;
	let used = Date.now();
	let there = false;

	const plan = (ms) => {
		clearTimeout(timer);
		timer = setTimeout(beat, ms);
	};
	async function beat() {
		clearTimeout(timer);
		const at = where();
		if (!at.place) return away();
		if (document.hidden || Date.now() - used > IDLE) return away();
		const mine = ++seq;
		there = true;
		try {
			const r = await call("abenext_studio.api.presence.beat", { tab, place: at.place, spot: at.spot || null, block: at.block || null }, { http: "POST" });
			if (mine !== seq) return;
			people.value = r.people;
			heard(r, at.place);
		} catch (e) {
			if (mine !== seq) return;
			people.value = []; // saving reports what's wrong; this is only a courtesy
		}
		plan(people.value.length ? TOGETHER : ALONE);
	}
	function away() {
		clearTimeout(timer);
		seq++;
		people.value = [];
		if (!there) return;
		there = false;
		call("abenext_studio.api.presence.leave", { tab }, { http: "POST", keepalive: true }).catch(() => {});
	}
	function onUse() {
		used = Date.now();
		if (!there && !document.hidden && where().place) beat();
	}
	const onVisible = () => (document.hidden ? away() : onUse());
	watch(() => Object.values(where()).join("|"), () => {
		used = Date.now();
		seq++; // an answer still on its way is about the earlier place, and must not put this off
		if (!where().place) people.value = [];
		plan(400);
	});
	onMounted(() => {
		document.addEventListener("visibilitychange", onVisible);
		for (const e of ["pointerdown", "keydown", "focus"]) window.addEventListener(e, onUse);
		window.addEventListener("pagehide", away);
		plan(300);
	});
	onBeforeUnmount(() => {
		document.removeEventListener("visibilitychange", onVisible);
		for (const e of ["pointerdown", "keydown", "focus"]) window.removeEventListener(e, onUse);
		window.removeEventListener("pagehide", away);
		away();
	});
	return { people, used: onUse, beat };
}
