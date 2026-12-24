<script setup>
import { boot, can } from "@/lib/boot";
import PeopleCard from "@/components/PeopleCard.vue";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioIcon from "@/components/StudioIcon.vue";

// Labels for the server's capability keys. The values shown come from the server (boot.capabilities).
const CAPS = [
	["open_studio", "Open Abenext Studio"],
	["edit_content", "Edit text, images and business content"],
	["design", "Change layout, style, motion and theme"],
	["publish", "Publish and roll back the website"],
	["manage_media", "Upload and organise media"],
	["manage_templates", "Install and manage templates"],
	["manage_integrations", "Connect ERPNext and other systems"],
	["administer", "Studio settings, roles and retention"],
	["manage_enquiries", "Read and answer website enquiries"],
	["manage_reviews", "Answer clients' comments on the draft"],
	["share_drafts", "Send clients a link to the draft"],
	["view_analytics", "See the website overview and enquiry counts"],
];
const ROLES = [
	["Studio Administrator", "Full control of Studio"],
	["Website Designer", "Pages, sections, layout, style, motion and theme"],
	["Content Editor", "Text, images and business content, without changing the design; answers enquiries"],
	["Website Publisher", "Publishing, rollback and domains"],
	["Media Manager", "Uploads and the media library"],
	["Analytics Viewer", "Read-only overview"],
];
</script>

<template>
	<div>
		<header>
			<p class="stu-eyebrow">Manage</p>
			<h1 class="acc-title">Access &amp; roles</h1>
			<p class="acc-lead">
				Who works on the website, and what you can do yourself. Permissions are checked on the server every time, whatever the screen shows.
			</p>
		</header>

		<PeopleCard v-if="can('administer')" class="acc-people" />

		<div class="acc-grid">
			<StudioCard title="Your roles" :subtitle="boot.user.name">
				<ul class="acc-roles">
					<li v-for="[role, text] in ROLES" :key="role" :class="{ 'is-held': boot.roles.includes(role) }">
						<div>
							<b>{{ role }}</b>
							<p>{{ text }}</p>
						</div>
						<StudioBadge v-if="boot.roles.includes(role)" tone="success">Assigned</StudioBadge>
						<StudioBadge v-else tone="neutral">Not assigned</StudioBadge>
					</li>
				</ul>
				<p v-if="!can('administer')" class="acc-note">A Studio Administrator can change your roles.</p>
			</StudioCard>

			<StudioCard title="What you can do">
				<ul class="acc-caps">
					<li v-for="[key, label] in CAPS" :key="key">
						<span class="acc-cap__icon" :class="boot.capabilities[key] ? 'is-yes' : 'is-no'">
							<StudioIcon :name="boot.capabilities[key] ? 'Check' : 'Lock'" :size="13" :stroke-width="2.4" />
						</span>
						<span>{{ label }}</span>
						<span class="stu-sr-only">{{ boot.capabilities[key] ? "Allowed" : "Not allowed" }}</span>
					</li>
				</ul>
			</StudioCard>
		</div>
	</div>
</template>

<style scoped>
.acc-title {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.acc-lead {
	margin-top: 8px;
	font-size: 16px;
	color: var(--stu-text-2);
	max-width: 680px;
}
.acc-people { margin-top: 28px; }
.acc-grid {
	margin-top: 20px;
	display: grid;
	grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
	gap: 20px;
	align-items: start;
}
.acc-roles,
.acc-caps {
	list-style: none;
	margin: 0;
	padding: 0;
}
.acc-roles li {
	display: flex;
	justify-content: space-between;
	align-items: center;
	gap: 12px;
	padding: 12px 0;
}
.acc-roles li + li,
.acc-caps li + li {
	border-top: 1px solid var(--stu-border);
}
.acc-roles b {
	font-size: 14px;
}
.acc-roles p {
	font-size: 13px;
	color: var(--stu-text-2);
	margin-top: 2px;
}
.acc-roles li:not(.is-held) b {
	color: var(--stu-text-2);
}
.acc-note {
	margin-top: 14px;
	font-size: 13px;
	color: var(--stu-text-2);
}
.acc-caps li {
	display: flex;
	align-items: center;
	gap: 12px;
	padding: 11px 0;
	font-size: 14px;
}
.acc-cap__icon {
	width: 22px;
	height: 22px;
	flex: none;
	display: grid;
	place-items: center;
	border-radius: 50%;
}
.acc-cap__icon.is-yes {
	background: var(--stu-success-bg);
	color: var(--stu-success);
}
.acc-cap__icon.is-no {
	background: var(--stu-frost);
	color: #8796ab;
}
@media (max-width: 1000px) {
	.acc-grid {
		grid-template-columns: 1fr;
	}
}
</style>
