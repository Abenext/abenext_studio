# Abenext Studio — Screen Implementation Matrix

| | |
|---|---|
| **Version** | 0.2 (Phase 0B) |
| **Date** | 28 November 2026 |
| **Purpose** | Map every screen in `ui-ux.md` to real DocTypes, APIs, permissions, states, phase and acceptance tests, and replace each prototype simulation with its production mechanism |
| **References** | Architecture `phase-0.md` v0.2 (§ numbers below), UI/UX `ui-ux.md` |

**Role abbreviations:** SA Studio Administrator · WD Website Designer · CE Content Editor · WP Website Publisher · MM Media Manager · AV Analytics Viewer. "All" = any Studio role.

---

## 1. Prototype simulation → production mechanism

| Prototype behaviour | Production mechanism | Arch § |
|---|---|---|
| In-memory website state, lost on reload | Studio DocTypes with `draft_rev`; server-side drafts | 6 |
| Wizard state in the tab | `Studio Website.onboarding_state`, saved per step | 15.3 |
| Generate draft instantly | "Create website from package" transactional install with idempotency key and step log | 12.4–12.5 |
| Template thumbnails are concept images | Previews generated from package sample data by the real renderer; concept packages not installable | 12.3 |
| "Included in this concept" list | `compatibility_report` from the registry | 12.1 |
| Canvas re-render in the browser | Server `render_section` (same renderer) swapped into the iframe via postMessage | 15.4 |
| Device buttons scale the canvas | Iframe at true viewport widths | 15.4 |
| Undo/redo of local edits | Client op-log per document + revision-checked saves | 13.6 |
| "Saved" indicator always | Status from the server response (rev n) or Conflict/Offline/Failed | 13.6 |
| Media "Use in hero" swaps an image | Asset picker sets a Studio Asset link in props; private until published | 16 |
| Motion preview tiles | Real preset modules from the motion registry | 9 |
| Integration "Request connection" toggle | Capability setup → Test → Enable | 19.1 |
| Readiness checklist (illustrative) | `validate` report + checklist API | 13.3 |
| Domain placeholder | Server-side DNS/HTTPS checks with timestamps | 17.4 |
| Simulate publish | Lease → capture → validate → render artifacts → CAS pointer (**built in 1.4**, Publish screen) | 13 |
| Restore prior settings | Restore to draft (revision) vs Roll back live (publication pointer) | 13.7 |

## 2. Role × action matrix (server-enforced)

| Action | SA | WD | CE | WP | MM | AV |
|---|---|---|---|---|---|---|
| View Overview, pages, history | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Edit `x-role: content` props | ✓ | ✓ | ✓ | – | – | – |
| Edit design props, variant, style, motion, order, visibility, bindings | ✓ | ✓ | – | – | – | – |
| Add/duplicate/delete sections, pages, blocks; edit menus | ✓ | ✓ | – | – | – | – |
| Edit theme/branding | ✓ | ✓ | – | – | – | – |
| Create/edit/approve collection records | ✓ | ✓ | ✓ | ✓ (approve) | – | – |
| Upload/replace/archive media | ✓ | ✓ | ✓ (upload, alt/credit) | – | ✓ | – |
| Publish, roll back, pin | ✓ | – | – | ✓ | – | – |
| Restore to draft | ✓ | ✓ | ✓ (collections) | – | – | – |
| Add/install/update/switch/export packages | ✓ | – | – | – | – | – |
| Capabilities, data sources, forms targets | ✓ | – | – | – | – | – |
| View enquiries (personal data) | ✓ | – | – | ✓ | – | counts only |
| Studio settings, retention, onboarding restart | ✓ | – | – | – | – | – |

Users can hold several roles (e.g. WD + WP).

## 3. Screens

### 3.1 Welcome — `/studio/welcome` (PNG 01)

| Item | Detail |
|---|---|
| DocTypes | Studio Website (exists?), Studio Settings |
| APIs | `website.get_overview` (returns `{exists, existing_site_detected, home_source}`) |
| Permissions | All Studio roles can view; Create requires SA or WD |
| States | First run; existing site detected; no permission |
| Phase | Minimal in 2 (abenext.com already exists → Overview); full in 3 |
| Tests | Guest → login redirect; existing `home_page` hook detected and unchanged after visiting; Create hidden for CE |

### 3.2 Template library — `/studio/templates` (02)

| Item | Detail |
|---|---|
| DocTypes | Studio Template, Studio Template Version, Studio Template Installation |
| APIs | `templates.list_library(filters)`, `templates.add_package(file)` |
| Permissions | View: SA, WD; Add package: SA |
| States | Empty library; concept vs production; installed; update available; invalid package |
| Phase | 3 |
| Tests | Concept package Install disabled; malicious package suite rejected on add; filters return correct sets |

### 3.3 Template detail — `/studio/templates/:id` (03)

| Item | Detail |
|---|---|
| DocTypes | Studio Template Version (manifest, previews) |
| APIs | `templates.get_package`, `templates.compatibility_report`, `preview.get_preview_token(scope=package)` |
| Permissions | SA, WD |
| States | Compatible; blocked (missing component/capability) with list; preview loading/error |
| Phase | 3 |
| Tests | Missing component major → Install disabled with exact id/version; preview iframe noindex + no-store headers |

### 3.4 Wizard — `/studio/new/:step` (04–06)

| Item | Detail |
|---|---|
| DocTypes | Studio Website (`onboarding_state`), Studio Theme (temp draft), Studio Template Installation, Studio Asset (logo) |
| APIs | `onboarding.get_onboarding`, `onboarding.save_onboarding_step(step, data, base_rev)`, `onboarding.generate_draft(idempotency_key)`, `capabilities` (`company-import`), `media.upload` |
| Permissions | SA, WD; ERPNext Company import requires read permission on Company |
| States | Resume; step validation; preview refreshing; generating (steps); failed (Retry/Clean up); existing site notice |
| Phase | 3 |
| Tests | Close tab at step 3 → resume at 3 with values; double Generate → one installation; forced failure at assets step → clean-up removes all created records/files; live site unchanged; no publication created |

### 3.5 Overview — `/studio/overview` (07)

| Item | Detail |
|---|---|
| DocTypes | Studio Website, Studio Publication, Studio Page (`draft_rev` vs `published_rev`), Studio Revision (activity), capability status |
| APIs | `website.get_overview`, `website.get_checklist` |
| Permissions | All; actions shown per role |
| States | Draft-only; live; unpublished changes; checklist items pending; no analytics; capability not set up |
| Phase | 2 |
| Tests | Unpublished count matches documents with `draft_rev > published_rev`; checklist item "No sample content" turns ✓ only after samples replaced/approved; no numeric analytics rendered when not configured |

### 3.6 Pages list and page settings — `/studio/pages`, `/studio/pages/:page/settings`

| Item | Detail |
|---|---|
| DocTypes | Studio Page, Studio Route, Studio Redirect |
| APIs | `pages.list_pages`, `pages.create_page`, `pages.set_page_seo(base_rev)`, `pages.delete_page` |
| Permissions | View all; create/delete/settings WD, SA; SEO text fields CE allowed (content role) |
| States | Route conflict (reserved/other app); delete impact (live route → suggest redirect) |
| Phase | 2 |
| Tests | Reserved route `/orders` rejected with owning app; duplicate route rejected; deleting a live page proposes a 301 redirect |

### 3.7 Visual editor — `/studio/editor/:page` (08–10)

| Item | Detail |
|---|---|
| DocTypes | Studio Page (+ Section), Studio Block, Studio Theme, Studio Asset, Studio Draft Lock, Studio Revision |
| APIs | `pages.get_page`, `pages.save_page(base_rev, ops)`, `sections.add_section/move_section/duplicate_section/set_hidden/remove_section/detach_block`, `sections.render_section`, `registry.list_components/get_component_schema/list_presets/list_icons`, `preview.get_preview_token`, `media.list_assets/upload` |
| Permissions | Content mode: CE+; Designer: WD, SA; field-level by `x-role`; Publish button WP |
| States | Saving/Saved/Unsaved/Offline/Failed/Conflict; presence ("X is editing"); unavailable component; invalid field (blocks publish, not save); session expired |
| Phase | 2 (Desk fallback in 1) |
| Tests | CE sending design prop → 403 with path; stale `base_rev` → 409 and conflict UI keeps local change; keyboard reorder announces position; iframe ignores messages from other origins/windows; device widths render true breakpoints (assert computed layout at 390); duplicate creates a new `section_id`; delete of a block-referenced section warns; preview never cached |

### 3.8 Branding — `/studio/branding` (11)

| Item | Detail |
|---|---|
| DocTypes | Studio Theme (+ Theme Font), Studio Website (logo/favicon), Studio Asset |
| APIs | `theme.get_theme`, `theme.save_theme(base_rev)`, `theme.contrast_report`, `media.upload` |
| Permissions | WD, SA |
| States | Contrast failures (blocking pairs vs warnings); font licence missing; unsaved |
| Phase | 2 |
| Tests | Changing `action` token updates all components in a publication (visual diff); failing text pair blocks publish; fonts only from licensed list |

### 3.9 Motion — `/studio/motion` (12)

| Item | Detail |
|---|---|
| DocTypes | (registry, code); section `animation` JSON when targeted from the editor |
| APIs | `components.list_presets` (1.3); section `animation` saved through `pages.save_page` (validated per preset) |
| Permissions | View all; apply WD, SA |
| States | Reduced motion (static previews); incompatible preset (disabled with reason) |
| Phase | **Preview screen built in 1.3** (live previews from the real runtime, option validation, replay); applying presets to sections in Phase 2 |
| Tests | Options outside schema rejected; reduced-motion public render shows final state; loops >5 s render a pause control |

### 3.10 Media — `/studio/media` (13)

| Item | Detail |
|---|---|
| DocTypes | Studio Asset (+ Derivative), File (private), Studio Publication Asset |
| APIs | `media.upload` (chunked), `media.list_assets`, `media.update_asset_meta`, `media.replace_asset`, `media.archive_asset`, `media.asset_references` |
| Permissions | Upload: MM, WD, SA, CE; meta: MM, CE (alt/credit), SA (redistributable); archive: MM, SA |
| States | Upload progress/error (type, size, dimensions, quota); processing; draft-only vs published; referenced (archive blocked) |
| Phase | 2 (pipeline in 1) |
| Tests | MIME spoof rejected; decompression bomb rejected; EXIF removed; SVG script stripped; draft asset URL 403 for guests; archiving a draft-referenced asset blocked; published asset remains reachable after draft deletion |

### 3.11 Content — `/studio/content…` (14)

| Item | Detail |
|---|---|
| DocTypes | Studio Content Type, generated collections (e.g. Studio Case Study) |
| APIs | `content.list_types`, `content.list_records`, `content.get_record`, `content.save_record(base_rev)`, `content.set_status` |
| Permissions | CE, WD, SA edit; approve: WD, WP, SA |
| States | Empty collection; sample records; Draft/Approved/Archived; conflict |
| Phase | 2 (Desk forms in 1) |
| Tests | Only Approved records in publication; sample record blocks publish unless confirmed; Testimonial cannot be approved without `permission_confirmed` |

### 3.12 Navigation — `/studio/navigation`

| Item | Detail |
|---|---|
| DocTypes | Studio Menu (+ Item), Studio Block (header/footer) |
| APIs | `menus.get_menu`, `menus.save_menu(base_rev)`, `blocks.get_block`, `blocks.save_block(base_rev)` |
| Permissions | WD, SA |
| States | Broken link (page excluded/deleted) flagged; nesting limit |
| Phase | 2 |
| Tests | Link to a deleted page blocks publish with location; keyboard reorder works |

### 3.13 Forms and enquiries — `/studio/forms`, `/studio/enquiries`

| Item | Detail |
|---|---|
| DocTypes | Studio Form (+ Field), Studio Form Submission, Lead (ERPNext, optional) |
| APIs | `connect.list_forms`, `connect.save_form`, `connect.list_submissions`; public `public.submit_form` |
| Permissions | Forms: SA (targets), WD (fields/labels); enquiries: SA, WP; AV counts only |
| States | Capability absent (Studio inbox); spam blocked counts; stale form version (public 409) |
| Phase | 2 (submit handler in 1) |
| Tests | Rate limit 429; honeypot silently accepted; form_version mismatch → 409 after grace; Lead created/commented with ERPNext, Submission without |

### 3.14 Connect — `/studio/connect` (15)

| Item | Detail |
|---|---|
| DocTypes | Studio Capability, Studio Data Source |
| APIs | `connect.list_capabilities`, `connect.test_capability`, `connect.set_capability` |
| Permissions | SA |
| States | Not available (requires ERPNext); not set up; connected (tested time); error (reason); coming later (disabled) |
| Phase | 2 (lead-capture), 3 (company-import), 5 (catalogue) |
| Tests | No "Connected" status without a passing test; disabling switches forms to the Studio inbox; data source returns only allowlisted fields and fixed-filter records |

### 3.15 Publish and domains — `/studio/publish` (16)

| Item | Detail |
|---|---|
| DocTypes | Studio Publication (+ Route, Asset), Studio Website (`live_publication`, `publication_seq`) |
| APIs | `publish.validate`, `publish.publish(notes)`, `publish.publication_status(seq)`, domain check endpoint (`website.check_domain`) |
| Permissions | View: all; Publish: WP, SA |
| States | Validating; blocked; ready; publishing (capturing/validating/rendering/going live); live; failed (live unchanged); DNS pending; HTTPS missing/expiring |
| Phase | 2 (engine in 1) |
| Tests | Concurrent publishes → one Live; lease expiry → CAS fail safe; crash mid-render → live unchanged; cache keys include seq; DNS status never "Verified" without a check |

### 3.16 Revision history — `/studio/history` (17)

| Item | Detail |
|---|---|
| DocTypes | Studio Publication, Studio Revision |
| APIs | `publish.list_publications`, `publish.rollback(seq)`, `publish.pin(seq)`, `publish.restore_to_draft(source)`, `publish.compare_revisions` |
| Permissions | Rollback/pin: WP, SA; restore to draft: WD (structure/theme), CE (collections), SA |
| States | Live, pinned, superseded, purged (not listed); rollback confirmation; restore creates a pre-restore revision |
| Phase | 2 |
| Tests | Upgrade-then-rollback byte-identical HTML; rollback doesn't change drafts; restore doesn't change live; purged publications not offered |

### 3.17 Settings — `/studio/settings`

| Item | Detail |
|---|---|
| DocTypes | Studio Settings, Studio Website |
| APIs | `website.update_site_info(base_rev)`, settings endpoints |
| Permissions | SA (all); WD/CE: site info fields marked content |
| States | Restart onboarding confirmation; retention change preview |
| Phase | 2 |
| Tests | Retention change never purges live/pinned; reserved routes list read-only |

### 3.18 Package import/export, template update/switch — `/studio/import`, `/studio/export`, `/studio/templates/updates/:installation`

| Item | Detail |
|---|---|
| DocTypes | Studio Template (+ Version, Installation), all draft DocTypes |
| APIs | `templates.add_package`, `templates.import_pages`, `templates.export_package(allowlist)`, `templates.plan_update`, `templates.apply_update`, `templates.plan_switch`, `templates.apply_switch` |
| Permissions | SA |
| States | Validation errors; compatibility blocked; three-way conflicts; export blocked by non-redistributable assets |
| Phase | 3 (import/export), 4 (update/switch) |
| Tests | Export contains no contact fields, users, Leads, keys or unmarked records; update never re-adds deleted sections; switch keeps all collection data; pre-update backup created |

### 3.19 Protected preview — `/studio/preview/:page`

| Item | Detail |
|---|---|
| DocTypes | Draft DocTypes (read), Studio Publication (preview a retained publication) |
| APIs | `preview.get_preview_token`; server-rendered route |
| Permissions | Logged-in user with read permission on the website; token bound to user, scope, page, expiry |
| States | Expired token (refresh); no permission |
| Phase | 2 (route in 1) |
| Tests | Guest 403; token reuse by another user 403; headers `no-store` + `noindex`; preview output never stored under live cache keys |

## 4. Cross-cutting acceptance gates (from the brief)

| Gate | Verified by |
|---|---|
| Live site unaffected by installation and drafts | E2E: install, wizard, edits → live artifact checksum unchanged |
| Same-renderer preview | Golden test: preview HTML minus preview attributes == published route HTML |
| Consistent design at desktop/tablet/mobile | Playwright visual baselines at 1440/1024/768/390 |
| No raw JSON for ordinary editing | E2E as CE and WD: complete the edit/publish journey with no JSON view |
| Change heading/photo/brand, add/reorder section, motion, publish, restore after upgrade | E2E journey + upgrade-then-rollback test |
| Malicious package rejection | Package security suite |
| Concurrent editing protection | Concurrency suite (409, CAS) |
| Permission and guest-data tests | Security suite |
| Clean Frappe-only install | CI matrix |
| Two substantially different websites without engine changes | Phase 3: Elevate + Canvas from packages |
| Non-technical onboarding | Moderated usability test (Phase 3) |
| Keyboard, responsive, no-JS, reduced motion, performance, SEO, forms | axe, keyboard E2E, no-JS render test, Lighthouse budgets, SEO checker, form suite |
| No fabricated analytics or fake status | Review checklist + tests asserting statuses come from API responses |
