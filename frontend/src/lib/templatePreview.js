// Addresses of a template's live preview (engine/template_preview.py).
export function previewUrl(template, page = "home") {
	return `/studio-preview/template/${encodeURIComponent(template)}?page=${encodeURIComponent(page)}`;
}

// Which template page an address inside the preview shows; null when it isn't a page of this template.
export function pageOf(template, location) {
	if (!location || location.pathname !== `/studio-preview/template/${encodeURIComponent(template)}`) return null;
	return new URLSearchParams(location.search).get("page") || "home";
}
