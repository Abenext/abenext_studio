import { createRouter, createWebHistory } from "vue-router";
import { NAV_GROUPS } from "./lib/nav";
import OverviewView from "./views/OverviewView.vue";

const AccessView = () => import("./views/AccessView.vue");
const PagesView = () => import("./views/PagesView.vue");
const MotionView = () => import("./views/MotionView.vue");
const PublishView = () => import("./views/PublishView.vue");
const MediaView = () => import("./views/MediaView.vue");
const ContentView = () => import("./views/ContentView.vue");
const LicenceView = () => import("./views/LicenceView.vue");
const TemplatesView = () => import("./views/TemplatesView.vue");

const EditorIndexView = () => import("./views/EditorIndexView.vue");
const EditorView = () => import("./views/EditorView.vue");

const MenusView = () => import("./views/MenusView.vue");

const BrandingView = () => import("./views/BrandingView.vue");

const EnquiriesView = () => import("./views/EnquiriesView.vue");
const IntegrationsView = () => import("./views/IntegrationsView.vue");
const ReviewsView = () => import("./views/ReviewsView.vue");
const RevisionsView = () => import("./views/RevisionsView.vue");
const SettingsView = () => import("./views/SettingsView.vue");

const CustomersView = () => import("./views/CustomersView.vue");

const VIEWS = { customers: CustomersView, licence: LicenceView, reviews: ReviewsView, enquiries: EnquiriesView, integrations: IntegrationsView, revisions: RevisionsView, settings: SettingsView, branding: BrandingView, menus: MenusView, editor: EditorIndexView, access: AccessView, pages: PagesView, motion: MotionView, publish: PublishView, media: MediaView, content: ContentView, templates: TemplatesView };
const NotFoundView = () => import("./views/NotFoundView.vue");

const routes = [{ path: "/", name: "overview", component: OverviewView, meta: { title: "Overview" } }];
for (const group of NAV_GROUPS) {
	for (const item of group.items) {
		if (item.key === "overview") continue;
		routes.push({
			path: item.path,
			name: item.key,
			component: VIEWS[item.key],
			meta: { title: item.label, area: item.key, group: group.label },
		});
	}
}
routes.push({ path: "/start", name: "start", component: () => import("./views/StartView.vue"), meta: { title: "Create your website" } });
// The editor fills the screen, without the shell's menu.
routes.push({ path: "/editor/:page", name: "editor-page", component: EditorView, props: true, meta: { title: "Visual editor", full: true } });
routes.push({ path: "/:pathMatch(.*)*", name: "not-found", component: NotFoundView, meta: { title: "Not found" } });

export const router = createRouter({
	history: createWebHistory("/studio/"),
	routes,
	scrollBehavior: () => ({ top: 0 }),
});

router.afterEach((to) => {
	document.title = `${to.meta.title || "Studio"} · Abenext Studio`;
	// Move focus to the page content after navigation so keyboard and screen reader users land in the right place.
	requestAnimationFrame(() => {
		const main = document.getElementById("stu-main");
		if (main && document.activeElement && document.activeElement !== document.body && !main.contains(document.activeElement)) {
			if (!document.querySelector(".stu-nav.is-mobile.is-open")) main.focus({ preventScroll: true });
		}
	});
});
