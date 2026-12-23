<script setup>
// Every publication: look at it, put it live again, or keep it forever. Shown on Publish and in Revision history.
import { reactive } from "vue";
import { call } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioDialog from "@/components/StudioDialog.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const props = defineProps({ status: { type: Object, required: true } });
const emit = defineEmits(["changed", "failed"]);

const STATUS_TONE = { Live: "success", Superseded: "neutral", Failed: "error", Ready: "info", Purged: "neutral", Queued: "info", Capturing: "info", Validating: "info", Rendering: "info" };
const STATUS_LABEL = { Live: "Live", Superseded: "Earlier version", Failed: "Failed", Ready: "Not switched", Purged: "Removed", Queued: "Waiting", Capturing: "In progress", Validating: "In progress", Rendering: "In progress" };
const restore = reactive({ open: false, pub: null, busy: false, error: "" });
function askRestore(pub) {
	Object.assign(restore, { open: true, pub, busy: false, error: "" });
}
async function confirmRestore() {
	restore.busy = true;
	restore.error = "";
	try {
		const base = props.status.live ? props.status.live.name : null;
		const pub = await call("abenext_studio.api.publish.rollback", { publication: restore.pub.name, base_live: base }, { http: "POST" });
		restore.open = false;
		emit("changed", `Publication #${pub.seq} is live again.`);
	} catch (e) {
		restore.error = e.message;
	} finally {
		restore.busy = false;
	}
}

async function togglePin(pub) {
	try {
		await call("abenext_studio.api.publish.set_pinned", { publication: pub.name, pinned: pub.pinned ? 0 : 1 }, { http: "POST" });
		emit("changed");
	} catch (e) {
		emit("failed", e.message);
	}
}

async function view(pub) {
	const win = window.open("", "_blank");
	try {
		const link = await call("abenext_studio.api.publish.publication_preview_link", { publication: pub.name, route: "/" });
		if (win) win.location = link.url;
	} catch (e) {
		if (win) win.close();
		emit("failed", e.message);
	}
}
</script>

<template>
	<div>
		<div class="pb-history__head">
			<h2>Publications</h2>
			<p>Earlier versions stay available to view or put live again. The last 20, those from the last 90 days and any you keep are never cleaned up.</p>
		</div>
		<table class="pb-table">
			<caption class="stu-sr-only">Publications, newest first</caption>
			<thead>
				<tr>
					<th scope="col">Version</th>
					<th scope="col">Status</th>
					<th scope="col">Published</th>
					<th scope="col" class="num">Pages</th>
					<th scope="col"><span class="stu-sr-only">Actions</span></th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="p in status.publications" :key="p.name">
					<td>
						<b class="pb-seq">#{{ p.seq }}</b>
						<span v-if="p.note" class="pb-row-note">{{ p.note }}</span>
						<span v-if="p.pinned" class="pb-pin"><StudioIcon name="Lock" :size="12" />Kept</span>
					</td>
					<td>
						<StudioBadge :tone="STATUS_TONE[p.status]" dot>{{ STATUS_LABEL[p.status] || p.status }}</StudioBadge>
						<span v-if="p.status === 'Failed' && p.error" class="pb-fail">{{ p.error }}</span>
					</td>
					<td class="pb-when">{{ p.published_by_name }}<span>{{ timeAgo(p.started_at) }}</span></td>
					<td class="num">{{ p.status === "Failed" ? "—" : p.route_count }}</td>
					<td class="pb-row-actions">
						<StudioButton v-if="['Live', 'Superseded'].includes(p.status)" size="sm" icon="Eye" @click="view(p)">View</StudioButton>
						<StudioButton v-if="p.can_rollback && status.can_publish" size="sm" icon="RotateCcw" @click="askRestore(p)">Restore</StudioButton>
						<StudioButton v-if="status.can_publish && ['Live', 'Superseded'].includes(p.status)" size="sm" variant="ghost" @click="togglePin(p)">{{ p.pinned ? "Unpin" : "Keep" }}</StudioButton>
					</td>
				</tr>
				<tr v-if="!status.publications.length">
					<td colspan="5" class="pb-none">No publications yet.</td>
				</tr>
			</tbody>
		</table>
		<StudioDialog :open="restore.open" title="Restore this version?" width="460px" @close="restore.open = false">
			<p class="pb-dialog-text" v-if="restore.pub">
				Publication #{{ restore.pub.seq }} becomes the live website straight away, exactly as it was published. Your drafts don't change, and the current
				version stays in the list so you can switch back.
			</p>
			<p v-if="restore.error" class="pb-dialog-error" role="alert"><StudioIcon name="CircleAlert" :size="15" />{{ restore.error }}</p>
			<template #footer>
				<StudioButton @click="restore.open = false">Cancel</StudioButton>
				<StudioButton variant="primary" :disabled="restore.busy" @click="confirmRestore">{{ restore.busy ? "Restoring…" : `Make #${restore.pub ? restore.pub.seq : ""} live` }}</StudioButton>
			</template>
		</StudioDialog>
	</div>
</template>

<style scoped>
.pb-history__head {
	padding: 18px 20px 14px;
}
.pb-history__head h2 {
	font-size: 18px;
	font-weight: 800;
	color: var(--stu-navy);
}
.pb-history__head p {
	margin-top: 4px;
	font-size: 13.5px;
	color: var(--stu-text-2);
}
.pb-table {
	width: 100%;
	border-collapse: collapse;
	font-size: 14px;
}
.pb-table th {
	text-align: left;
	padding: 10px 16px;
	font: 600 12px/1 var(--stu-font-ui);
	letter-spacing: 0.04em;
	text-transform: uppercase;
	color: var(--stu-text-2);
	background: #fbfcfd;
	border-top: 1px solid var(--stu-border);
	border-bottom: 1px solid var(--stu-border);
}
.pb-table td {
	padding: 12px 16px;
	border-bottom: 1px solid var(--stu-border);
	vertical-align: middle;
}
.pb-table tr:last-child td {
	border-bottom: 0;
}
.pb-table .num {
	text-align: right;
	font-variant-numeric: tabular-nums;
}
.pb-seq {
	color: var(--stu-navy);
}
.pb-row-note {
	margin-left: 8px;
	color: var(--stu-text-2);
}
.pb-pin {
	margin-left: 8px;
	display: inline-flex;
	gap: 4px;
	align-items: center;
	font-size: 12px;
	color: var(--stu-action);
	font-weight: 600;
}
.pb-fail {
	display: block;
	margin-top: 4px;
	max-width: 360px;
	font-size: 12.5px;
	color: var(--stu-error);
	line-height: 1.4;
}
.pb-when {
	font-size: 13px;
}
.pb-when span {
	display: block;
	color: var(--stu-text-2);
	font-size: 12.5px;
	margin-top: 2px;
}
.pb-row-actions {
	text-align: right;
	white-space: nowrap;
}
.pb-row-actions :deep(.stu-btn) {
	margin-left: 6px;
}
.pb-none {
	text-align: center;
	color: var(--stu-text-2);
	padding: 28px;
}
.pb-dialog-text {
	color: var(--stu-text-2);
	font-size: 14px;
	line-height: 1.6;
}
.pb-dialog-error {
	margin-top: 12px;
	display: flex;
	gap: 7px;
	color: var(--stu-error);
	font-size: 13px;
}
@media (max-width: 760px) {
	.pb-table thead {
		display: none;
	}
	.pb-table,
	.pb-table tbody,
	.pb-table tr,
	.pb-table td {
		display: block;
	}
	.pb-table tr {
		padding: 12px 14px;
		border-bottom: 1px solid var(--stu-border);
	}
	.pb-table td {
		border: 0;
		padding: 4px 0;
	}
	.pb-table .num {
		display: none;
	}
	.pb-row-actions {
		text-align: left;
		white-space: normal;
	}
	.pb-row-actions :deep(.stu-btn) {
		margin: 6px 6px 0 0;
	}
}
</style>
