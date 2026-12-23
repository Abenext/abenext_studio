// Steps and helpers of the start wizard.
export const STEPS = [
	{ key: "template", label: "Template", title: "Choose a template", lead: "A complete website with sample content, ready to make your own." },
	{ key: "business", label: "Business", title: "Tell us about the business", lead: "This appears on the website. You can change everything later." },
	{ key: "look", label: "Look", title: "Make it yours", lead: "Add the logo and one colour. Studio works out the rest, so text stays easy to read." },
	{ key: "parts", label: "Parts", title: "What should the website have?", lead: "Turn off what you don't need. Menus and buttons follow." },
	{ key: "review", label: "Review", title: "Ready to create", lead: "This makes a draft. Nothing is public until you publish." },
];
export const COLOURS = ["#1d4ed8", "#0f766e", "#15803d", "#b45309", "#c2410c", "#be123c", "#7e22ce", "#334155"];

export const stepIndex = (key) => Math.max(0, STEPS.findIndex((s) => s.key === key));

const PREVIEW = "/studio-preview/start/draft";
export const previewUrl = (page, version) => `${PREVIEW}?page=${encodeURIComponent(page)}&v=${version}`;

// The page an address inside the preview shows, or null when it isn't part of the preview.
export function previewPage(location) {
	if (!location || location.pathname !== PREVIEW) return null;
	return new URLSearchParams(location.search).get("page") || "home";
}

// The form's answers, with every field present so inputs have something to show.
export function toForm(data, defaults = {}) {
	return {
		business: { language: "English", name: "", tagline: "", description: "", country: defaults.country || "", email: "", phone: "", whatsapp: "", address: "", ...(data.business || {}) },
		template: { id: null, ...(data.template || {}) },
		look: { brand: null, heading: null, body: null, logo: null, logo_on_dark: null, ...(data.look || {}) },
		parts: { off: [...((data.parts || {}).off || [])] },
	};
}
export function togglePart(off, key, on) {
	const rest = off.filter((k) => k !== key);
	return on ? rest : [...rest, key];
}
