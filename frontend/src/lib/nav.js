// Studio information architecture (docs/design/ui-ux.md §IA). An area is added here
// once it works.
export const NAV_GROUPS = [
	{
		label: "Workspace",
		items: [
			{ key: "overview", label: "Overview", icon: "LayoutDashboard", path: "/" },
			{ key: "pages", label: "Pages", icon: "FileText", path: "/pages" },
			{ key: "editor", label: "Visual editor", icon: "PanelsTopLeft", path: "/editor", capability: "edit_content" },
			{ key: "enquiries", label: "Enquiries", icon: "Mail", path: "/enquiries", capability: "manage_enquiries", badge: "enquiries_new" },
			{ key: "templates", label: "Templates", icon: "LayoutGrid", path: "/templates", capability: "manage_templates" },
		],
	},
	{
		label: "Design & content",
		items: [
			{ key: "branding", label: "Branding", icon: "Palette", path: "/branding", capability: "design" },
			{ key: "menus", label: "Menus", icon: "Menu", path: "/menus", capability: "design" },
			{ key: "content", label: "Content", icon: "Database", path: "/content", capability: "edit_content" },
			{ key: "media", label: "Media library", icon: "Image", path: "/media", capability: "manage_media" },
			{ key: "motion", label: "Motion", icon: "Sparkles", path: "/motion", capability: "design" },
		],
	},
	{
		label: "Manage",
		items: [
			{ key: "integrations", label: "Integrations", icon: "Plug", path: "/integrations", capability: "manage_integrations" },
			{ key: "reviews", label: "Client review", icon: "MessageCircle", path: "/reviews", capability: "manage_reviews", badge: "reviews_open" },
			{ key: "publish", label: "Publish & domains", icon: "Globe", path: "/publish" },
			{ key: "revisions", label: "Revision history", icon: "History", path: "/revisions", capability: "edit_content" },
			// only on the site where customers sign up, for the server's owner
			{ key: "customers", label: "Customers", icon: "Store", path: "/customers", only: "customers" },
			{ key: "licence", label: "Licence", icon: "KeyRound", path: "/licence" },
			{ key: "access", label: "Access & roles", icon: "ShieldCheck", path: "/access" },
			{ key: "settings", label: "Settings", icon: "Settings", path: "/settings", capability: "edit_content" },
		],
	},
];

export const NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

// The groups with the areas this site has.
export function navGroups(boot) {
	return NAV_GROUPS.map((g) => ({ ...g, items: g.items.filter((i) => !i.only || boot[i.only]) }));
}

export function findNavItem(key) {
	return NAV_ITEMS.find((i) => i.key === key) || null;
}
