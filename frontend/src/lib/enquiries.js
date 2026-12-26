// Statuses and links for the Enquiries screen.
export const STATUSES = [
	{ value: "New", label: "New", tone: "brand" },
	{ value: "Contacted", label: "Contacted", tone: "info" },
	{ value: "Closed", label: "Closed", tone: "success" },
	{ value: "Spam", label: "Spam", tone: "neutral" },
];
export const toneOf = (status) => (STATUSES.find((s) => s.value === status) || {}).tone || "neutral";

export function replyLink(enquiry, website) {
	const subject = `Your message to ${website || "us"}`;
	const quoted = String(enquiry.message || "")
		.slice(0, 1000)
		.split("\n")
		.map((l) => `> ${l}`)
		.join("\r\n");
	const body = `Hello ${enquiry.full_name},\r\n\r\n\r\n\r\n${quoted}`;
	return `mailto:${encodeURIComponent(enquiry.email)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}

export const phoneLink = (phone) => `tel:${String(phone).replace(/[^\d+]/g, "")}`;

// Everything except spam, as the "All" tab shows.
export const totalOf = (counts) => counts.New + counts.Contacted + counts.Closed;

export const fileLink = (enquiry, file) => `/api/method/abenext_studio.api.enquiries.download_file?${new URLSearchParams({ name: enquiry.name, file: file.id })}`;
