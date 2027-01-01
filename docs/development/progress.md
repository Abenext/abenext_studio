# Abenext Studio — Master development tracker

> **Start here in every new session.** This file is the single source of truth for where the project stands.
> Update it at the end of every milestone (and when anything below changes).

| | |
|---|---|
| **Last updated** | 24 Dec 2026 |
| **Current phase** | Phase 2 — Studio UI (isolated development). Phase 1 is built; milestone 1.8 waits for the owner's review |
| **Current milestone** | 1.8 Launch readiness for client websites — **1.8a domain check done 21 Dec 2026, 1.8b redirects and robots.txt and 1.8c case-study structured data done 22 Dec 2026** (branch `milestone-1.7a`). 1.7 closed 21 Dec 2026: abenext.com stays on the website app (R61) |
| **Next milestone** | The owner chooses. The announced plan is built. Client websites are built by the owner |
| **Licensing** | Studio uses the shared licensing API v2 (product `abenext_studio`, codes `ABX-STUD-…`). Expiry rule R44: published websites stay online; editing and publishing stop until renewal. **Built 22 Dec 2026 on branch `studio-licensing`** (R66), tested against `abenext_server` running locally; the server needed no change. Before merging: a Studio plan and licence on abenext.com, and activation of every site in use |
| **App version** | 0.1.0.dev6 |
| **Branch** | `main` |
| **Environment** | Isolated Frappe v15 dev bench (see `setup.md`) and your WSL bench `Abenext-Dev` (port 8001). Nothing deployed to abenext.com or any client site |

## Status legend

✅ Implemented and tested · 🟡 Implemented, not fully tested · 🟠 Partially implemented · ⬜ Planned · ⛔ Blocked

## Phase 2 — Studio UI

| Item | Status | Notes |
|---|---|---|
| 2.1 Visual editor: structure panel, live canvas, settings from component schemas, media, link and icon pickers, autosave, undo, conflicts, offline, desktop to phone | ✅ | R70–R72. Python tests 229, shell 28, browser 35 (local) |
| 2.2 Shared header and footer (Studio Block), menu editor, `/about` and `/contact` | ✅ | R73, R74. Python tests 240, shell 32, browser 15 (local) |
| 2.3 Branding: logo, browser icon, colours, fonts, shape, live preview, contrast checks; fonts delivered to visitors | ✅ | R75–R77. Python tests 254, shell 36, browser 14 (local) |
| 2.4 Revision history for every kind of draft, website settings, integrations | ✅ | R78–R81. Python tests 303, shell 44, browser 26 (local). Leads tested against ERPNext v15; no email was really sent (no mail account here) |
| 2.5 Enquiries inbox: search, statuses, notes, reply, export, new count in the menu | ✅ | R82. Python tests 313, shell 46, browser 15 (local) |
| 2.6 Client review links: draft without a login, comments, approval | ✅ | R83. Python tests 327, shell 49, browser 15 (local) |
| 2.7 Cookie consent for Google Analytics | ✅ | R84. Python tests 332, shell 49, browser 17 (local). Not tested with a real Google account (K52) |
| 2.8 Start wizard: a website from a template in guided steps | ✅ | R85. Python tests 344, shell 53, browser 15 (local). Needs a production template for customers' sites (K53) |
| 2.9 Canvas template, Products collection, five new sections, template pictures | ✅ | R86. Python tests 351, shell 53, browser 14 (local) |
| 2.10 Forge template (manufacturing), four new sections | ✅ | R87. Python tests 357, shell 53, browser 11 (local) |
| 2.11 Arabic and Urdu: right-to-left pages, fonts, translated fixed words | ✅ | R88. Python tests 372, shell 53, browser 15 (local). Translations need a native speaker's check (K57) |
| 2.12 SVG logos and pictures; a business's own fonts | ✅ | R89, R90. Python tests 392, shell 54, browser 19 (local) |
| 2.13 Who else is editing: page list, visual editor, content, menus, Branding | ✅ | R91. Python tests 402, shell 60, browser 16 (local) |
| Elevate, Canvas and Forge are production templates; sample texts are pointed out before publishing | ✅ | R92, approved by the owner 24 Dec |
| 2.14 Publishing large websites in the background, with progress and Stop | ✅ | R93. Python tests 419, shell 63, browser 9 with a real worker and 1,511 pages (local) |
| 3.1 ERPNext products: choose items, live price and stock, enquiries that name the item | ✅ | R94, R95. Python tests 446, with and without ERPNext v15; shell 68, browser 16 with a real ERPNext (local) |
| 3.2 Self-service sign-up: email link, approval, activation code, a site of their own in seconds; off by default | 🟡 | R96. Python tests 474, browser 19 over nginx, HTTPS and gunicorn with a local licensing server (local). Not tried on a public server; waits for the owner's decisions (domain, server, plan and trial, privacy policy) |
| 3.3 Writing help from AI: sections, search results and records; own key or the host's; made-up numbers and links pointed out | 🟡 | R97. Python tests 491, shell 72, browser 18 with a stand-in for the AI service (local). Needs one test with a real key |
| 3.4 People: invite, choose roles, remove access; safe on sites that also run ERPNext | ✅ | R98. Python tests 504, shell 72, browser 13 with email and 13 without (local) |
| 3.5 A customer's own domain: ask in Studio, DNS watched, connected with one command | 🟡 | R99, R100. Python tests 517, shell 72, browser 9 with real nginx, bench and certbot and a stand-in for Let's Encrypt (local). Not tried on a public server |
| 3.6 Customers: every website on the server, its licence, use and waiting domain; approve requests; one command for updates | ✅ | R101. Python tests 529, shell 75, browser 14 with real sites (local) |
| 4.1 Quote form with own questions and private files; Stitch template (concept) for patches and embroidery, from the owner's design | ✅ | R102, R103. Python tests 542, shell 75, browser 20 (local) |
| Industry templates from the 50 approved designs, batch 1 of 10: Verdict, Dentara, Ledger, Nocturne, Crumb | ✅ | R110. In review (#26) |
| Industry templates, batch 2 of 10: Haven (estate agents), Forgeworks (builders), Axis (architects), Stillroom (interior designers) and Rep (gyms) | ✅ | R110 |
| Industry templates, batch 3 of 10: Still (yoga studios), Veloura (salons and spas), Clip (barbers), Cedar (schools) and Skillpath (online academies) | ✅ | R110 |
| Industry templates, batch 4 of 10: Nimble (software companies), Uptime (IT companies), Signal (marketing agencies), Exposure (photographers) and Vow (wedding planners) | ✅ | R110 |
| Industry templates, batch 5 of 10: Roam (travel agencies), Solara (hotels), Motorline (car dealers), Pitlane (garages) and Route (freight companies) | ✅ | R110 |
| Industry templates, batch 6 of 10: Weft (textile makers), Grain (furniture makers), Imprint (printers and packaging), Torque (machinery suppliers) and Daylight (solar installers) | ✅ | R110 |
| Industry templates, batch 7 of 10: Careline (hospitals and clinics), Remedy (pharmacies), Pawcare (vets), Freshspace (cleaning companies) and Fixpoint (plumbers and electricians) | ✅ | R110 |
| Industry templates, batch 8 of 10: Thread (fashion boutiques), Aurelia (jewellers), Basket (grocers), Circuit (electronics shops) and Fieldnote (farms) | ✅ | R110 |
| Industry templates, batch 9 of 10: Common (charities), Salaam (mosques and community centres), Perspective (consulting firms), Match (recruitment agencies) and Coverline (insurance brokers) | ✅ | R110 |
| Industry templates, batch 10 of 10: Sentinel (security companies), Dash (couriers), Sprout (daycares), Tempo (music and art schools) and Outline (freelancers) | ✅ | R110 |

## Milestone 1.8 — Launch readiness for client websites (built, waiting for the owner's review)

| Item | Status | Notes |
|---|---|---|
| 1.8a Domain check on the Publish screen: DNS, domain added to the site, reaches this site, HTTPS; DNS records and bench commands to copy | ✅ | R62. Studio never changes DNS, nginx or certificates. Python tests 176 |
| 1.8b Redirects (Studio Redirect served by the runtime) and editable robots.txt | ✅ | R63, R64. Published and rolled back with the site; offered when a live page moves or is deleted. Python tests 197, shell 14, browser 23. Tested behind nginx and gunicorn 22 Dec |
| 1.8c Case studies as CreativeWork structured data | ✅ | R65. Only what the page shows; the client isn't named. Python tests 203 |
| Release kit: upgrade and readiness commands, update guide, client bench guide, launch checklist | ✅ | R67, R68. Supervisor and certificate commands not tested on a real server |
| 1.8d Live template preview before installing | ✅ | R69. Same output as an installed template (tested tag for tag). Python tests 219, shell 16, browser 8 |

## Milestone 1.7 — Migration and validation (closed 21 Dec 2026)

Report: `abenext-platform/docs/studio/2026-12-14-abenext-com-1.7a.md`.

| Item | Status | Notes |
|---|---|---|
| 1.7a abenext.com rebuilt from the architecture v2 website | ✅ | `tools/build_abenext_site_data.py` 2.0 reads the website's data modules; 33 pages; statuses from an Abenext Product export (R51, R55) |
| New components `hero.ecosystem`, `hero.page`, `cards.icon-grid`, `content.two-panels`, `content.problem-outcome`, `content.faq`, `nav.related-links` | ✅ | No inline styles (published CSP); FAQ and Product/Service structured data |
| `nav.header-mega` 1.1.0, `timeline.progress` 1.1.0, `form.enquiry` 1.1.0; menu Heading items; package theme spacing and type scale; query links; 7 icons | ✅ | R52–R54 |
| Python tests 159 | ✅ | Local; CI blocked by billing |
| 1.7b Differences closed: theme eyebrow detail (R56), centred headings, steps beside a checklist, demo command, `form.site-search`, CTA band and footer band | ✅ | Two left for 1.7d and font hosting (K34) |
| 1.7b Visual regression at 390 / 768 / 1440 | ✅ | `abenext-platform/tools/studio_visual_regression.py`, 30 baselines; 0 of 30 changed on re-run. Python tests 160 |
| 1.7c Route, SEO, form, security, performance, publish/rollback; fresh and ERPNext installs | ✅ | Report `abenext-platform/docs/studio/2026-12-21-abenext-com-1.7c.md`. 43 pages same titles, descriptions and structured data; Lighthouse 96–99; R57–R60; tests 166 |
| 1.7d Staging and production migration proposal | — | Dropped by the owner: abenext.com stays on `abenext_website`; the Studio copy stays as the reference demo (R61) |

## Milestone 1.6 — Elevate implementation (approved 14 Dec 2026)

Plan and source review: `docs/elevate/source-review.md`.

| Item | Status | Notes |
|---|---|---|
| Review of the latest website source and approved design references | ✅ | Live site = local copy; GitHub `abenext_website` is behind (B5) |
| Declarative template packages: validation, compatibility report, "Create website from package" (transactional, idempotent, undone on failure) | ✅ | `engine/packages.py`, Studio Template Installation, `api/templates.py` (R39–R40) |
| Elevate package 0.1.0 (concept): theme, 5 pages incl. 2 detail pages, menus, neutral sample records (`is_sample`) | ✅ | Fictional Brightline Systems; no company-specific text (tested) |
| Components `nav.header-mega`, `nav.footer-columns`, `timeline.progress`, `content.split-list`; 26 more icons; menu icons and badges | ✅ | Mega menu works without JavaScript (details/summary), Escape and outside click close it |
| `hero.product-stage`, `features.service-grid`, `showcase.app-demo-tabs`; presets `path-draw`, `scene-cycle`, `demo-sequence` | ✅ | 1.6b: tabbed product scenes with scripted demos, Replay, cycle that stops after two rounds or when the visitor picks a tab; service grid can read a collection (R41–R43) |
| Elevate 0.2.1: product hero, services with highlight (from the Services collection), product demos section, "Product" menu item | ✅ | Placeholder hero image gone (K28 closed) |
| 11 more icons (refresh-cw, send, circle-alert, smartphone, inbox, banknote, bell, chart-line, play, scan-text, file-check) | ✅ | `scripts/extract_icons.py` now lists every icon in the set |
| `form.enquiry` (1.0.0) → Studio Enquiry and ERPNext Lead, email to the website's contact address | ✅ | 1.6c: works without JavaScript, honeypot, 10 messages per hour per address, keeps working when the licence is read-only (R44, R45) |
| Analytics setting: None (default), Plausible or Google Analytics 4 | ✅ | 1.6c: Studio Administrator only; part of the publication, so rollback restores it; provider hosts added to that publication's security policy only; previews never track (C6, R46) |
| `collection.case-study-explorer` (1.0.0); collection field types Icon and List; Case Study gains icon, steps and gallery; list editor in Content | ✅ | 1.6c: accessible tabs (list beside or above), every project shown without JavaScript, steps with kinds and icons, results, pictures; list pictures are published, checked and counted as used (R47) |
| Photo cards variant for `collection.cards` (1.1.0), for industries and similar | ✅ | 1.6c: wide picture or the record's icon on a gradient, overlapping icon badge, bar and arrow on hover; reduced motion respected |
| abenext.com as site data in the isolated environment, side-by-side screenshots | ✅ | 1.6c: report in `abenext-platform/docs/studio/2026-12-13-abenext-com-comparison.md`. Superseded in 1.7a by the architecture v2 rebuild |
| Site data packages | ✅ | 1.6c: packages with `"kind": "site"` install real content (not samples), bring pictures from `media/` with alt text, install from a folder, and aren't listed as templates (R49) |
| Templates screen in the shell | ✅ | 1.6c: library with category filter, status, motion level, pages and sample content; review dialog with compatibility (components, animations), where each page will go on this site, colours, licence; "Use this template" with confirmation for administrators on a site without a website, with a plain reason otherwise; template history. Live package preview before installing: 1.8 |
| Template pages move off taken addresses | ✅ | 1.6c: a page whose first path segment is used by another app or a published Web Page moves with its detail pages to a free one (/work → /our-work); shown before installing (R48). Closes K31 |
| Python tests 128, shell unit tests 13, browser checks 15 + 37 + 35 + 35 | ✅ | After 1.6b |
| Python tests 158, shell unit tests 13; browser checks for the enquiry form (17), analytics, case study explorer, photo cards, Templates screen, and abenext.com at 390 / 768 / 1440 | ✅ | After 1.6c (local; CI blocked by billing) |

## Milestone 1.5 — Content and media management (accepted 1 Dec 2026)

| Item | Status | Notes |
|---|---|---|
| Studio Asset + Studio Asset Derivative: private original (private File), WebP sizes 480/960/1600/2400 (never upscaled) | ✅ | `engine/media.py`; sizes in `private/studio/media/<sha>.webp` |
| Upload safety: size limit, magic-byte type check, Pillow decompression-bomb guard, animations refused, EXIF orientation applied and metadata dropped | ✅ | JPEG, PNG, WebP, static GIF. SVG/fonts/video later (K23) |
| Alt text, caption, credit, licence, illustrative flag, export flag, focus point; storage quota and upload limit in Studio Settings | ✅ | Pipeline fields can't be edited outside Replace |
| Draft media only via `/studio-preview/media/<asset>` (Studio login); guests and non-Studio users get 404 | ✅ | Acceptance: draft image not reachable publicly |
| Promotion at publish: only the sizes a publication uses are copied to `/files/studio/a/<sha>.webp`, with srcset and alt | ✅ | Acceptance: published image served from a content-addressed path |
| Reference tracking (pages, records, retained publications); delete blocked while in use; replace and archive | ✅ | Replacing never changes a retained publication (rollback test) |
| Studio Content Type → generated collection DocTypes with the D3 safeguards (namespace, allowlist, standard fields, roles only, additive changes, administrator only) | ✅ | `engine/content.py`; removed on uninstall |
| Standard collections: Services, Industries, Case studies | ✅ | `content_types/*.json`; idempotent install |
| Records: slug, Draft/Approved/Archived, order, sample flag, sanitised rich text, revisions, compare-and-swap saves | ✅ | Sample records block publishing |
| Components `collection.cards` and `collection.detail`; collection detail pages (`/services/{slug}`) published once per approved record | ✅ | Detail routes checked for reserved routes and conflicts |
| Unpublished changes include records and replaced images | ✅ | Publish screen |
| Shell: Media library and Content screens; Desk workspace links | ✅ | Desk forms for Studio Asset, Content Type and every collection |
| Python tests 117, shell unit tests 13, browser checks 34 (1.5) + 35 + 37 + 15 + 19 | ✅ | Test site and brand-new site; uninstall leaves nothing |
| Choosing images and collections inside section settings | ✅ | Done in 2.1 (K24) |

## Milestone 1.4 — Rendering and publishing foundation

| Item | Status | Notes |
|---|---|---|
| Publish lease (Redis NX, 120 s, renewed) + fencing token checked by the switch | ✅ | `engine/leases.py` |
| Consistent capture of drafts (one REPEATABLE READ snapshot) | ✅ | `engine/publish.capture` |
| Pre-publish checks (theme, contrast, routes, conflicts, components, schemas, links, anchors, images, menus) | ✅ | `validate_snapshot`; also "Check before publishing" |
| Immutable private artifact: every route + 404 + snapshot + manifest with SHA-256 (C8) | ✅ | Temp folder → atomic rename; files read-only; never rewritten |
| Content-addressed public bundles and images (`/files/studio/a/<sha>`) | ✅ | `engine/assets.py`; no `/assets/` paths in published HTML |
| Compare-and-swap live switch; failed/stale publishes never touch the live site | ✅ | |
| Rollback with integrity check, no re-render (byte-identical after component upgrade) | ✅ | |
| Public runtime: live routes only, ETag/304, strict CSP, checksum on read, maintenance fallback | ✅ | `engine/public_runtime.py`; "Serve the published website" setting (R27) |
| Signed, expiring, user-bound preview links; publication previews; expired-link page | ✅ | `engine/preview_tokens.py` |
| Route conflicts with published Web Pages / Web Forms | ✅ | On save and on publish |
| Retention (live, pinned, last 20, 90 days) + unreferenced file clean-up, daily | ✅ | `engine/retention.py` |
| Restore a page version to draft | ✅ | Pages → Versions → Restore |
| DocTypes Studio Publication, Publication Asset, Publish Log | ✅ | |
| Shell: Publish screen; signed preview links; version restore | ✅ | |
| Python tests 98, shell unit tests 13, browser checks 35 (1.4) + 37 + 15 + 19 | ✅ | Test site and brand-new site |
| Forms / data-source dynamic exceptions, background publishing, client-review links | ⬜ | K17, K20, K22 |

## Milestone 1.3 — Component and animation registries

| Item | Status | Notes |
|---|---|---|
| Component folder format and manifest validation (clear reasons per rule) | ✅ | `engine/registry.py`; guide `docs/components/authoring.md` |
| Strict schema subset with `x-role`, editor hints, built-in link/image/icon/rich-text types | ✅ | `engine/schema.py` (R14, R15) |
| Variants, token-only style options, phone settings (layout swap, hide elements) | ✅ | R16; new section field `responsive` |
| Hook registration (`studio_components`, `studio_animation_presets`), SemVer/engine ranges, one implementation per major, dependency checks | ✅ | |
| Template safety (sandbox, no include/import/extends), CSS scoping and token-only colours, behaviour script checks | ✅ | `engine/templating.py`, `engine/css_check.py` |
| Animation runtime + presets reveal, hover-lift, counter, rotator, marquee; reduced motion, pause control, visible without JS | ✅ | `motion/` |
| Nine generic components | ✅ | header, hero, feature grid, card list, key numbers, CTA band, text, image, footer |
| Shared renderer (draft) and protected previews `/studio-preview/` | ✅ | Session-based (R18); HMAC links in 1.4 |
| Section validation on save; rich text sanitised on save and render; unavailable components kept but frozen | ✅ | `engine/sections.py` |
| Field-level content/design guard (fixes K8) | ✅ | |
| APIs `list_components`, `get_component_schema`, `list_presets`, `add_section`, `validate_section` | ✅ | `api/components.py` |
| Juniper Bakery sample (C4) + identifier-leak test | ✅ | `samples/`; R20 |
| Shell: Motion screen; sections list, Preview draft, Add a section library on Pages | ✅ | |
| Python tests 79, shell unit tests 13, browser checks 36 (1.3) + 15 (1.2) + 19 (1.1) | ✅ | Test site and brand-new site |
| Remaining §9.3 presets: path-draw, scene-cycle and demo-sequence done in 1.6b; hero-assemble, scroll-sync and composition primitives (D11) | 🟠 | scroll-sync optional for 1.6c |
| Editing section settings in the shell | ✅ | Done in 2.1 (K16) |

## Milestone 1.2 — Website data model

| Item | Status | Notes |
|---|---|---|
| DocTypes: Studio Website, Studio Settings, Studio Theme (+ Theme Font), Studio Page (+ Page Section), Studio Menu (+ Menu Item), Studio Route, Studio Revision, Studio Social Link | ✅ | 11 DocTypes in Studio Core |
| One website per site (D6), idempotent creation key | ✅ | `api.website.create_website` (Studio Administrator) |
| Starting theme, home page and menus for a new website | ✅ | `engine/scaffold.py` (until templates exist) |
| Shared draft fields `website`, `draft_rev`, `published_rev`, `origin_id` | ✅ | |
| Compare-and-swap saves with row lock; 409 with the current server state (C10) | ✅ | `engine/revisions.py` |
| Every save increments `draft_rev`, from Desk, API or code | ✅ | `StudioDraftDocument` |
| Revisions: created, manual, autosave checkpoint (≤ 1 per 10 min), pruning (keep 50; pre-publish always kept) | ✅ | |
| Stable section ids (`s_` + 10), menu item ids (`m_` + 10); duplicates regenerated | ✅ | `engine/ids.py` |
| Route rules, reserved routes (Frappe + installed apps' www, route rules, portal menu) | ✅ | `engine/routing.py` |
| Route registry with database unique index (website, route) | ✅ | Studio Route + patch |
| Theme token schema (§10.1), strict validation, WCAG contrast report (§10.2) | ✅ | `engine/theme.py` |
| Content vs design guard enforced in controllers (Desk + API) | ✅ | `engine/guard.py` |
| DocType permissions for the six roles | ✅ | |
| APIs: overview, create/save website, pages (list, get, check route, create, save, delete, versions), theme, menus | ✅ | |
| Shell: Overview with real website and launch checklist; Pages list, New page, page settings drawer, conflict handling, versions, delete | ✅ | |
| Focus trap in dialogs and phone navigation (fixes K1) | ✅ | |
| Python tests 57, shell unit tests 12, browser checks 15 (1.2) + 19 (1.1) | ✅ | Clean site and brand-new site |
| Studio Block, collection bindings, logo/asset fields (Studio Redirect: done in 1.8b) | ⬜ | Later milestones (need Studio Asset, components, collections) |

## Milestone 1.1 — Application foundation

| Item | Status | Notes |
|---|---|---|
| Isolated Frappe v15 dev bench (Frappe 15.128.0, Python 3.11, MariaDB 10.11, Redis, Node 22) | ✅ | `setup.md` |
| Independent app `abenext_studio` (Frappe only, ERPNext optional) | ✅ | `required_apps = ["frappe"]` |
| Repository structure and git history | ✅ | Private repo `Abenext/abenext_studio` on GitHub (pushed 29 Nov 2026) |
| Module `Studio Core` | ✅ | Other modules are added with their first DocType |
| Six Studio roles (D13) created on install, idempotent | ✅ | `install.py`, patch `ensure_studio_roles` |
| Server-side capability model | ✅ | `permissions.py`, 9 capabilities |
| Desk workspace **Abenext Studio** (Open Studio, users, roles) | ✅ | Restricted to Studio roles + System Manager |
| Authenticated `/studio` app shell (guest → login, no role → 403) | ✅ | `www/studio.py` |
| Shell boot API `abenext_studio.api.shell.get_boot` (GET only) | ✅ | |
| Design tokens and reusable UI components | ✅ | `frontend/src/styles/tokens.css`, `frontend/src/components/` |
| Shell: collapsible navigation (remembered), breadcrumb, user menu, phone drawer | ✅ | |
| Overview with real status checks, skeleton loading, error state | ✅ | |
| Honest "not available yet" and "no access" states for unbuilt areas | ✅ | |
| Access & roles page (server capabilities) | ✅ | |
| Python tests (25) | ✅ | Pass on dev site and on a fresh site |
| Frontend unit tests (8) | ✅ | Vitest |
| Browser checks (19) + screenshots desktop/tablet/phone | ✅ | `e2e/shell_check.py` |
| Fresh-site install, uninstall and reinstall | ✅ | `testing.md` |
| CI workflow (GitHub Actions) | ✅ | Passing on `main` from run #4 to #12; from run #13 GitHub doesn't start jobs until billing is fixed (see Blockers) |
| ERPNext-enabled install test | ✅ | 1.7c: installed and published on the ERPNext development site (existing site; a brand-new one needs the database root password) |

## Architecture corrections (C1–C10)

All recorded in `docs/architecture/phase-0.md` §32. Implementation happens in the milestone that owns the
feature: C1–C2 Phase 3 (wizard), C3 Phase 3, C4 Milestone 1.3 (done), C5 Milestone 1.6, C6 1.6, C7 Phase 3, C8 1.4 (done),
C9 1.4 and 1.5 (done), C10 1.2 and 1.4.

## Decisions taken during development

See `decisions.md`. New in 1.8: R62 (domain check), R63 (redirects), R64 (robots.txt), R65 (case study structured data), R66 (licensing), R67 (backups include publications), R68 (upgrade command), R69 (template preview). New in Phase 2: R70–R72 (visual editor), R73 (shared header and footer), R74 (/about and /contact), R75 (website fonts), R76 (palettes), R77 (logo and icon). New in 1.7: R61 (abenext.com stays on the website app), R57–R60 (titles, structured data, sitemap, enquiry Leads); R51–R56 (abenext.com detail pages as ordinary pages, menu headings, package theme spacing and type scale, query links, compare against the v2 site). New in 1.6: R44–R50 (published sites stay up after licence expiry, form capability, analytics, list fields, template route moves, site data packages, menu paths and component options); R38–R43 (Elevate contact route, template packages in apps, website-from-package rules, shared product window styles, illustrated sample scenes, bounded scene cycling and one-shot demos). New in 1.5: R32–R37 (private content-addressed media sizes, WebP only for now, one record hook, detail pages as page type, drafts labelled in previews, cache key includes the publication). New in 1.4: R22–R31 (publishing in the request, snapshot instead of pre-publish revisions, restore scope, cache key, SVG uploads refused, serving setting, HTML revalidation, Text can be the page heading, user-bound previews, website deletion cascade); R20 resolved. New in 1.3: R13–R21 (code outside public with nonce-inlined previews, `x-widget` hints, strict schema subset, token-only styles, extra contrast pairs, session previews, header/footer as sections, asset-path allowance in the leak test, component switch resets settings); R10 superseded. New in 1.2: R8–R12 (route registry, starting records, props as content until schemas exist, Desk saves and revisions, destructive tests on test sites only). New in 1.1: R1 (no frappe-ui dependency yet), R2 (System Manager needs an explicit Studio
role), R3 (roles kept on uninstall), R4 (shell built by Vite into `public/studio`, git-ignored), R5 (dev
environment in the Claude workspace; reproducible from `setup.md`).

## Files added in 1.1

```
pyproject.toml, package.json, README.md, CHANGELOG.md, .gitignore, .editorconfig, license.txt
abenext_studio/__init__.py, hooks.py, modules.txt, patches.txt, install.py, permissions.py
abenext_studio/api/shell.py
abenext_studio/patches/ensure_studio_roles.py
abenext_studio/studio_core/workspace/abenext_studio/abenext_studio.json
abenext_studio/www/studio.html, studio.py
abenext_studio/public/images/abenext-logo.png, studio-mark.svg; public/fonts/* (+ OFL licences)
abenext_studio/tests/test_foundation.py
frontend/ (Vite + Vue 3 shell: components, views, lib, styles, tests)
e2e/shell_check.py, e2e/seed_users.py
.github/workflows/ci.yml
docs/** (architecture v0.3, design + handoff, development, deployment, licences)
```

## Known issues

See `known-issues.md`. Fixed: K1, K8, K28, K31. Open: K32 (form check runs hit the rate limit), K34 (abenext.com differences against the v2 site, for 1.7b), K35 (developer-mode force-sync deletes workspace files), K36 (tests assume free routes), K38 (doctype reloads on upgrade), K39 (/about and /contact belong to Frappe), K40 (no query or pattern redirects), K41 (unpublished list after a rollback), K42 (intermittent home page screenshot), K44 (edit buttons while view-only), K7 (deleting a website removes its records), K10 (header/footer repeated
per page), K11 (rich-text internal links in draft previews open public routes), K12 (desktop header top level only),
K13/K16 (motion choice and section settings with the editor), K14 (thumbnails regenerated by script), K15 (resolved by Studio Asset in 1.5), K17 (publishing in the request), K18 (links inside a publication preview go live), K19 (overlap
in browser checks), K20 (forms/data sources), K21 (nginx caching on servers), K22 (no client-review links), K23 (SVG/fonts/video uploads later), K24 (image and collection choice in section settings with the editor), K25 (uploads processed in the request), K26 (browser check adds images on each run), K27 (GitHub website copy behind the live site), K29 (product scenes edited as lists until the editor), K30 (browser check recreates a draft page), K2 (dev
workspace GitHub downloads).

## Blockers

| # | Blocker | Who |
|---|---|---|

## Next recommended action

1. Deploy website #11 (Connect and Engage titles).
2. Review milestone 1.8 and `studio-licensing`, and try the visual editor.
3. Fix GitHub billing so CI can run again (Billing & plans in the Abenext organisation).
4. On your bench: publish, break and roll back once (the pending 1.5 check).
5. Decide K22 (client-review links without a Studio login) when convenient.
