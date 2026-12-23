"""Studio roles and capabilities (architecture decision D13).

Every permission decision the Studio shell shows is computed here, on the server.
The shell only hides what the server already refuses; it never grants anything.
"""

import frappe

STUDIO_ADMINISTRATOR = "Studio Administrator"
WEBSITE_DESIGNER = "Website Designer"
CONTENT_EDITOR = "Content Editor"
WEBSITE_PUBLISHER = "Website Publisher"
MEDIA_MANAGER = "Media Manager"
ANALYTICS_VIEWER = "Analytics Viewer"

# Order matters: it is the order roles are shown in the shell.
STUDIO_ROLES = (
	STUDIO_ADMINISTRATOR,
	WEBSITE_DESIGNER,
	CONTENT_EDITOR,
	WEBSITE_PUBLISHER,
	MEDIA_MANAGER,
	ANALYTICS_VIEWER,
)

ROLE_DESCRIPTIONS = {
	STUDIO_ADMINISTRATOR: "Full control of Abenext Studio: settings, roles, integrations, template packages and retention.",
	WEBSITE_DESIGNER: "Designs pages, sections, layout, style, motion, menus and the website theme.",
	CONTENT_EDITOR: "Edits text, images and business content without changing layout or design, and answers enquiries.",
	WEBSITE_PUBLISHER: "Publishes the website, rolls back publications and checks domains.",
	MEDIA_MANAGER: "Uploads, organises, replaces and archives media.",
	ANALYTICS_VIEWER: "Reads the website overview and enquiry counts.",
}

# capability -> roles that grant it. Studio Administrator grants everything.
CAPABILITIES = {
	"open_studio": STUDIO_ROLES,
	"edit_content": (STUDIO_ADMINISTRATOR, WEBSITE_DESIGNER, CONTENT_EDITOR),
	"design": (STUDIO_ADMINISTRATOR, WEBSITE_DESIGNER),
	"publish": (STUDIO_ADMINISTRATOR, WEBSITE_PUBLISHER),
	"manage_media": (STUDIO_ADMINISTRATOR, MEDIA_MANAGER, WEBSITE_DESIGNER, CONTENT_EDITOR),
	# replace, archive and delete images (Content Editors upload and describe them)
	"organise_media": (STUDIO_ADMINISTRATOR, MEDIA_MANAGER, WEBSITE_DESIGNER),
	"manage_templates": (STUDIO_ADMINISTRATOR, WEBSITE_DESIGNER),
	"manage_integrations": (STUDIO_ADMINISTRATOR,),
	"administer": (STUDIO_ADMINISTRATOR,),
	# visitors' messages hold personal details
	"manage_enquiries": (STUDIO_ADMINISTRATOR, CONTENT_EDITOR),
	# read clients' comments on the draft website, answer them and mark them done
	"manage_reviews": (STUDIO_ADMINISTRATOR, WEBSITE_DESIGNER, CONTENT_EDITOR, WEBSITE_PUBLISHER),
	# let people without a login see the drafts
	"share_drafts": (STUDIO_ADMINISTRATOR, WEBSITE_DESIGNER, WEBSITE_PUBLISHER),
	"view_analytics": (STUDIO_ADMINISTRATOR, ANALYTICS_VIEWER, WEBSITE_PUBLISHER),
}


def get_studio_roles(user: str | None = None) -> list[str]:
	"""Studio roles held by the user, in display order."""
	user = user or frappe.session.user
	if user == "Guest":
		return []
	held = set(frappe.get_roles(user))
	return [r for r in STUDIO_ROLES if r in held]


def get_capabilities(user: str | None = None) -> dict[str, bool]:
	roles = set(get_studio_roles(user))
	return {cap: bool(roles.intersection(granted)) for cap, granted in CAPABILITIES.items()}


def has_capability(capability: str, user: str | None = None) -> bool:
	if capability not in CAPABILITIES:
		raise ValueError(f"Unknown Studio capability: {capability}")
	return get_capabilities(user)[capability]


def require_capability(capability: str) -> None:
	"""Raise PermissionError unless the current user holds the capability. Guests always fail."""
	if frappe.session.user == "Guest":
		raise frappe.PermissionError(frappe._("Please log in to use Abenext Studio."))
	if not has_capability(capability):
		raise frappe.PermissionError(frappe._("You don't have permission to do this in Abenext Studio."))
