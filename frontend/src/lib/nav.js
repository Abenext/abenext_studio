// Studio information architecture (docs/design/ui-ux.md §IA). `status` is the real build state of each
// area, so the shell can say honestly what is and isn't available yet.
export const NAV_GROUPS = [
	{
		label: "Workspace",
		items: [
			{ key: "overview", label: "Overview", icon: "LayoutDashboard", path: "/", status: "ready" },
			{ key: "pages", label: "Pages", icon: "FileText", path: "/pages", status: "planned", milestone: "1.2", capability: "edit_content" },
			{ key: "editor", label: "Visual editor", icon: "PanelsTopLeft", path: "/editor", status: "planned", milestone: "Phase 2", capability: "edit_content" },
			{ key: "templates", label: "Templates", icon: "LayoutGrid", path: "/templates", status: "planned", milestone: "1.6", capability: "manage_templates" },
		],
	},
	{
		label: "Design & content",
		items: [
			{ key: "branding", label: "Branding", icon: "Palette", path: "/branding", status: "planned", milestone: "1.2", capability: "design" },
			{ key: "content", label: "Content", icon: "Database", path: "/content", status: "planned", milestone: "1.5", capability: "edit_content" },
			{ key: "media", label: "Media library", icon: "Image", path: "/media", status: "planned", milestone: "1.5", capability: "manage_media" },
			{ key: "motion", label: "Motion", icon: "Sparkles", path: "/motion", status: "planned", milestone: "1.3", capability: "design" },
		],
	},
	{
		label: "Manage",
		items: [
			{ key: "integrations", label: "Integrations", icon: "Plug", path: "/integrations", status: "planned", milestone: "Phase 2", capability: "manage_integrations" },
			{ key: "publish", label: "Publish & domains", icon: "Globe", path: "/publish", status: "planned", milestone: "1.4", capability: "publish" },
			{ key: "revisions", label: "Revision history", icon: "History", path: "/revisions", status: "planned", milestone: "1.4", capability: "edit_content" },
			{ key: "access", label: "Access & roles", icon: "ShieldCheck", path: "/access", status: "ready" },
		],
	},
];

export const NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export function findNavItem(key) {
	return NAV_ITEMS.find((i) => i.key === key) || null;
}
