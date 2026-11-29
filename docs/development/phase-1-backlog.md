# Phase 1 implementation backlog

Phase 1 goal: the core engine, working end to end in an isolated environment, with abenext.com reproduced as
the **Elevate** implementation. Each milestone ends with working, tested software and a review.

Legend: ✅ done · ⬜ to do. "Accept" lists what must be shown before a milestone is complete.

## 1.1 Application foundation ✅ (awaiting review)

- ✅ Isolated v15 bench, separate database, reproducible setup (`setup.md`)
- ✅ App skeleton, module, hooks, install/patch, private licence notice
- ✅ Roles (D13) and server capability model
- ✅ Desk workspace
- ✅ `/studio` authenticated shell: tokens, components, navigation, overview, access page, empty/locked states
- ✅ Python, frontend and browser tests; fresh install/uninstall/reinstall
- ✅ Documentation set and master tracker

Accept: screenshots, test results, install instructions (milestone report).

## 1.2 Website data model

- ⬜ DocTypes: Studio Website (single website per site, D6), Studio Settings (single), Studio Theme, Studio Page,
  Studio Page Section (child, stable `section_id`, `origin_id`), Studio Menu + Studio Menu Item
- ⬜ Shared draft fields (§6.2): `draft_rev`, `content_status`, `modified_by_studio`
- ⬜ Revision foundation: compare-and-swap saves, conflict response (C10), `Studio Revision` records
- ⬜ Route registry + reserved routes (§17.2); slug and route validation
- ⬜ Website-level permissions: DocPerms per role; server checks in every API; content vs design field guard
- ⬜ Theme token schema validation (complete token set, §10.1)
- ⬜ APIs: `get_overview`, `list_pages`, `get_page`, `create_page`, `save_page(base_rev, ops)`, `get_theme`, `save_theme(base_rev)`, `get_menu`, `save_menu(base_rev)`
- ⬜ Shell: Overview and Pages wired to real data; launch checklist from real state
- ⬜ Tests: validation, permissions per role, conflict on stale `base_rev`, reserved route refusal, one-website rule

Accept: create/edit a website record, pages and menu through the API and Desk; conflicts proven by tests.

## 1.3 Component and animation registries

- ⬜ Component folder format (`component.json`, `template.html`, `style.css`, optional `behaviour.js`, preview)
- ⬜ Manifest + property schemas (content vs design roles), variants, style options, responsive settings
- ⬜ Registry loader with hook-based registration (`studio_components`), validation, dependency resolution, versioning
- ⬜ Animation registry: preset JSON + runtime, option validation, reduced-motion behaviour
- ⬜ Initial generic components: header, hero, feature grid, card list, CTA band, rich text, image, footer
- ⬜ **Juniper Bakery** sample page with unrelated branding (C4); identifier-leak test
- ⬜ APIs: `list_components`, `get_component_schema`, `list_presets`

Accept: sample page renders from components only; invalid manifests rejected with clear errors.

## 1.4 Rendering and publishing foundation

- ⬜ Shared renderer (draft and publication), section-level render
- ⬜ Protected preview: HMAC token, `no-store`, `noindex`, frame-ancestors (§15.5)
- ⬜ Publication capture → validate → render → artifact (C8 completeness) → CAS live pointer, lease + fencing
- ⬜ Revision history, rollback (re-point, integrity check), restore-to-draft
- ⬜ Cache keys with publication id; failure recovery leaves the live site untouched
- ⬜ Tests: success, validation failure, render failure, concurrent publish, rollback after app upgrade simulation

Accept: publish, break, roll back — demonstrated with steps you can reproduce.

## 1.5 Content and media management

- ⬜ Content types and safe generated collection DocTypes (D3 safeguards)
- ⬜ Standard collections: Services, Industries, Projects/Case studies
- ⬜ Studio Asset: private originals, derivatives (WebP/AVIF sizes), alt/credit/licence, reference tracking
- ⬜ Promotion of referenced derivatives at publish; draft media never public (C9)
- ⬜ Basic administrative editing (Desk forms + shell lists)

Accept: draft image not reachable publicly; published image served from content-addressed path.

## 1.6 Elevate implementation

- ⬜ Re-read the **latest** `abenext_website` source before conversion (hero showcase, demos, projects, nav)
- ⬜ Elevate components and presets reproducing current appearance, motion and responsive behaviour
- ⬜ Elevate package with neutral sample content (C5); Abenext content as separate site data
- ⬜ Routes, anchors, SEO, contact form → Lead, existing demo pages preserved
- ⬜ Optional analytics provider setting, default none (C6)

Accept: Studio-rendered abenext.com in the isolated environment, side by side with the live site.

## 1.7 Migration and validation

- ⬜ Visual regression at 390 / 768 / 1440 against the live site
- ⬜ Animation, route, SEO, form, security and performance checks
- ⬜ Draft/publish/rollback tests on the Elevate site
- ⬜ Fresh Frappe-only install and ERPNext-enabled install
- ⬜ Staging and production migration proposal (no production change without explicit approval)
