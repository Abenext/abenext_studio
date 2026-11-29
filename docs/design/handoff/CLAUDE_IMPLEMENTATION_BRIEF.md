# Claude — Abenext Studio Phase 0B / Architecture v0.2 and UI Handoff

## Objective

Build Abenext Studio (`abenext_studio`) as an independent, reusable Frappe website creation product, not a bespoke CMS permanently tied to Abenext. Customers should be able to install the application, select a premium template, personalize it, manage content and design through the UI, connect approved ERPNext workflows and publish under their own domain. Continue adding templates, components and motion packs over time. Abenext.com is the first implementation; a substantially different website, Design 360 T-shirts (Canvas), is the second validation milestone. Forge (manufacturing) is a subsequent template. Do not promise functionality or commercial availability that has not been implemented.

Read the attached original Phase 0 architecture v0.1, the product UI/UX specification, the 17 numbered screenshots and the offline HTML prototype. These are the visual and interaction baseline for our product. Preserve the established Abenext logo, palette and public website. The prototype is a design reference; adapt its patterns to the real Frappe architecture rather than shipping its mock state or hard-coded sample data.

## 1. Architecture approval and conditions

The overall architecture is approved in principle, subject to a v0.2 revision. Record the following decision outcomes:

| Decision | Direction |
|---|---|
| D1 | Independent section-based engine; no mandatory Frappe Builder dependency. Reuse MIT-licensed code only where appropriate and verified. |
| D2 | Independent `abenext_studio` app; Frappe required, ERPNext optional. |
| D3 | Generated custom collection DocTypes, subject to strict schema, namespace and migration safeguards. |
| D4 | Reuse existing vanilla motion architecture initially; no GSAP dependency unless later reviewed. |
| D5 | Vue 3 + frappe-ui for authenticated UI only, subject to exact version compatibility and licence review. Evaluate immersive Desk Page or authenticated standalone shell. |
| D6 | One website per Frappe site in v1. Separate external customer databases/sites. |
| D7 | Isolated local v15 development bench and staging; do not develop on shared production bench. |
| D8 | Private repository during development; decide commercial licensing before external distribution. |
| D9 | Maintain dependency, asset and client permission register; remove private/customer-specific material from redistributed templates. |
| D10 | Prefer migration to a clean dedicated production bench, subject to explicit approval and operational plan. |

Do not change the existing live website, shared production bench, ERPNext core, routing, DNS or customer data during this design phase. Provide an actual migration and rollback plan for approval before implementation/cutover.

## 2. Premium Studio UI — mandatory product direction

The normal Frappe workspace remains for administration and technical configuration. Clicking Open Studio should open a dedicated, immersive authenticated application shell, not a series of standard ERP transaction forms. Use the attached screenshots as the direction and review them visually against the real implementation. Use Manrope headings, Inter interface text, IBM Plex Mono technical labels and the original approved Abenext logo. White and frost surfaces, navy typography, restrained accessible pink accents, thin borders, modest radii and shadows. Avoid oversized empty cards, ornamental statistics, excessive gradients, flashy app-shell motion and unnecessary dialogs.

The UI must provide a large live canvas, collapsible panels, efficient editing and clear draft/publish status. A normal business owner should never need to see raw JSON, HTML, CSS or JavaScript. The same component renderer should drive the preview and public pages wherever practical. The Studio shell's branding is independent of the customer website theme.

Design all states specified in `docs/UI_UX_SPECIFICATION.md`, including keyboard support, loading, errors, empty state, recovery, no ERPNext, no permission and existing-site route conflicts. The screenshots show the preferred desktop design; fill gaps with the design system rather than inventing inconsistent screens.

## 3. Customer onboarding and first value

Design the complete journey in Phase 0B, even though production implementation is phased. On installation, never replace the existing website. Show a welcome experience with Create website, Explore templates and Manage existing Studio website when applicable. If an existing non-Studio website is detected, offer an isolated draft and explicit migration pathway; do not pretend we can automatically import arbitrary HTML websites in v1.

The guided wizard should collect company name/industry or optionally import explicitly approved Frappe/ERPNext Company fields, allow live template preview and selection, logo upload, brand colours/fonts, page choices and editable starter content. Optional integration setup must require permissions and review. Create a complete draft with pages, menu, footer, theme, sections, safe sample content, assets and motion. Do not publish automatically. Allow progress persistence, resume, back navigation and idempotent recovery if installation fails. Open the visual editor after draft generation. Provide a launch checklist and allow domain setup, route conflict detection, verified DNS/HTTPS and explicit publication approval.

A customer can use Studio without ERPNext. Self-hosted Frappe customers are the initial audience; managed hosting, agency and white-label workflows are later offerings.

## 4. Dashboard and visual editor

Dashboard: actual website preview, current publication state, unpublished changes, actions to edit/view, launch checklist, template, pages, branding, media, content, enquiries and revision history. Analytics only when configured; never use fabricated metrics. First-run empty dashboard should guide the user into the wizard.

Editor: full-screen toolbar, page selector, draft/save status, undo/redo, desktop/tablet/mobile canvas, preview, publish and revision history. Left side: hierarchy, select, drag/reorder, add/duplicate/hide/delete, reusable blocks; centre: accurate live preview with selection outlines and inline editing where safe; right: schema-generated Content, Layout, Style, Motion and Data controls. Device controls should preview true responsive layouts, not merely scale a desktop image. Provide keyboard alternatives for drag/drop and accessible focus management. Support collapsible panels and canvas zoom or fit when practical. Preserve the actual page proportions, styles and animation behaviour.

Content Mode: edit authorized copy, approved images, articles, products and service records without affecting layout or motion. Designer Mode: authorized layout, component, theme, responsive and animation controls. Mode is not a security boundary; enforce every field-level operation on the server. Publisher permission controls live changes. No arbitrary executable code for ordinary Studio administrators.

## 5. Components, motion and design tokens

Code-defined components, data-defined usage. Stable ID, version, schema, field UI hints, defaults, preview, variants, semantic style tokens, responsive settings, supported animation targets, validated data bindings and migration rules. Evaluate limited safe composition primitives (container, stack, grid, text, image, button, card) to support genuinely different templates rather than recolours of Abenext. No unrestricted free-form canvas required in v1. Keep the existing lightweight server-rendered public frontend and reuse current animation behaviours. Public pages must not load the Vue editor bundle.

Motion library: named presets, visual previews, supported targets, validated duration/delay/easing/stagger/trigger/direction and device/reduced-motion behaviour. Default reveals 350–500ms, small stagger 60–90ms, early viewport triggers. Keep all meaningful content visible without JavaScript and when animations fail. No scroll hijacking. Motion pause/replay and reduced-motion support where appropriate. Support distinctive product showcases, path drawing, connected workflow and scroll storytelling. Only ship used assets. Theme engine must include text, surfaces, brand, focus, hover, disabled, borders, success/warning/error and corresponding tints. Validate contrast, including combinations and interaction states, not just primary text.

## 6. Template library and package architecture

Initial templates: Elevate (Abenext technology), Canvas (Design 360 printing/apparel), Forge (manufacturing, later). Library concept also illustrates healthcare, property and agriculture; these are not finished templates. Add templates continuously; they must differ meaningfully in composition and purpose. Offer full website, page and section templates. Preview before selecting, filter by industry and use case, show required components and versions, motion style, installed state, licensing and update status. Do not label unfinished designs as installable production templates.

Distinguish declarative packages (themes, pages, props, content schema, approved assets, presets referencing existing code) from trusted developer-installed component/animation packs (new executable implementations). ZIP import must never run arbitrary code. A template can be delivered without an engine update only if compatible dependencies are installed. Missing dependencies require a clear compatibility report, not silent fallback. Keep local ZIP import/export first, central repository/remote distribution later. Plan signatures and trust policy before remote distribution; checksum alone establishes integrity, not publisher authenticity.

Define separately: add package to local library, create a new website from a package, import a page, add a section, update an installed template, switch an existing website template. With one website per site, browsing/installing packages should not create multiple active sites. Each operation creates or modifies drafts only. Template installation creates independent customer-owned data, with stable ids, baseline provenance and version compatibility. Updates use three-way comparison, customer overrides and explicit review; never overwrite live data or silently re-add deleted sections. Switching preserves content, reports unmapped fields and supports backup/rollback. Export only explicitly approved sample data and redistributable assets; exclude credentials, users, ERP data, contact details, submissions, private files and client logos/names unless authorized. Prefer explicit export allowlists, not just secret-name matching.

## 7. Publishing, rollback and concurrency

Strengthen the v0.1 snapshot model. Capture a consistent draft revision across pages, menus, theme, content and configuration. Verify versions, routes, links, asset availability, form handlers, accessibility constraints and public fields. Build immutable publication artifacts before atomically updating the live pointer. A failed build must leave the prior website intact. Handle lock expiry/fencing, concurrent publishing, transaction errors and post-commit cache invalidation failures explicitly. Cache key must include site/host and publication version; avoid preview/live cache mixing. Use versioned route maps, redirects and sitemaps.

Rollback must reproduce the original visual result after component code changes. Evaluate immutable pre-rendered HTML per publication versus pinned/retained compatible renderers; choose a strategy and document dynamic data/form exceptions. Retain hashed CSS/JS and immutable media for all retained publications. Ensure form endpoints use the correct approved published schema and reject unsupported old versions safely. Test code upgrade followed by rollback. Make revision scope cover content, forms, redirects, theme, menus and other public configuration; retention policy should account for protected/pinned publications and storage cleanup. Restore older content to a draft explicitly if requested, separate from repointing the live version.

Optimistic concurrency control: revision/version tokens, conflict response, recoverable unsaved edits and publication consistency. Autosave should be debounced and bounded, not unlimited full-history writes. Prevent multiple editors silently overwriting one another. Clearly show Saving, Saved, Offline/Error, Conflict, Publishing and Published only from actual backend state.

## 8. Media, schema and security

Private draft assets must remain private; on publication promote or copy only approved assets to public immutable paths. Retain files referenced by current or retained older publications; deleting a draft file must not break live or rollback. Validate MIME/magic, decode images safely, dimensions, maximum sizes, SVG sanitization, derivative creation, EXIF removal, quotas and reference-aware cleanup. Media credit, licence and illustrative metadata must be preserved. Avoid assuming Frappe File supports all proposed metadata without explicit schema changes.

Generated collection DocTypes: use reserved namespaced stable IDs; validate allowed field types, links, child definitions, indexes and safe additive migrations. Restrict schema creation to a trusted installation workflow; no arbitrary Frappe DocType changes, permission grants, scripts or arbitrary link targets. Validate template package paths, sizes, counts, compression ratios, duplicate paths, symlinks and manifests; transactional/idempotent installation and cleanup for partial failures.

Separate ordinary website administrators from trusted developer-level executable extensions. No unrestricted custom HTML/CSS/JS in v1; allow sanitized rich text, approved embeds and schema-driven tokens. Enforce Frappe permissions server-side for every editor API, website ownership, field-level role checks and protected preview. Preview requires authentication and permission, short-lived token scoped to website/draft/user, private/no-store cache, noindex, validated message origin, explicit postMessage schema and source-window checks. Design CSP, escaping, upload security, CSRF, rate limits and abuse protection. For public ERP data, use explicit capability-specific DocType/field/record allowlists and approved query code; never expose general-purpose database queries. Test guest access, role escalation, XSS and cross-site isolation. Restrict sensitive data from logs and snapshots.

## 9. Resolve v0.1 data model issues

Make section `variant` and `style` explicit. Define Global Block consistently and distinguish references vs embedded copies. Clarify stable section identities, exact component version resolution and retention. Resolve typed links between collection and data source. Define content status and publication/version/revision model, route uniqueness, page/template installation states, token completeness, form publication behaviour and snapshot-vs-live data boundaries. Specify migrations and schema evolution, draft consistency, media reference metadata, export sanitization and retention. Review the remainder of the model for similar inconsistencies. Do not add unnecessary DocTypes when safe existing records suffice.

## 10. Environment and deployment

Use isolated clean v15 local and staging environments; consider 4 GB RAM minimum, 8 GB preferred subject to measured load and budget. No experimental work on shared live bench with seven sites and modified ERPNext. Create a new private repository, CI, tests and licence register. Test clean Frappe-only and ERPNext-enabled installs and upgrades. Standard supported migration, patches, fixtures, builds, rollback and backup procedures are required. Targeted `reload_doc` must not become the normal commercial release process. Do not modify ERPNext core. Use staging and restore tests before production. Preserve all current Abenext routes, anchor IDs, metadata, photos, forms and animation. Plan controlled routing cutover, existing site detection, low-traffic window, off-server backup, rollback and monitoring. Do not execute production cutover without explicit approval.

## 11. Revised phased plan

- 0A: Architecture v0.2, decisions, security/publishing model, environment, licensing register.
- 0B: Product UX specification and high-fidelity reference prototype; review before frontend implementation. This ZIP is the baseline.
- 1: Independent core, registry, theme, CMS, immutable publications, safe preview/rollback and Elevate migration on staging, preserving public website. Native Frappe forms may be the temporary editing fallback.
- 2: Dedicated Studio UI, dashboard, visual editor, content/designer mode, media, branding and motion settings. No need to implement every future feature.
- 3: Declarative local templates, wizard, import/export and Canvas website on a separate clean site. Validate actual nontechnical onboarding.
- 4: Private beta, usability improvements and compatible library growth; Forge and other templates as capacity permits.
- 5: Additional ERP connections, templates/components/motion packs and remote distribution design, including package signing.
- 6: Commercial licensing, pricing, subscriptions, hosted and agency capabilities after legal and security reviews.
- 7: Optional AI-assisted drafts, never automatic publishing.

## 12. Product benefits and acceptance

The primary benefits: premium professional website without code for normal changes, reusable templates and animations, centralized branding, independence from the original developer, domain ownership, fast public pages, optional ERPNext product catalogue and enquiry-to-Lead workflow. The platform must also work with no ERPNext. Partners can deliver more websites using the same engine. The commercial model is still open; consider open core + premium templates, hosting and support, but verify licences and marketplace rules before distribution.

Acceptance gates: live site unaffected by installation/drafts; same-renderer preview; consistent visual design at desktop/tablet/mobile; no raw JSON required for ordinary editing; change heading/photo/brand, add/reorder section, configure safe motion, publish approved snapshot and restore prior visual version after upgrade; malicious package rejection; concurrent editing conflict protection; permission and guest-data tests; clean Frappe-only install; two substantially different websites created without customer-specific engine changes; nontechnical customer completes onboarding in a usability test. Validate keyboard use, responsive layouts, no-JS and reduced-motion behavior, performance budgets, SEO and forms. No fabricated analytics or fake connected/published status in real UI.

## 13. Requested deliverables now

1. Revise `phase-0.md` to v0.2, explicitly resolving the issues above and marking any new decisions needed.
2. Add `docs/design/ui-ux.md` based on the supplied design specification and screenshots, with routes, screen flows, state diagrams, responsive and accessibility rules. Identify deviations with rationale; do not redesign arbitrarily.
3. Provide an implementation matrix for each screen: real DocTypes/API, permissions, state, phase and acceptance tests. Map the prototype's simulated interactions to actual architecture; do not treat it as working Frappe code.
4. Recommend the exact environment, folder structure, migration steps and component/renderer/versioning approach. State risks, dependencies, effort ranges and assumptions.
5. Review the plans with us before major implementation. Do not change production, DNS or shared bench. Once approved, implement incrementally on isolated development/staging, preserving the existing abenext.com experience.

The objective is a beautiful, reliable website creation product customers can operate independently. Build the engine once, then continuously expand the template, component and animation libraries.
