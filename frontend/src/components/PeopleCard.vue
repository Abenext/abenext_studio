<script setup>
// Access & roles: the people who work in Studio. The server decides who may change whom (engine/people.py).
import { computed, reactive, ref } from "vue";
import { call } from "@/lib/api";
import { copyText } from "@/lib/clipboard";
import { timeAgo } from "@/lib/format";
import "@/styles/screens.css";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioField from "@/components/StudioField.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const data = ref(null);
const problem = ref("");
const done = ref("");
const link = reactive({ name: "", url: "", copied: false });
const edit = reactive({ open: false, person: null, email: "", name: "", roles: [], busy: false, error: "" });
const removing = reactive({ person: null, busy: false, error: "" });
const complete = computed(() => edit.roles.length && (edit.person || (edit.email.trim() && (edit.name.trim() || !data.value.can_create))));
const initials = (name) => name.split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();

async function load() {
	problem.value = "";
	try {
		data.value = await call("abenext_studio.api.people.get_people");
	} catch (e) {
		problem.value = e.message;
	}
}
load();

function send(method, params) {
	done.value = "";
	Object.assign(link, { name: "", url: "", copied: false });
	return call(`abenext_studio.api.people.${method}`, params, { http: "POST" });
}
function show(d, text) {
	data.value = d;
	const r = d.result || {};
	if (r.link) Object.assign(link, { name: r.added, url: r.link });
	else done.value = text(r);
}
const told = (r) => (r.told ? `${r.added} got an email.` : `${r.added} has access now. The email couldn't be sent, so tell them yourself.`);

function open(person = null) {
	Object.assign(edit, { open: true, person, email: "", name: "", roles: person ? [...person.roles] : ["Content Editor"], busy: false, error: "" });
}
async function save() {
	Object.assign(edit, { busy: true, error: "" });
	try {
		if (edit.person) show(await send("set_roles", { user: edit.person.user, roles: edit.roles }), () => `Saved. ${edit.person.name} has the new roles from now on.`);
		else show(await send("invite", { email: edit.email, name: edit.name, roles: edit.roles }), told);
		edit.open = false;
	} catch (e) {
		edit.error = e.message;
	} finally {
		edit.busy = false;
	}
}
async function again(person) {
	problem.value = "";
	try {
		show(await send("resend", { user: person.user }), told);
	} catch (e) {
		problem.value = e.message;
	}
}
async function remove() {
	Object.assign(removing, { busy: true, error: "" });
	try {
		const name = removing.person.name;
		show(await send("remove", { user: removing.person.user }), () => `${name} can't open Studio any more.`);
		removing.person = null;
	} catch (e) {
		removing.error = e.message;
	} finally {
		removing.busy = false;
	}
}
async function copy() {
	await copyText(link.url);
	link.copied = true;
}
</script>

<template>
	<StudioCard>
		<div class="pc-head">
			<h2 class="sc-h2">People</h2>
			<StudioButton v-if="data" variant="primary" icon="Plus" @click="open()">Add a person</StudioButton>
		</div>
		<p v-if="problem" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ problem }}</p>
		<p v-if="done" class="sc-notice" role="status"><StudioIcon name="CircleCheck" :size="16" />{{ done }}</p>
		<div v-if="link.url" class="pc-link" role="status">
			<p><b>Send this link to {{ link.name }} yourself.</b> This site can't send email. The link works for 7 days, and whoever opens it chooses the password.</p>
			<div><code dir="ltr">{{ link.url }}</code><StudioButton size="sm" icon="Copy" @click="copy">{{ link.copied ? "Copied" : "Copy" }}</StudioButton></div>
		</div>
		<ul v-if="data" class="pc-list">
			<li v-for="p in data.people" :key="p.user">
				<span class="pc-face" aria-hidden="true"><img v-if="p.image" :src="p.image" alt="" /><template v-else>{{ initials(p.name) }}</template></span>
				<div class="pc-who">
					<b>{{ p.name }}<template v-if="p.you"> (you)</template></b>
					<span>{{ p.user }}</span>
					<span v-if="p.waiting">Invited {{ timeAgo(p.invited_on) }}, not accepted yet</span>
					<span v-else-if="p.last_active">Active {{ timeAgo(p.last_active) }}</span>
				</div>
				<div class="pc-roles"><StudioBadge v-for="r in p.roles" :key="r" tone="neutral">{{ r }}</StudioBadge></div>
				<div class="pc-actions">
					<template v-if="!p.locked">
						<StudioButton v-if="p.waiting" size="sm" :aria-label="`Invite ${p.name} again`" @click="again(p)">Invite again</StudioButton>
						<StudioButton size="sm" :aria-label="`Change the roles of ${p.name}`" @click="open(p)">Roles</StudioButton>
						<StudioButton size="sm" variant="ghost" icon="Trash2" :aria-label="`Remove ${p.name}`" @click="Object.assign(removing, { person: p, error: '' })" />
					</template>
					<span v-else-if="!p.you" class="sc-small">{{ p.locked }}</span>
				</div>
			</li>
		</ul>
		<p v-if="data && !data.people.length" class="sc-text">Nobody has been added yet.</p>

		<StudioDialog :open="edit.open" :title="edit.person ? `Roles of ${edit.person.name}` : 'Add a person'" width="560px" @close="edit.open = false">
			<form class="pc-form" @submit.prevent="complete && save()">
				<template v-if="!edit.person && data">
					<p v-if="!data.can_create" class="sc-text">This site is used for more than the website, so you can add people who already have a login. A System Manager creates new logins.</p>
					<StudioField v-model="edit.email" label="Email" type="email" :maxlength="140" required />
					<StudioField v-if="data.can_create" v-model="edit.name" label="Name" :maxlength="80" required />
				</template>
				<fieldset>
					<legend>What may they do?</legend>
					<label v-for="r in data ? data.roles : []" :key="r.role"><input v-model="edit.roles" type="checkbox" :value="r.role" /><span><b>{{ r.role }}</b>{{ r.text }}</span></label>
				</fieldset>
				<button type="submit" hidden></button>
			</form>
			<p v-if="edit.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ edit.error }}</p>
			<template #footer>
				<StudioButton @click="edit.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="edit.busy || !complete" @click="save">{{ edit.busy ? "Saving…" : edit.person ? "Save" : "Add" }}</StudioButton>
			</template>
		</StudioDialog>

		<StudioDialog :open="!!removing.person" :title="removing.person ? `Remove ${removing.person.name}?` : 'Remove'" width="460px" @close="removing.person = null">
			<p v-if="removing.person">They can't open Studio any more, starting now. What they made stays. {{ removing.person.keeps_login ? "Their login for the rest of this site isn't affected." : "Their login is switched off. You can add them again later." }}</p>
			<p v-if="removing.error" class="sc-problem" role="alert"><StudioIcon name="CircleAlert" :size="16" />{{ removing.error }}</p>
			<template #footer>
				<StudioButton @click="removing.person = null">Cancel</StudioButton>
				<StudioButton variant="primary" icon="Trash2" :disabled="removing.busy" @click="remove">Remove access</StudioButton>
			</template>
		</StudioDialog>
	</StudioCard>
</template>

<style scoped>
.pc-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.pc-list { margin: 14px 0 0; padding: 0; list-style: none; }
.pc-list li { display: grid; grid-template-columns: 40px minmax(0, 1.1fr) minmax(0, 1fr) auto; align-items: center; gap: 14px; padding: 14px 0; }
.pc-list li + li { border-top: 1px solid var(--stu-border); }
.pc-face { display: grid; place-items: center; width: 40px; height: 40px; overflow: hidden; border-radius: 50%; background: var(--stu-info-bg); font-size: 13px; font-weight: 700; }
.pc-face img { width: 100%; height: 100%; object-fit: cover; }
.pc-who { display: grid; font-size: 14px; }
.pc-who span { color: var(--stu-text-2); font-size: 13px; overflow-wrap: anywhere; }
.pc-roles { display: flex; flex-wrap: wrap; gap: 6px; }
.pc-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 6px; max-width: 260px; }
.pc-link { margin-top: 16px; padding: 12px 14px; border-radius: 10px; background: var(--stu-info-bg); font-size: 14px; }
.pc-link div { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 8px; }
.pc-link code { overflow-wrap: anywhere; font-size: 12.5px; }
.pc-form { display: grid; gap: 16px; }
fieldset { display: grid; gap: 12px; margin: 0; padding: 0; border: 0; }
legend { margin-bottom: 10px; font-size: 13.5px; font-weight: 600; }
fieldset label { display: flex; gap: 10px; font-size: 13.5px; color: var(--stu-text-2); cursor: pointer; }
fieldset b { display: block; color: var(--stu-text); font-size: 14px; }
input[type="checkbox"] { flex: none; width: 17px; height: 17px; margin: 2px 0 0; accent-color: var(--stu-action); }
@media (max-width: 760px) {
	.pc-list li { grid-template-columns: 40px minmax(0, 1fr); }
	.pc-roles, .pc-actions { grid-column: 2; justify-content: flex-start; max-width: none; }
}
</style>
