<script setup>
import { computed, onMounted, ref } from "vue";
import { call } from "@/lib/api";
import { boot, can, refreshBoot } from "@/lib/boot";
import { timeAgo } from "@/lib/format";
import StudioBadge from "@/components/StudioBadge.vue";
import StudioButton from "@/components/StudioButton.vue";
import StudioCard from "@/components/StudioCard.vue";
import StudioIcon from "@/components/StudioIcon.vue";

const loading = ref(true);
const error = ref("");
const overview = ref(null);

async function load() {
	loading.value = true;
	error.value = "";
	try {
		await refreshBoot();
		overview.value = boot.website.exists ? await call("abenext_studio.api.website.get_overview") : null;
	} catch (e) {
		error.value = e.message;
	} finally {
		loading.value = false;
	}
}
onMounted(load);

const firstName = computed(() => (boot.user.full_name || "").split(" ")[0] || "there");

const checks = computed(() => [
	{
		key: "installed",
		label: "Abenext Studio installed",
		detail: `Version ${boot.environment.studio_version} on Frappe ${boot.environment.frappe_version}`,
		state: "done",
	},
	{
		key: "access",
		label: "Your Studio access",
		detail: boot.roles.length ? boot.roles.join(", ") : "No Studio role",
		state: boot.roles.length ? "done" : "todo",
	},
	{
		key: "erpnext",
		label: "ERPNext",
		detail: boot.environment.erpnext_installed
			? "Detected. Integrations stay off until you turn them on."
			: "Not installed. Studio works without it.",
		state: boot.environment.erpnext_installed ? "done" : "optional",
	},
	{
		key: "website",
		label: "Your website",
		detail: boot.website.exists ? `${boot.website.website_name} (draft)` : "Not created yet",
		state: boot.website.exists ? "done" : "todo",
	},
]);
const site = computed(() => overview.value && overview.value.website);
const CHECK_ICON = { done: "Check", todo: "Info", later: "History" };
const CHECK_LABEL = { done: "Done", todo: "To do", later: "Coming later" };
const CHECK_TONE = { done: "success", todo: "warning", later: "neutral" };

const CHECK_LINK = { theme: "/branding", content: "/editor", navigation: "/menus", details: "/settings", publish: "/publish" };

const quick = [
	{ to: "/editor", icon: "PanelsTopLeft", title: "Edit website", text: "Text, images and layout, on the page itself" },
	{ to: "/pages", icon: "FileText", title: "Manage pages", text: "Pages, addresses and search settings" },
	{ to: "/branding", icon: "Palette", title: "Edit branding", text: "Logo, colours and fonts" },
	{ to: "/templates", icon: "LayoutGrid", title: "Explore templates", text: "Complete websites to start from" },
	{ to: "/media", icon: "Image", title: "Manage images", text: "Uploads, alt text and credits" },
];
</script>

<template>
	<div class="ov">
		<header class="ov-head">
			<div>
				<p class="stu-eyebrow">Your website</p>
				<h1>Good to see you, {{ firstName }}.</h1>
				<p class="ov-lead">Everything you need to create and manage your website, in one place.</p>
			</div>
		</header>

		<div class="ov-grid">
			<div v-if="site" class="ov-main">
			<StudioCard :padded="false" class="ov-site" tag="section" aria-labelledby="ov-site-title">
				<header class="ov-site__head">
					<div>
						<h2 id="ov-site-title">{{ site.website_name }}</h2>
						<p>
							<span class="stu-mono">{{ site.primary_domain }}</span> · {{ site.theme_name || "No theme" }}
						</p>
					</div>
					<StudioBadge tone="neutral" dot>{{ site.status }}</StudioBadge>
				</header>
				<div class="ov-site__preview" aria-hidden="true">
					<div class="ov-preview__win">
						<div class="ov-preview__bar"><i></i><i></i><i></i></div>
						<div class="ov-preview__nav"><b></b><span></span><span></span><span></span></div>
						<div class="ov-preview__hero">
							<div><em></em><strong></strong><strong class="short"></strong><span></span><u></u></div>
							<figure></figure>
						</div>
						<div class="ov-preview__cards"><i></i><i></i><i></i></div>
					</div>
					<p class="ov-preview__cap">Illustration</p>
				</div>
				<footer class="ov-site__foot">
					<span>
						{{ overview.counts.pages }} pages · {{ overview.counts.included_pages }} in the website ·
						{{ overview.counts.sections }} sections · edited by {{ site.modified_by_name }} {{ timeAgo(site.modified) }}
					</span>
					<StudioButton to="/pages" icon="FileText">Manage pages</StudioButton>
					<StudioButton to="/editor" variant="primary" icon="PanelsTopLeft">Edit website</StudioButton>
				</footer>
			</StudioCard>
			<StudioCard title="Studio status" subtitle="Live checks on this site" class="ov-status" aria-live="polite">
				<template #actions>
					<StudioButton size="sm" variant="ghost" :disabled="loading" @click="load">Refresh</StudioButton>
				</template>
				<div v-if="error" class="ov-error" role="alert">
					<StudioIcon name="CircleAlert" :size="18" />
					<div>
						<b>We couldn't load the latest status.</b>
						<p>{{ error }}</p>
					</div>
				</div>
				<ul v-if="loading" class="ov-checks" aria-busy="true" aria-label="Loading status">
					<li v-for="n in 4" :key="n" class="ov-check">
						<span class="stu-skeleton" style="width: 22px; height: 22px; border-radius: 50%"></span>
						<div style="flex: 1">
							<span class="stu-skeleton" style="width: 55%; height: 12px"></span>
							<span class="stu-skeleton" style="width: 80%; height: 10px; margin-top: 8px"></span>
						</div>
					</li>
				</ul>
				<ul v-else class="ov-checks">
					<li v-for="c in checks" :key="c.key" class="ov-check" :class="`is-${c.state}`">
						<span class="ov-check__icon">
							<StudioIcon :name="c.state === 'done' ? 'Check' : 'Info'" :size="14" :stroke-width="2.4" />
						</span>
						<div>
							<b>{{ c.label }}</b>
							<p>{{ c.detail }}</p>
						</div>
						<StudioBadge :tone="c.state === 'done' ? 'success' : c.state === 'optional' ? 'neutral' : 'warning'">
							{{ c.state === "done" ? "Ready" : c.state === "optional" ? "Optional" : "To do" }}
						</StudioBadge>
					</li>
				</ul>
			</StudioCard>
			</div>

			<StudioCard v-else-if="!loading || !boot.website.exists" :padded="false" class="ov-welcome" tag="section" aria-labelledby="ov-welcome-title">
				<div class="ov-welcome__body">
					<div class="ov-welcome__text">
						<StudioBadge tone="neutral" dot>No website yet</StudioBadge>
						<h2 id="ov-welcome-title">Beautiful websites. <span>Connected businesses.</span></h2>
						<p>
							Start from a professionally designed template, make it yours, bring it to life with motion, and connect the
							business systems you already use.
						</p>
						<div class="ov-welcome__actions">
							<StudioButton v-if="can('administer')" to="/start" variant="primary" icon="WandSparkles">Create my website</StudioButton>
							<StudioButton to="/templates" :variant="can('administer') ? 'secondary' : 'primary'" icon="LayoutGrid">Explore templates</StudioButton>
						</div>
					</div>
					<div class="ov-preview" aria-hidden="true">
						<div class="ov-preview__win">
							<div class="ov-preview__bar"><i></i><i></i><i></i></div>
							<div class="ov-preview__nav"><b></b><span></span><span></span><span></span></div>
							<div class="ov-preview__hero">
								<div>
									<em></em>
									<strong></strong>
									<strong class="short"></strong>
									<span></span>
									<u></u>
								</div>
								<figure></figure>
							</div>
							<div class="ov-preview__cards"><i></i><i></i><i></i></div>
						</div>
						<div class="ov-preview__toast">
							<span><StudioIcon name="Sparkles" :size="16" /></span>
							<div><b>Designed to move.</b><small>Reusable motion, built in.</small></div>
						</div>
						<p class="ov-preview__cap">Illustration</p>
					</div>
				</div>
			</StudioCard>

			<div class="ov-side">
			<StudioCard v-if="overview && overview.checklist" title="Launch checklist" subtitle="Worked out from your website's real state" class="ov-launch">
				<ul class="ov-checks">
					<li v-for="c in overview.checklist" :key="c.key" class="ov-check" :class="`is-${c.state}`">
						<span class="ov-check__icon"><StudioIcon :name="CHECK_ICON[c.state]" :size="14" :stroke-width="2.4" /></span>
						<div>
							<b><RouterLink v-if="CHECK_LINK[c.key]" :to="CHECK_LINK[c.key]">{{ c.label }}</RouterLink><template v-else>{{ c.label }}</template></b>
							<p>{{ c.detail }}</p>
						</div>
						<StudioBadge :tone="CHECK_TONE[c.state]">{{ CHECK_LABEL[c.state] }}</StudioBadge>
					</li>
				</ul>
			</StudioCard>
			<StudioCard v-if="overview && overview.enquiries" title="Enquiries" class="ov-analytics">
				<p class="ov-analytics__text">
					<b>{{ overview.enquiries.new }} new</b>, {{ overview.enquiries.recent }} in the last 30 days.
					<RouterLink v-if="can('manage_enquiries')" to="/enquiries">Open enquiries</RouterLink>
				</p>
			</StudioCard>
			<StudioCard v-if="overview && overview.analytics" title="Analytics" class="ov-analytics">
				<p v-if="overview.analytics.configured" class="ov-analytics__text">
					<b>{{ overview.analytics.provider }}</b> is set up.
					<a v-if="overview.analytics.report_url" :href="overview.analytics.report_url" target="_blank" rel="noopener noreferrer">Open reports <StudioIcon name="ExternalLink" :size="13" /></a>
				</p>
				<p v-else class="ov-analytics__text">Analytics not set up. <RouterLink to="/integrations">Set up</RouterLink></p>
			</StudioCard>
			<StudioCard v-if="!site" title="Studio status" subtitle="Live checks on this site" class="ov-status" aria-live="polite">
				<template #actions>
					<StudioButton size="sm" variant="ghost" :disabled="loading" @click="load">Refresh</StudioButton>
				</template>
				<div v-if="error" class="ov-error" role="alert">
					<StudioIcon name="CircleAlert" :size="18" />
					<div>
						<b>We couldn't load the latest status.</b>
						<p>{{ error }}</p>
					</div>
				</div>
				<ul v-if="loading" class="ov-checks" aria-busy="true" aria-label="Loading status">
					<li v-for="n in 4" :key="n" class="ov-check">
						<span class="stu-skeleton" style="width: 22px; height: 22px; border-radius: 50%"></span>
						<div style="flex: 1">
							<span class="stu-skeleton" style="width: 55%; height: 12px"></span>
							<span class="stu-skeleton" style="width: 80%; height: 10px; margin-top: 8px"></span>
						</div>
					</li>
				</ul>
				<ul v-else class="ov-checks">
					<li v-for="c in checks" :key="c.key" class="ov-check" :class="`is-${c.state}`">
						<span class="ov-check__icon">
							<StudioIcon :name="c.state === 'done' ? 'Check' : 'Info'" :size="14" :stroke-width="2.4" />
						</span>
						<div>
							<b>{{ c.label }}</b>
							<p>{{ c.detail }}</p>
						</div>
						<StudioBadge :tone="c.state === 'done' ? 'success' : c.state === 'optional' ? 'neutral' : 'warning'">
							{{ c.state === "done" ? "Ready" : c.state === "optional" ? "Optional" : "To do" }}
						</StudioBadge>
					</li>
				</ul>
			</StudioCard>
			</div>
		</div>

		<section class="ov-quick" aria-labelledby="ov-quick-title">
			<h2 id="ov-quick-title">Quick actions</h2>
			<ul role="list">
				<li v-for="q in quick" :key="q.to">
					<router-link :to="q.to" class="ov-quick__card">
						<span class="ov-quick__icon"><StudioIcon :name="q.icon" :size="20" /></span>
						<b>{{ q.title }}</b>
						<small>{{ q.text }}</small>
						<span class="ov-quick__go">Open <StudioIcon name="ArrowRight" :size="15" /></span>
					</router-link>
				</li>
			</ul>
		</section>
	</div>
</template>

<style scoped>
.ov-head h1 {
	margin-top: 12px;
	font-size: var(--stu-title-page);
	font-weight: 800;
	letter-spacing: -0.03em;
}
.ov-lead {
	margin-top: 8px;
	font-size: 16px;
	color: var(--stu-text-2);
}
.ov-grid {
	margin-top: 32px;
	display: grid;
	grid-template-columns: minmax(0, 1.75fr) minmax(300px, 1fr);
	gap: 20px;
	align-items: start;
}
.ov-main {
	display: flex;
	flex-direction: column;
	gap: 20px;
	min-width: 0;
}
.ov-side {
	display: flex;
	flex-direction: column;
	gap: 20px;
	min-width: 0;
}
.ov-site__head {
	display: flex;
	justify-content: space-between;
	align-items: flex-start;
	gap: 16px;
	padding: 22px 24px 18px;
}
.ov-site__head h2 {
	font-size: 22px;
	font-weight: 800;
}
.ov-site__head p {
	margin-top: 4px;
	font-size: 13.5px;
	color: var(--stu-text-2);
}
.ov-site__preview {
	position: relative;
	padding: 26px 40px 44px;
	background:
		radial-gradient(260px 180px at 90% 95%, rgba(242, 17, 92, 0.1), transparent 70%),
		linear-gradient(160deg, #faf5f8, #f3f5f9);
	border-top: 1px solid var(--stu-border);
	border-bottom: 1px solid var(--stu-border);
}
.ov-site__preview .ov-preview__win {
	max-width: 620px;
	margin: 0 auto;
}
.ov-site__foot {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 16px;
	flex-wrap: wrap;
	padding: 16px 24px;
	font-size: 13px;
	color: var(--stu-text-2);
}
.ov-check.is-later .ov-check__icon {
	background: var(--stu-frost);
	color: var(--stu-text-2);
}
.ov-welcome__body {
	display: grid;
	grid-template-columns: minmax(0, 1.12fr) minmax(0, 0.88fr);
	min-height: 360px;
}
.ov-welcome__text {
	padding: 30px 28px 28px;
	display: flex;
	flex-direction: column;
	align-items: flex-start;
}
.ov-welcome__text h2 {
	margin-top: 18px;
	font-size: 28px;
	font-weight: 800;
	letter-spacing: -0.03em;
	line-height: 1.1;
}
.ov-welcome__text h2 span {
	color: var(--stu-action);
}
.ov-welcome__text > p {
	margin-top: 14px;
	color: var(--stu-text-2);
	font-size: 15px;
	line-height: 1.6;
}
.ov-welcome__actions {
	margin-top: 22px;
	display: flex;
	gap: 10px;
	flex-wrap: wrap;
}
.ov-note {
	margin-top: 14px;
	display: flex;
	gap: 7px;
	align-items: flex-start;
	font-size: 13px;
	color: var(--stu-text-2);
	line-height: 1.5;
}
.ov-note :deep(svg) {
	flex: none;
	margin-top: 2px;
}

/* abstract website illustration (no real content) */
.ov-preview {
	position: relative;
	background:
		radial-gradient(260px 180px at 90% 95%, rgba(242, 17, 92, 0.12), transparent 70%),
		linear-gradient(160deg, #faf5f8, #f3f5f9);
	border-left: 1px solid var(--stu-border);
	padding: 30px 26px;
	display: flex;
	align-items: center;
}
.ov-preview__win {
	width: 100%;
	background: #fff;
	border: 1px solid var(--stu-border);
	border-radius: 12px;
	box-shadow: var(--stu-shadow-md);
	overflow: hidden;
}
.ov-preview__bar {
	display: flex;
	gap: 5px;
	padding: 8px 10px;
	background: var(--stu-frost);
	border-bottom: 1px solid var(--stu-border);
}
.ov-preview__bar i {
	width: 7px;
	height: 7px;
	border-radius: 50%;
	background: #d5dce6;
}
.ov-preview__nav {
	display: flex;
	align-items: center;
	gap: 8px;
	padding: 10px 12px;
}
.ov-preview__nav b {
	width: 42px;
	height: 8px;
	border-radius: 4px;
	background: #1f3a2e;
	margin-right: auto;
}
.ov-preview__nav span {
	width: 22px;
	height: 5px;
	border-radius: 3px;
	background: #d5dce6;
}
.ov-preview__hero {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 10px;
	padding: 10px 12px 12px;
	background: #f6f7f3;
}
.ov-preview__hero div {
	display: flex;
	flex-direction: column;
	gap: 5px;
	padding-top: 10px;
}
.ov-preview__hero em {
	width: 40%;
	height: 4px;
	border-radius: 2px;
	background: #b9c4b5;
}
.ov-preview__hero strong {
	height: 10px;
	border-radius: 4px;
	background: #1f3a2e;
}
.ov-preview__hero strong.short {
	width: 70%;
}
.ov-preview__hero span {
	width: 80%;
	height: 4px;
	border-radius: 2px;
	background: #ccd3cc;
	margin-top: 4px;
}
.ov-preview__hero u {
	width: 44px;
	height: 12px;
	border-radius: 3px;
	background: #1f3a2e;
	margin-top: 4px;
}
.ov-preview__hero figure {
	margin: 0;
	min-height: 86px;
	border-radius: 6px;
	background:
		repeating-linear-gradient(90deg, rgba(242, 17, 92, 0.25) 0 6px, transparent 6px 14px) 0 70% / 100% 22% no-repeat,
		linear-gradient(160deg, #dfe6ee, #c9d3df);
}
.ov-preview__cards {
	display: grid;
	grid-template-columns: repeat(3, 1fr);
	gap: 6px;
	padding: 10px 12px 12px;
}
.ov-preview__cards i {
	height: 24px;
	border-radius: 4px;
	background: var(--stu-frost);
	border: 1px solid var(--stu-border);
}
.ov-preview__toast {
	position: absolute;
	left: 10px;
	bottom: 34px;
	display: flex;
	align-items: center;
	gap: 10px;
	padding: 10px 14px 10px 10px;
	background: #fff;
	border: 1px solid var(--stu-border);
	border-radius: 12px;
	box-shadow: var(--stu-shadow-md);
	animation: ov-float 6s ease-in-out infinite;
}
.ov-preview__toast > span {
	width: 32px;
	height: 32px;
	display: grid;
	place-items: center;
	border-radius: 9px;
	background: var(--stu-tint);
	color: var(--stu-action);
}
.ov-preview__toast b {
	display: block;
	font-size: 13px;
}
.ov-preview__toast small {
	display: block;
	font-size: 12px;
	color: var(--stu-text-2);
}
.ov-preview__cap {
	position: absolute;
	right: 26px;
	bottom: 12px;
	font-size: 12px;
	color: var(--stu-text-2);
}
@keyframes ov-float {
	50% {
		transform: translateY(-5px);
	}
}

.ov-error {
	display: flex;
	gap: 10px;
	padding: 12px;
	margin-bottom: 12px;
	border-radius: 10px;
	background: var(--stu-error-bg);
	color: var(--stu-error);
}
.ov-error p {
	color: var(--stu-navy);
	font-size: 13px;
	margin-top: 2px;
}
.ov-checks {
	list-style: none;
	margin: 0;
	padding: 0;
}
.ov-check {
	display: grid;
	grid-template-columns: auto minmax(0, 1fr) auto;
	gap: 12px;
	align-items: center;
	padding: 13px 0;
}
.ov-check + .ov-check {
	border-top: 1px solid var(--stu-border);
}
.ov-check b {
	display: block;
	font-size: 14px;
	font-weight: 600;
}
.ov-check p {
	margin-top: 2px;
	font-size: 13px;
	color: var(--stu-text-2);
	overflow-wrap: anywhere;
}
.ov-check__icon {
	width: 22px;
	height: 22px;
	display: grid;
	place-items: center;
	border-radius: 50%;
	background: var(--stu-frost);
	color: var(--stu-text-2);
}
.ov-check.is-done .ov-check__icon {
	background: var(--stu-success-bg);
	color: var(--stu-success);
}
.ov-check.is-todo .ov-check__icon {
	background: var(--stu-warning-bg);
	color: var(--stu-warning);
}

.ov-quick {
	margin-top: 40px;
}
.ov-quick h2 {
	font-size: var(--stu-title-section);
	font-weight: 800;
}
.ov-quick ul {
	list-style: none;
	margin: 16px 0 0;
	padding: 0;
	display: grid;
	grid-template-columns: repeat(4, minmax(0, 1fr));
	gap: 16px;
}
.ov-quick__card {
	display: flex;
	flex-direction: column;
	gap: 4px;
	height: 100%;
	padding: 20px 20px 18px;
	background: var(--stu-canvas);
	border: 1px solid var(--stu-border);
	border-radius: var(--stu-radius-card);
	text-decoration: none;
	color: var(--stu-navy);
	transition:
		border-color var(--stu-fast) ease,
		box-shadow var(--stu-fast) ease,
		transform var(--stu-fast) ease;
}
.ov-quick__card:hover {
	border-color: var(--stu-tint-strong);
	box-shadow: var(--stu-shadow-md);
	transform: translateY(-2px);
}
.ov-quick__icon {
	width: 40px;
	height: 40px;
	display: grid;
	place-items: center;
	border-radius: 11px;
	background: var(--stu-tint);
	color: var(--stu-action);
	margin-bottom: 14px;
}
.ov-quick__card b {
	font: 700 17px/1.3 var(--stu-font-heading);
}
.ov-quick__card small {
	font-size: 13px;
	color: var(--stu-text-2);
	flex: 1;
}
.ov-quick__go {
	margin-top: 12px;
	display: inline-flex;
	align-items: center;
	gap: 6px;
	font-size: 13px;
	font-weight: 600;
	color: var(--stu-action);
}

@media (max-width: 1180px) {
	.ov-grid {
		grid-template-columns: 1fr;
	}
	.ov-quick ul {
		grid-template-columns: repeat(2, minmax(0, 1fr));
	}
}
@media (max-width: 760px) {
	.ov-main {
	display: flex;
	flex-direction: column;
	gap: 20px;
	min-width: 0;
}
.ov-side {
	display: flex;
	flex-direction: column;
	gap: 20px;
	min-width: 0;
}
.ov-site__head {
	display: flex;
	justify-content: space-between;
	align-items: flex-start;
	gap: 16px;
	padding: 22px 24px 18px;
}
.ov-site__head h2 {
	font-size: 22px;
	font-weight: 800;
}
.ov-site__head p {
	margin-top: 4px;
	font-size: 13.5px;
	color: var(--stu-text-2);
}
.ov-site__preview {
	position: relative;
	padding: 26px 40px 44px;
	background:
		radial-gradient(260px 180px at 90% 95%, rgba(242, 17, 92, 0.1), transparent 70%),
		linear-gradient(160deg, #faf5f8, #f3f5f9);
	border-top: 1px solid var(--stu-border);
	border-bottom: 1px solid var(--stu-border);
}
.ov-site__preview .ov-preview__win {
	max-width: 620px;
	margin: 0 auto;
}
.ov-site__foot {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 16px;
	flex-wrap: wrap;
	padding: 16px 24px;
	font-size: 13px;
	color: var(--stu-text-2);
}
.ov-check.is-later .ov-check__icon {
	background: var(--stu-frost);
	color: var(--stu-text-2);
}
.ov-welcome__body {
		grid-template-columns: 1fr;
	}
	.ov-preview {
		border-left: 0;
		border-top: 1px solid var(--stu-border);
		min-height: 260px;
	}
	.ov-head h1 {
		font-size: 28px;
	}
}
@media (max-width: 480px) {
	.ov-quick ul {
		grid-template-columns: 1fr;
	}
}
@media (prefers-reduced-motion: reduce) {
	.ov-preview__toast {
		animation: none;
	}
}
.ov-analytics__text {
	margin: 0;
	font-size: 14px;
	color: var(--stu-text-2);
}
.ov-analytics__text a {
	display: inline-flex;
	align-items: center;
	gap: 4px;
	margin-left: 6px;
	font-weight: 600;
}
</style>
