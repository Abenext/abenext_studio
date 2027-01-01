app_name = "abenext_studio"
app_title = "Abenext Studio"
app_publisher = "Abenext"
app_description = "Premium, animated websites managed from Frappe. Beautiful websites. Connected businesses."
app_email = "dev@abenext.com"
app_license = "Proprietary"
required_apps = ["frappe"]

# The Studio shell is a single-page app at /studio. Every sub-route is served by the same entry page,
# which checks the session and roles on the server before anything is sent to the browser.
website_route_rules = [
	{"from_route": "/studio/<path:app_path>", "to_route": "studio"},
	{"from_route": "/studio-signup/<token>", "to_route": "studio-signup"},
	{"from_route": "/studio-invite/<token>", "to_route": "studio-invite"},
]

before_install = "abenext_studio.install.ensure_roles"
after_install = "abenext_studio.install.after_install"

add_to_apps_screen = [
	{
		"name": "abenext_studio",
		"logo": "/assets/abenext_studio/images/studio-mark.svg",
		"title": "Abenext Studio",
		"route": "/studio",
		"has_permission": "abenext_studio.api.shell.has_app_permission",
	}
]

# Draft previews (/studio-preview/...) for signed-in Studio users; see engine/runtime.py.
# Clients see the draft through a private link (/studio-review/...); see engine/review.py.
# The published website (live publication's routes only) is served by StudioPublicRenderer.
page_renderer = [
	"abenext_studio.engine.public_runtime.StudioPausedRenderer",
	"abenext_studio.engine.runtime.StudioPreviewRenderer",
	"abenext_studio.engine.review.StudioReviewRenderer",
	"abenext_studio.engine.public_runtime.StudioPublicRenderer",
]

# Daily clean-up of old publications and unreferenced public files (keeps live, pinned, recent).
# Hourly: renews the licence's signed entitlement when it's due (every six hours).
scheduler_events = {
	"daily": ["abenext_studio.engine.retention.daily", "abenext_studio.engine.signup.purge", "abenext_studio.engine.customers.daily", "abenext_studio.engine.ai.purge", "abenext_studio.engine.accounts.daily", "abenext_studio.engine.lapse.daily", "abenext_studio.engine.helper.purge"],
	"hourly": ["abenext_studio.licensing.licence.scheduled_refresh", "abenext_studio.engine.own_domain.watch"],
}

# Generated collection DocTypes have no controller of their own (architecture §11.1): one hook validates
# their records. It returns at once for every other DocType.
doc_events = {
	"*": {
		"validate": "abenext_studio.engine.content.on_record_validate",
		"on_trash": "abenext_studio.engine.content.on_record_trash",
	},
	"Item": {"after_rename": "abenext_studio.engine.erp_products.item_renamed"},
}

# Rebuild the component and animation registries after `bench clear-cache`.
clear_cache = "abenext_studio.engine.registry.clear_registry"

# Tests run with a licence signed by a key made for that run (tests/licence_for_tests.py).
before_tests = "abenext_studio.tests.licence_for_tests.use_active_licence"
