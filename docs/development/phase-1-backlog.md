# Phase 1 implementation backlog

Phase 1 goal: the core engine, working end to end in an isolated environment, with abenext.com reproduced as
the **Elevate** implementation. Each milestone ends with working, tested software and a review.

Legend: ✅ done · 🟠 partly done · ⬜ to do. "Accept" lists what must be shown before a milestone is complete.

## 1.1 Application foundation ✅ (reviewed)

- ✅ Isolated v15 bench, separate database, reproducible setup (`setup.md`)
- ✅ App skeleton, module, hooks, install/patch, private licence notice
- ✅ Roles (D13) and server capability model
- ✅ Desk workspace
- ✅ `/studio` authenticated shell: tokens, components, navigation, overview, access page, empty/locked states
- ✅ Python, frontend and browser tests; fresh install/uninstall/reinstall
- ✅ Documentation set and master tracker

Accept: screenshots, test results, install instructions (milestone report).

## 1.2 Website data model ✅ (reviewed)

- ✅ DocTypes: Studio Website (one per site, D6), Studio Settings (single), Studio Theme + Theme Font, Studio Page,
  Studio Page Section (stable `section_id`, `origin_id`), Studio Menu + Studio Menu Item, Studio Route, Studio
  Revision, Studio Social Link
- ✅ Shared draft fields (§6.2): `website`, `draft_rev`, `published_rev`, `origin_id`
- ✅ Revision foundation: compare-and-swap saves, 409 conflict with current state (C10), Studio Revision records,
  checkpoints and pruning
- ✅ Route registry + reserved routes (§17.2); route format and uniqueness (also a DB unique index)
- ✅ Website-level permissions: DocPerms per role; server checks in every API; content vs design guard in controllers
- ✅ Theme token schema validation (complete token set, §10.1) and WCAG contrast report (§10.2)
- ✅ APIs: `get_overview`, `create_website`, `save_website`, `list_pages`, `get_page`, `check_page_route`,
  `create_page`, `save_page(base_rev, changes)`, `delete_page`, `save_version`, `list_revisions`, `get_theme`,
  `save_theme(base_rev)`, `list_menus`, `save_menu(base_rev)`
- ✅ Shell: Overview and Pages wired to real data; launch checklist from real state
- ✅ Tests: validation, permissions per role, conflict on stale `base_rev`, reserved route refusal, one-website rule
- Deferred by design: Studio Block and block references, Studio Redirect, collection bindings, logo/asset fields
  (they depend on components, collections and Studio Asset)

## 1.3 Component and animation registries ✅ (awaiting review)

- ✅ Component folder format (`component.json`, `template.html`, `style.css`, optional `behaviour.js`, `preview.webp`);
  authoring guide in `docs/components/authoring.md`
- ✅ Manifest + property schemas (content vs design roles, R14/R15), variants, token-only style options (R16),
  phone settings (layout swap, hide elements)
- ✅ Registry loader with hook-based registration (`studio_components`, `studio_animation_presets`), validation,
  dependency checks, SemVer/engine ranges, one implementation per major
- ✅ Animation registry: preset JSON + runtime, option validation, reduced-motion behaviour, pause control for loops;
  presets `reveal`, `hover-lift`, `counter`, `rotator`, `marquee` (rest of the §9.3 catalogue with Elevate in 1.6)
- ✅ Initial generic components: header, hero, feature grid, card list, key numbers, CTA band, rich text, image, footer
- ✅ **Juniper Bakery** sample website with unrelated branding (C4); identifier-leak test
- ✅ APIs: `list_components`, `get_component_schema`, `list_presets` (+ `add_section`, `validate_section`)
- ✅ Also delivered: shared renderer and protected draft previews (session-based; signed links in 1.4), field-level
  content/design guard (fixes K8), Motion screen, "Add a section" library and sections list in the shell

Accept: sample page renders from components only ✅; invalid manifests rejected with clear errors ✅.

## 1.4 Rendering and publishing foundation ✅ (awaiting review)

- ✅ Shared renderer: draft previews and publications use the same component rendering (publication mode renders
  from a captured snapshot, never from drafts)
- ✅ Protected preview: HMAC-signed, expiring, user-bound links; `no-store`, `noindex`, strict CSP, frame-ancestors
  `'self'` (§15.5); previews of earlier publications
- ✅ Publication: lease → fence → consistent capture → validation → render every route + 404 → immutable private
  artifact with checksums (C8) → content-addressed public bundles and images → compare-and-swap live pointer
- ✅ Rollback (re-point after integrity check, no re-render), restore a page version to draft, pin ("keep")
- ✅ Public runtime: live publication's routes only, cache keys with the publication number, checksum check on
  read, maintenance page instead of anything unverified; "Serve the published website" setting (§17.3 safeguard)
- ✅ Route conflicts: reserved app routes and published Web Pages / Web Forms block publishing
- ✅ Retention: live, pinned, last 20 and last 90 days kept; unreferenced public files removed (daily job)
- ✅ Shell: Publish screen (status, unpublished changes, check, publish, history, view, restore, keep); signed preview
  links and version restore on Pages
- ✅ Tests: success, validation failure, render failure, busy lease, fencing, lost lease, rollback after a component
  upgrade (byte-identical), damaged artifact, stale rollback, unauthorized access, expired/tampered/foreign links,
  route conflicts, retention, restore to draft

Accept: publish, break, roll back — demonstrated with steps you can reproduce ✅ (`e2e/publish_check.py`, milestone report).

## 1.5 Content and media management

- ✅ Content types and safe generated collection DocTypes (D3 safeguards)
- ✅ Standard collections: Services, Industries, Projects/Case studies
- ✅ Studio Asset: private originals, derivatives (WebP sizes; AVIF later, R33), alt/credit/licence, reference tracking
- ✅ Promotion of referenced derivatives at publish; draft media never public (C9)
- ✅ Basic administrative editing (Desk forms + shell lists)
- ✅ Collection detail pages in publications (one route per approved record)

Accept: draft image not reachable publicly; published image served from content-addressed path ✅ (`e2e/content_media_check.py`, `tests/test_content_media.py`).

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
