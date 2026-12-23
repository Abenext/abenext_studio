// The Settings form: which fields it holds and what changed since it was loaded.
export const WEBSITE_FIELDS = ["website_name", "language", "company_name", "tagline", "country", "contact_email", "contact_phone", "whatsapp", "address", "title_suffix", "primary_domain"];

export function websiteForm(website) {
	const form = Object.fromEntries(WEBSITE_FIELDS.map((f) => [f, website[f] || ""]));
	form.social_links = (website.social_links || []).map((l) => ({ ...l }));
	return form;
}

export function changedFields(form, saved) {
	const out = {};
	for (const key of Object.keys(form)) {
		if (JSON.stringify(form[key]) !== JSON.stringify(saved[key])) out[key] = form[key];
	}
	return out;
}

// The first network without a link, so a new row starts with something useful.
export function nextNetwork(networks, links) {
	return networks.find((n) => !links.some((l) => l.network === n)) || "Other";
}
