# Offline demo — how to review

Open `OPEN_STUDIO_DEMO.html` in a desktop browser (recommended viewport 1600 × 1000). No internet, package installation, Frappe or ERPNext is needed. The file embeds the images and stylesheet. State is local to the current tab and resets on reload. The editable source version is `prototype/index.html`, `style.css`, `app.js` and `assets/`.

## Main customer journey

1. Click **Create my website** on the welcome screen.
2. Enter a fictional business name and select an industry. Continue.
3. Select a template. Continue to branding; choose a colour or custom colour value.
4. Select pages, optionally request CRM integration, review and choose Generate draft.
5. The homepage editor opens. Select Hero, edit the heading/supporting text/button or replace the photo. Field edits apply when committed (e.g. Tab or click outside).
6. Switch to Layout or Style. Choose a supported layout or brand colour. Switch between Content and Designer modes. Use desktop/tablet/mobile preview controls. Use Undo and Redo for supported draft edits.
7. In Designer mode choose Add section, insert FAQ or Gallery, then drag it in the section list. Duplicate and remove sample sections as desired. The demo retains the Hero.
8. Use Motion tab to choose a preset and adjust duration, then Preview motion. In the main Motion screen, Reveal up, Staggered cards and Path draw demonstrate animated concepts. Other preset tiles are illustrative.
9. Open Preview, then Review publication. The publish screen shows example readiness checks and a domain placeholder. Click Simulate publish to store an in-memory demo snapshot. It does not touch any real website or domain.
10. Visit Revision history and restore the prior settings to a local draft. The demo does not implement production rollback.

## Additional UI exploration

Use the sidebar to explore templates, branding, content, media, integrations, pages and publishing. A media sample can be used in the Hero. Use the template library filters and preview buttons. Integration request toggle is only local UI state. The screenshot set covers 17 representative screens.

## Boundaries

This is a working interaction prototype, not an application install. It does not upload files, save data across browser reloads, provision DNS/TLS, authenticate, enforce Frappe permissions, install actual template packages, connect to ERPNext, create Leads, publish websites or render a real public website. The homepage is the only editable page canvas; Hero supports actual field updates; other section settings use illustrative placeholders. The template thumbnails are concept layouts, and their component support is not evidence of a complete template engine. Production should implement actual schema-driven controls, real responsive viewports, accessible keyboard reordering, content persistence, permissions, rollback, readiness checks, and error states. Some secondary UI details and future controls are intentionally illustrative. The offline prototype is desktop-first; do not infer mobile editor readiness from the mobile website canvas.

## Verification performed

Chromium browser test of the self-contained prototype: welcome -> wizard -> template selection -> branding -> draft generation -> heading edit -> mobile canvas -> insert FAQ -> simulated publication -> restore revision. All assertions passed with no JavaScript page errors. Screenshots captured from the rendered prototype at 1600 × 1000. This is a UI smoke test, not a production security, accessibility, performance or Frappe integration test. Browser navigation was restricted in the review environment; testing used the embedded HTML with browser page content rather than navigating to a file URL.
