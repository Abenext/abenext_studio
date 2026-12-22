# Abenext Studio — Phase 0 Architecture

| | |
|---|---|
| **Product** | Abenext Studio (technical app name `abenext_studio`) |
| **Document status** | **Approved** v0.3 (29 Nov 2026). Development authorised; Phase 1 in progress |
| **Version** | 0.3 (v0.2 + approval of D11–D16 + corrections C1–C10, §32) |
| **Date** | 28 November 2026 |
| **Companion documents** | `docs/design/ui-ux.md` (product UX), `docs/design/implementation-matrix.md` (screen → DocType/API/permission/phase/test) |
| **Design baseline** | Abenext Studio UI/UX handoff, 28 Nov 2026 (17 screens + offline prototype) |
| **First implementation** | abenext.com → template **Elevate** |
| **Validation milestone** | abenext.com + **Canvas** (Design 360 Tshirts) on a separate clean site |
| **Classification** | Internal. Contains infrastructure details; do not ship in public repositories or templates |

> **Conventions.** **⚑ Decision** items need your explicit approval. **Verify** items must be checked against the exact versions we install. "Must" means a release gate; "should" means a strong default that can be changed with a recorded reason.

---

## Change log (0.2 → 0.3, 29 Nov 2026)

| Area | Change |
|---|---|
| Decisions | D11–D16 **approved** (§31). D5 refined: Vue 3 shell without a frappe-ui dependency for now (decision R1, `docs/development/decisions.md`) |
| Corrections | C1–C10 recorded with their resolutions (§32). Onboarding now uses a separate **Studio Onboarding Session** instead of `Studio Website.onboarding_state` (§15.3 superseded by §32.1) |
| Status | Development authorised in an isolated environment. Progress is tracked in `docs/development/progress.md` |

## Change log (0.1 → 0.2)

| Area | Change |
|---|---|
| Decisions | D1–D10 recorded with the conditions you set; new decisions D11–D16 added (§31) |
| Product shell | Dedicated authenticated Studio app at `/studio` (Vue 3 + frappe-ui), separate from Desk; Desk workspace keeps admin/technical config (§15) |
| Publishing | Publications are now **immutable pre-rendered artifacts** (HTML per route, hashed CSS/JS, content-addressed media). Rollback reproduces the original visual result even after code upgrades (§13, §14) |
| Concurrency | Optimistic revision tokens, conflict responses, bounded autosave, publish lock with fencing and compare-and-swap live pointer (§13.4–13.6) |
| Caching | Cache keys include site, host and publication id, so post-commit invalidation failure cannot serve mixed versions (§14.3) |
| Data model | Explicit `variant`/`style`; **Studio Block** (reference vs detached copy) replaces "global block page"; stable section ids with `origin_id`; typed data bindings; content status; route registry with reserved routes; installation states; token completeness (§6) |
| Media | New **Studio Asset** DocType (Frappe File lacks needed metadata). Drafts stay private; publication promotes approved derivatives to immutable public paths; reference-aware retention (§16) |
| Components | Limited safe **composition primitives** for genuinely different templates (§7.5, ⚑ D11) |
| Templates | Declarative packages vs trusted code packs separated; six distinct operations defined (add to library, create website, import page, add section, update, switch) (§12, §20) |
| Security | Preview token scoping, postMessage contract, CSP, generated-DocType safeguards, package bomb/duplicate-path checks, transactional installs (§18) |
| Environment | Clean dedicated benches; **standard migrations** are the release process for Studio; `reload_doc` is not (§21) |
| Roadmap | Phases 0A/0B added; Phase 2 is the dedicated Studio UI; private beta before library growth (§26) |

---

## Contents

1. Current website architecture assessment
2. Recommended application architecture
3. Existing code that can be reused
4. Existing code requiring refactoring
5. Folder and module structure
6. DocTypes, fields and relationships
7. Component registry, schemas and composition primitives
8. Example component configuration
9. Animation registry
10. Theme and design tokens
11. Structured content model
12. Template packages and library operations
13. Draft, preview, publish, rollback and concurrency
14. Public rendering strategy
15. Studio application shell and visual editor
16. Media management
17. Routing, domains and SEO
18. Permissions and security
19. Optional ERPNext integration
20. Template versioning, updates and switching
21. Development, staging and release environment
22. Migration of the existing website
23. Automated testing strategy
24. Licensing considerations
25. Technical risks and trade-offs
26. Phased roadmap
27. Effort estimate, assumptions and dependencies
28. Acceptance criteria per phase
29. Glossary
30. Open questions
31. Decision record

---

## 1. Current website architecture assessment

### 1.1 Environment (as of 28 Nov 2026)

| Item | State |
|---|---|
| Server | Shared production bench with seven sites (abenext.com, design360tshirts.ae and client/company sites) |
| Resources | ~3.8 GB RAM, ~64% used at last check |
| Versions | Frappe 15.116.1, ERPNext 15.118.3 (`version-15`) |
| abenext.com apps | frappe, erpnext, abenext_website |
| ERPNext core | **23 locally modified files** (Lead, Sales Invoice, Journal Entry, `patches.txt`, ~15 workspaces). Lead `city` links to `City` from `operations_management`; neutralised on abenext.com only by a site-level Property Setter |
| Current deploy practice | Zip upload → targeted `reload_doc` for DocTypes → `bench build --app` → cache clear → restart. No `bench migrate` on this bench, because migrate has broken shared sites before |

### 1.2 Application anatomy (`abenext_website`)

```
abenext_website/
├── api.py                 submit_enquiry → Lead (guest, POST, rate-limited 5/h, honeypot)
├── website.py             asset versioning, image discovery, site settings with defaults
├── projects.py            11 built-in case studies + reader for Website Project records
├── cms.py                 one-time import into content forms
├── abenext_website/       module: Website Project (+ Step, Deliverable, Image), Abenext Website Settings, workspace
├── templates/             own base layout; header, footer, Lucide icon macro (53 icons), project macro
├── www/                   home, contact, work, work_detail (rule /work/<slug>)
└── public/
    ├── css/abx.css        ~92 KB single file: tokens + all components + layered override blocks
    ├── js/abx.js          ~26 KB vanilla JS, ~24 behaviours; no framework, no GSAP
    ├── fonts/             Manrope, Inter, IBM Plex Mono (self-hosted woff2, SIL OFL 1.1)
    └── images/            ~0.75 MB webp (industries, workspace, project photos)
```

### 1.3 Strengths to keep

- Fast, framework-free public pages; server-rendered Jinja; self-hosted fonts.
- Correct progressive enhancement: visible without JS, early reveals, sweep for fast scrolling, reduced motion, pause control for loops.
- CSS custom-property tokens already exist.
- Behaviours are effectively modular (reveal, path draw, scene cycler, rotator, counters, tabs, menus, timeline progress, scroll-synced workflow, demo engine, lightbox, spotlight, parallax).
- A first CMS bridge exists (Website Project + settings with fallback).

### 1.4 Weaknesses to fix

| Weakness | Consequence |
|---|---|
| Page structure hard-coded in `home.html` (~43 KB) | No reordering, hiding or reuse without code |
| `abx.css` layered overrides; literal hex values in components | Central branding incomplete; hard to split per component |
| Content in three places (templates, `projects.py`, DocTypes) | No single source of truth |
| Hard-coded nav/footer; Abenext copy inside JS demos | Not editable; not portable |
| Saving a record changes the live site immediately | No preview, no rollback |
| Shared bench with modified ERPNext and low RAM | Unsafe for development and for standard migrations |

**Conclusion.** Keep the visual layer and motion system; change where structure and content come from, and add an immutable publication model.

---

## 2. Recommended application architecture

### 2.1 Build approach (⚑ D1 approved with conditions)

An **independent, section-based engine** in a new app, `abenext_studio`. Frappe Builder is not a dependency. Builder moved from AGPL-3.0 to MIT starting with v1.31.0 (not retroactive), so MIT-licensed code may be reused where useful, verified per file and attributed. Builder pages can coexist on a site as a free-form escape hatch.

### 2.2 Layers

```mermaid
flowchart TB
    subgraph Shell["Studio app shell /studio (authenticated, Vue 3 + frappe-ui)"]
        DASH[Dashboard] --- WIZ[Onboarding wizard]
        ED[Visual editor] --- LIB[Template library]
        BR[Branding] --- MO[Motion] --- ME[Media] --- CO[Content] --- CN[Connect] --- PU[Publish & history]
    end
    subgraph Desk["Frappe Desk (admin & technical)"]
        WS[Abenext Studio workspace] --- ADM[Settings · roles · data sources · forms · redirects]
    end
    subgraph Engine["abenext_studio engine (Python)"]
        API[Studio API<br/>permission-checked, revision-checked]
        REG[Component registry] --- ANI[Animation registry] --- THM[Theme compiler]
        CNT[Content model<br/>generated collection DocTypes]
        PUB[Publisher<br/>validate → render → artifact → CAS pointer]
        TPL[Package engine<br/>declarative import/export]
        MED[Asset pipeline<br/>private drafts → public immutable]
        INT[Capabilities<br/>forms, allowlisted data sources]
    end
    subgraph Runtime["Public runtime (guest)"]
        RT[Studio page renderer<br/>serves artifact HTML by route]
        DYN[Dynamic endpoints<br/>forms · allowlisted data]
        ST[Static: /files/studio/a/… hashed CSS/JS/media]
    end
    ERP[(ERPNext — optional)]
    Shell --> API
    Desk --> API
    API --> REG & ANI & THM & CNT & PUB & TPL & MED & INT
    PUB --> RT
    PUB --> ST
    RT --> DYN
    INT --> ERP
```

### 2.3 Guiding rules

1. **Engine code knows nothing about Abenext.** All Abenext content, branding, menus and demo data live in website data or the Elevate package.
2. **The public runtime serves published artifacts only.** It never reads drafts, never renders from live draft tables, never exposes arbitrary DocTypes.
3. **One renderer.** Draft preview, publication rendering and the editor canvas all call the same Python component renderer.
4. **Code-defined components and presets; data-defined usage.** Ordinary administrators never write executable code.
5. **Frappe required, ERPNext optional** (⚑ D2). ERPNext capabilities activate only when ERPNext is installed and an administrator enables them.
6. **Customer ownership.** Installing a template creates independent customer data with provenance; it never live-links to the package.
7. **Drafts only.** Every Studio operation (wizard, template install, update, switch, restore) writes drafts. Only Publish and Rollback change the live website, and both need the Website Publisher role.
8. **Status from the backend.** The UI shows Saving/Saved/Conflict/Publishing/Published only from server responses. There are no simulated states, fabricated metrics or fake "connected" badges.

---

## 3. Existing code that can be reused

| Existing asset | Becomes | Notes |
|---|---|---|
| `abx_base.html` meta/OG/canonical/JSON-LD | Renderer base layout | Values from page SEO + website |
| Header (mega menus, keyboard, mobile) | `nav.header-mega` component, used by a Studio Block | Items from Studio Menu |
| Footer | `nav.footer-columns` component, used by a Studio Block | |
| Icon macro (53 Lucide icons) | Engine icon registry | Icon becomes a field type |
| Hero with product stage, scene cycler, rotator, counters | `hero.product-stage` showcase component | Scenes/rows/KPIs become props |
| Service highlights panel | `features.highlight-panel` | |
| Service grid, illustrations, module diagram | `features.service-grid`, `diagram.module-hub` | Illustrations from an illustration registry |
| AI tabs + demo engine | `showcase.app-demo-tabs` + `demo-sequence` preset | Demo scripts become data |
| Industry photo cards | `cards.photo-grid` bound to a collection | |
| Projects explorer, zig-zag workflow | `collection.case-study-explorer`, `diagram.workflow-zigzag` | Bound to Case Study collection |
| Approach timeline, why section, CTA | `timeline.progress`, `content.split-list`, `cta.band` | |
| Contact page form | `form.enquiry` + Studio Form | |
| `/work`, `/work/<slug>` | Collection list/detail pages | Same routes preserved |
| `api.submit_enquiry` | Studio Form handler (Lead capability) | Rate limit + honeypot kept |
| Reveal/sweep, path draw, tabs, lightbox, spotlight, parallax, scroll sync | Animation presets | §9 |
| Fonts, photos | Template assets | Subject to licence register (§24) |
| Website Project records | Migration source → Case Study collection | |

## 4. Existing code requiring refactoring

| Item | Refactor |
|---|---|
| `abx.css` | Split into generated `tokens.css`, `base.css` and one scoped CSS file per component; delete superseded override blocks and dead rules |
| Literal hex colours | Replace with semantic tokens (§10) |
| `home.html` | Becomes seed data: a Studio Page with ordered sections and props |
| `projects.py` constants | Elevate sample content (sanitised) + abenext.com's real collection records |
| `abx.js` | `motion-core.js` (visibility guarantees, observers, scheduler) + preset modules + component behaviours; only used modules bundled per publication |
| Hard-coded nav/footer and settings | Studio Menu, Studio Block, Studio Website |
| Abenext strings inside JS demos | Component props |
| mtime cache busting | Content-hashed artifacts |

---

## 5. Folder and module structure

```
abenext_studio/                                  repository root (private, ⚑ D8)
├── pyproject.toml                               required_apps = ["frappe"]
├── abenext_studio/
│   ├── hooks.py                                 page_renderer, roles, scheduler (cleanup), boot info, fixtures
│   ├── patches.txt                              standard Frappe patches (Studio's own only)
│   ├── studio_core/                             module: Website, Page, Block, Menu, Theme, Publication, Revision,
│   │                                            Route, Redirect, Settings, Draft Lock
│   ├── studio_content/                          module: Content Type + generated collections ("Studio Content" module)
│   ├── studio_media/                            module: Asset, Asset Derivative (child)
│   ├── studio_templates/                        module: Template, Template Version, Template Installation
│   ├── studio_connect/                          module: Form, Form Field, Form Submission, Data Source, Capability
│   ├── api/                                     whitelisted endpoints grouped by area (§15.6)
│   ├── engine/
│   │   ├── registry.py         component/preset/illustration registries; compatibility checks
│   │   ├── schema.py           JSON-schema validation (props, animation, tokens, manifests)
│   │   ├── render.py           component renderer (shared by preview and publisher)
│   │   ├── publish.py          capture → validate → render → artifact → CAS pointer
│   │   ├── artifacts.py        artifact storage, checksums, retention
│   │   ├── runtime.py          StudioPageRenderer (page_renderer hook)
│   │   ├── packages.py         package import/export, safe extraction, transactional install
│   │   ├── collections.py      generated DocType creation and additive migrations
│   │   ├── assets.py           media validation, derivatives, promotion
│   │   ├── sanitize.py         rich-text allowlist, URL rules, SVG sanitiser
│   │   ├── capabilities.py     forms, data sources, ERPNext detection
│   │   └── preview.py          preview tokens, preview rendering
│   ├── components/<id>/                         component.json · template.html · style.css · behaviour.js? · preview.webp
│   ├── motion/                                  motion-core.js · presets/*.js · presets/*.json
│   ├── illustrations/                           SVG illustrations (service cards etc.), sanitised at build
│   ├── public/                                  studio shell build output, base CSS, engine fonts
│   ├── frontend/                                Vue 3 + frappe-ui source of the Studio shell (built by Frappe build)
│   ├── templates/                               runtime base layout, error pages
│   ├── www/studio.html                          shell entry (authenticated)
│   └── tests/                                   python unit/integration tests
├── packages/                                    first-party template packages (unpacked, versioned)
│   ├── elevate/
│   └── canvas/
├── e2e/                                         Playwright: visual, accessibility, editor flows
└── docs/
    ├── architecture/phase-0.md
    ├── design/ui-ux.md
    ├── design/implementation-matrix.md
    ├── components/                              generated component reference
    └── licences/register.md
```

Third-party apps register components, presets and illustrations through hooks (`studio_components`, `studio_animation_presets`, `studio_illustrations`). These are **trusted code packs**, installed by a system administrator as Frappe apps, never through Studio package import.

---

## 6. DocTypes, fields and relationships

Principle: the fewest DocTypes that keep the model safe. Use native child tables for owned rows, and JSON only for schema-validated props, style and animation options.

### 6.1 Relationship diagram

```mermaid
erDiagram
    STUDIO_WEBSITE ||--|| STUDIO_THEME : uses
    STUDIO_WEBSITE ||--o{ STUDIO_PAGE : has
    STUDIO_WEBSITE ||--o{ STUDIO_BLOCK : has
    STUDIO_WEBSITE ||--o{ STUDIO_MENU : has
    STUDIO_WEBSITE ||--o{ STUDIO_ROUTE : registers
    STUDIO_WEBSITE ||--o{ STUDIO_REDIRECT : has
    STUDIO_WEBSITE ||--o{ STUDIO_FORM : has
    STUDIO_WEBSITE ||--o{ STUDIO_PUBLICATION : publishes
    STUDIO_WEBSITE ||--o| STUDIO_PUBLICATION : live_pointer
    STUDIO_WEBSITE }o--o| STUDIO_TEMPLATE_INSTALLATION : provenance
    STUDIO_PAGE ||--o{ STUDIO_PAGE_SECTION : sections
    STUDIO_PAGE_SECTION }o--o| STUDIO_BLOCK : references
    STUDIO_PAGE_SECTION }o--o| STUDIO_CONTENT_TYPE : binds_collection
    STUDIO_PAGE_SECTION }o--o| STUDIO_DATA_SOURCE : binds_source
    STUDIO_MENU ||--o{ STUDIO_MENU_ITEM : items
    STUDIO_PUBLICATION ||--o{ STUDIO_PUBLICATION_ROUTE : routes
    STUDIO_PUBLICATION ||--o{ STUDIO_PUBLICATION_ASSET : assets
    STUDIO_ASSET ||--o{ STUDIO_ASSET_DERIVATIVE : derivatives
    STUDIO_TEMPLATE ||--o{ STUDIO_TEMPLATE_VERSION : versions
    STUDIO_TEMPLATE_VERSION ||--o{ STUDIO_TEMPLATE_INSTALLATION : installed_as
    STUDIO_CONTENT_TYPE ||--|| GENERATED_COLLECTION : defines
    STUDIO_FORM ||--o{ STUDIO_FORM_FIELD : fields
    STUDIO_REVISION }o--|| ANY_STUDIO_DRAFT_DOC : snapshots
```

### 6.2 Shared fields on every Studio draft DocType

| Field | Purpose |
|---|---|
| `website` | Link Studio Website (always set; enables future multi-website isolation) |
| `draft_rev` | Int, incremented on every successful save; used for optimistic concurrency (§13.4) |
| `published_rev` | Int, `draft_rev` captured by the live publication; `draft_rev > published_rev` ⇒ unpublished changes |
| `origin_id` | Data, stable id from the template package (for three-way updates); empty for user-created records |

### 6.3 Core DocTypes

**Studio Settings** (single): default website, editor limits (autosave interval, max revisions), upload limits and allowed MIME types, preview token TTL, retention policy, feature flags (`erpnext_capabilities_enabled`), allowed embed providers.

**Studio Website**

| Field | Type | Notes |
|---|---|---|
| `website_name`, `slug` | Data | `slug` unique |
| `status` | Select | Draft · Live · Maintenance |
| `primary_domain` | Data | v1: equals the site's domain (⚑ D6) |
| `theme` | Link Studio Theme | |
| `home_page` | Link Studio Page | |
| `header_block`, `footer_block` | Link Studio Block | Global header/footer |
| `logo`, `logo_on_dark`, `favicon`, `default_og_image` | Link Studio Asset | |
| `company_name`, `tagline`, `contact_email`, `contact_phone`, `whatsapp`, `address`, `country` | Data / Small Text | Shared business info available to all components as `site.*` |
| `social_links` | Table Studio Social Link | |
| `live_publication` | Link Studio Publication, read-only | Changed only by publisher CAS (§13.5) |
| `publication_seq` | Int, read-only | Monotonic; fencing token for publishes |
| `installation` | Link Studio Template Installation | Provenance |
| ~~`onboarding_state`~~ | *removed* | Superseded by Studio Onboarding Session (§32.1, C1–C2) |

**Studio Theme**: `tokens` (JSON, complete token set validated by schema, §10), `fonts` (Table Studio Theme Font), `contrast_report` (JSON, read-only), shared fields.

**Studio Theme Font** (child): role (heading/body/mono), family, weights, `font_asset` (Link Studio Asset), `licence_ref`.

**Studio Page**

| Field | Type | Notes |
|---|---|---|
| `title` | Data | |
| `route` | Data | Unique per website (enforced via Studio Route, §6.4) |
| `page_type` | Select | Standard · Collection list · Collection detail |
| `collection` | Link Studio Content Type | Required for list/detail |
| `route_pattern` | Data | Detail pages: e.g. `/work/<slug>`; slug field from the content type |
| `sections` | Table Studio Page Section | Draft structure |
| `seo_title`, `seo_description`, `og_image` (Link Studio Asset), `canonical_override`, `noindex` | | |
| `status` | Select | Draft · Included · Excluded from site (excluded pages aren't published but are kept) |
| shared fields | | |

**Studio Page Section** (child) — resolves the v0.1 ambiguities

| Field | Type | Notes |
|---|---|---|
| `section_id` | Data | Stable, unique within the website (`s_` + 10 base32 chars). Generated server-side; duplicate creates a new id |
| `origin_id` | Data | Package section id for three-way updates |
| `label` | Data | Editor label |
| `mode` | Select | **Inline** (own props) · **Block reference** (renders a Studio Block, props not stored here) |
| `block` | Link Studio Block | Required when mode = Block reference |
| `component` | Data | Registry id, e.g. `hero.product-stage` (inline mode) |
| `component_version` | Data | Exact `MAJOR.MINOR.PATCH` resolved at insertion; the renderer uses the installed implementation of the same **major**; minor/patch must be backward compatible |
| `variant` | Data | Must be one of the component's declared variants |
| `style` | JSON | Token-based style options validated by the component schema |
| `props` | JSON | Validated by component `props_schema` |
| `animation` | JSON | `{target: {preset, options}}` validated against allowed presets |
| `binding_type` | Select | None · Collection · Data source |
| `binding_collection` | Link Studio Content Type | When binding_type = Collection |
| `binding_source` | Link Studio Data Source | When binding_type = Data source |
| `binding_options` | JSON | Limit, order and filters restricted to the binding's allowed fields |
| `anchor` | Data | Preserves `/#industries`-style anchors; unique per page |
| `visibility` | Select | All · Desktop and tablet · Mobile only |
| `hidden` | Check | Not published, kept in draft |

**Studio Block** (reusable section, e.g. header, footer, a shared CTA): `title`, `component`, `component_version`, `variant`, `style`, `props`, `animation`, `scope` (Global/Shared), shared fields. Sections reference blocks. **Detach** copies the block's current values into an inline section and breaks the reference (explicit action with confirmation). Deleting a block that is referenced is blocked and lists the referencing pages.

**Studio Menu** + **Studio Menu Item** (child): label, `link_type` (Page/Anchor/Collection item/External URL), `page`, `anchor`, `url` (validated), `parent_item` (one nesting level), icon, description, badge text, `opens_new_tab`.

**Studio Route** (route registry): `website`, `route`, `kind` (Page/Collection detail pattern/Redirect/Reserved), `ref_doctype`, `ref_name`; unique index (`website`, `route`). Maintained by page/redirect saves; used for conflict detection (§17.2).

**Studio Redirect**: `from_path`, `to_path`, `status_code` (301/302), `enabled`, shared fields.

**Studio Publication**: `seq` (from `publication_seq`), `status` (Capturing/Validating/Rendering/Ready/Live/Superseded/Failed/Purged), `base_publication`, `captured_revs` (JSON: doctype/name → draft_rev), `manifest` (JSON: routes, assets, form versions, engine/component versions, checksums), `artifact_path` (private), `validation_report` (JSON: blocking errors and warnings), `pinned` (Check), `published_by`, `published_on`, `notes`, child tables **Studio Publication Route** (route, html_sha256, size) and **Studio Publication Asset** (asset, derivative, public_path).

**Studio Revision**: `ref_doctype`, `ref_name`, `draft_rev`, `data` (JSON, full restorable state), `author`, `reason` (Autosave checkpoint/Manual/Pre-publish/Pre-restore/Template install), `size`. Bounded by §13.6.

**Studio Draft Lock**: soft presence and edit lease per `ref_doctype/ref_name`: `user`, `session`, `heartbeat_at`. Presence only; correctness comes from revision checks.

**Studio Content Type**: §11.

**Studio Asset**, **Studio Asset Derivative**: §16.

**Studio Form**, **Studio Form Field**, **Studio Form Submission**, **Studio Data Source**, **Studio Capability**: §19.

**Studio Template**, **Studio Template Version**, **Studio Template Installation**: §12 and §20.

### 6.4 Content status, routes and states (resolved)

| Thing | States | Rule |
|---|---|---|
| Collection record | Draft · Approved · Archived (+ `is_sample`) | Publication includes **Approved** records only; samples are flagged in the editor and blocked from publication unless explicitly confirmed ("Publish with sample content" is a blocking error by default) |
| Page | Draft · Included · Excluded | Excluded pages are not rendered or routed |
| Route | Unique per website across pages, detail patterns and redirects; reserved prefixes rejected (§17.2) | |
| Template installation | Pending · Installing · Installed · Failed · Rolled back | Idempotency key per installation; step log; cleanup on failure (§12.5) |
| Publication | Capturing → Validating → Rendering → Ready → Live/Superseded; Failed; Purged | Only the publisher transitions states |

### 6.5 Roles (⚑ D13)

| Role | Permissions |
|---|---|
| Studio Administrator | Everything: settings, roles, data sources, capabilities, template packages, retention, custom embed providers |
| Website Designer | Pages, sections (layout/style/motion), blocks, menus, theme, templates (draft operations) |
| Content Editor | Content props marked `content` in schemas, collections, media alt/credit; no layout/style/motion |
| Website Publisher | Publish, rollback, pin publications, domain checks |
| Media Manager | Upload, organise, replace and archive assets |
| Analytics Viewer | Read-only dashboard and enquiries counts |

Content mode vs Designer mode in the editor is **presentation only**. The server enforces field-level operations by role (§18.2).

---

## 7. Component registry, schemas and composition primitives

### 7.1 Component folder

```
components/hero.product-stage/
├── component.json     manifest + JSON Schema for props/style + field UI hints
├── template.html      Jinja macro render(props, style, ctx); only safe helpers
├── style.css          scoped to .stu-c-hero-product-stage; tokens only
├── behaviour.js       optional; registered module, receives (el, props); no eval, no network
└── preview.webp       library thumbnail
```

### 7.2 Manifest keys

| Key | Purpose |
|---|---|
| `id`, `version` | Stable id (`category.name`), SemVer |
| `name`, `category`, `description`, `preview`, `tags` | Library display |
| `props_schema` | JSON Schema (2020-12 subset); each property carries `x-role: content` or `x-role: design` for field-level permissions |
| `style_schema` | Token-based style options (background surface, spacing density, alignment) |
| `variants` | Named layouts with per-variant responsive rules |
| `field_ui` | Widget hints: text, rich-text (sanitised), image (Studio Asset), icon, link (page/anchor/url), select, list, colour-token, collection-binding |
| `defaults` | Default props/style |
| `responsive` | What may differ on mobile (variant swap, hidden elements) |
| `animations.targets` | Named targets with allowed presets and defaults |
| `data` | Accepted bindings (collection content types by schema signature, or data source shapes) |
| `engine` | Required engine range |
| `migrations` | `from_major → to_major` prop transformer (pure function, tested) |
| `a11y` | Declared landmarks/headings; checks run at publish |

### 7.3 Registry rules

- Loaded at boot from the engine and from apps declaring hooks; cached; validated (manifest schema, template present, CSS scoped, unique ids, presets exist).
- One implementation per **major** version is installed. Minor/patch updates must be backward compatible; major changes ship a tested migration and are applied to drafts only by an explicit "Upgrade section" action.
- Missing component or major on a draft section is shown as **Unavailable component**: the section stays in the draft, publication is blocked for that page with a clear reason, and nothing silently falls back.
- Templates use a restricted helper set: `icon()`, `img()`, `link()`, `t()`, `token()`, `items()` (bound data), `rich()` (pre-sanitised HTML).

### 7.4 Content vs design properties

Every prop carries `x-role` (`content` or `design`). Content Editors can change only `content` props on existing sections. Designers can change both, plus variant, style, animation, order and visibility. The API rejects disallowed changes with 403 and the field path.

### 7.5 Composition primitives (⚑ D11)

To make templates genuinely different, not recoloured Abenext, v1 adds a **small, safe composition layer** inside a single section type, `layout.compose`:

- Primitives: `container`, `stack` (row/column, gap, align), `grid` (1–4 columns with responsive breakpoints), `text` (heading level/body/eyebrow; sanitised), `image` (Studio Asset + aspect + focus), `button` (link + style token), `card` (surface token, padding, optional link), `icon`, `spacer`.
- Limits: depth ≤ 3, ≤ 40 nodes per section, tokens only (no raw CSS values beyond validated spacing/size enums), animations from presets.
- Stored as a validated tree in `props.tree`; rendered by the same engine, with no client-side templating.
- Purpose: let Canvas and Forge compose layouts not covered by showcase components. It is not a free-form canvas.

## 8. Example component configuration

Manifest excerpt (`hero.product-stage/component.json`):

```json
{
  "id": "hero.product-stage",
  "version": "1.0.0",
  "name": "Hero with product stage",
  "category": "hero",
  "engine": ">=1.0.0 <2.0.0",
  "variants": ["stage-right", "stage-below"],
  "style_schema": {
    "type": "object",
    "properties": {
      "background": { "enum": ["glow-grid", "plain", "tint"], "default": "glow-grid" },
      "path_motif": { "type": "boolean", "default": true }
    }
  },
  "props_schema": {
    "type": "object",
    "required": ["first_line", "accent"],
    "properties": {
      "eyebrow": { "type": "string", "maxLength": 60, "x-role": "content" },
      "first_line": { "type": "string", "maxLength": 60, "x-role": "content" },
      "rotating_words": { "type": "array", "maxItems": 6, "items": { "type": "string", "maxLength": 30 }, "x-role": "content" },
      "accent": { "type": "string", "maxLength": 30, "x-role": "content" },
      "last_words": { "type": "string", "maxLength": 40, "x-role": "content" },
      "lead": { "type": "string", "maxLength": 320, "x-role": "content" },
      "primary_cta": { "$ref": "#/$defs/link", "x-role": "content" },
      "secondary_cta": { "$ref": "#/$defs/link", "x-role": "content" },
      "stage": { "$ref": "#/$defs/stage", "x-role": "content" },
      "highlights": { "type": "array", "maxItems": 6, "items": { "$ref": "#/$defs/highlight" }, "x-role": "content" }
    },
    "$defs": {
      "link": { "type": "object", "properties": { "label": { "type": "string", "maxLength": 40 }, "target": { "$ref": "studio://link" } } },
      "stage": { "type": "object", "properties": {
        "window_title": { "type": "string" },
        "kpis": { "type": "array", "maxItems": 3, "items": { "type": "object", "properties": { "label": {"type": "string"}, "value": {"type": "number"}, "prefix": {"type": "string"}, "suffix": {"type": "string"} } } },
        "scenes": { "type": "array", "maxItems": 4, "items": { "type": "object", "properties": { "icon": {"$ref": "studio://icon"}, "title": {"type": "string"}, "rows": { "type": "array", "maxItems": 5, "items": { "type": "object", "properties": { "text": {"type": "string"}, "state": {"enum": ["ok", "review", "suggested"]}, "label": {"type": "string"} } } } } } },
        "sample_label": { "type": "string", "default": "Illustrative · sample data" } } },
      "highlight": { "type": "object", "properties": { "icon": {"$ref": "studio://icon"}, "title": {"type": "string"}, "text": {"type": "string"}, "target": {"$ref": "studio://link"} } }
    }
  },
  "animations": {
    "targets": {
      "entrance": { "allowed": ["hero-assemble", "reveal", "none"], "default": "hero-assemble" },
      "headline": { "allowed": ["rotator", "none"], "default": "rotator" },
      "stage": { "allowed": ["scene-cycle", "none"], "default": "scene-cycle" },
      "kpis": { "allowed": ["counter", "none"], "default": "counter" },
      "motif": { "allowed": ["path-draw", "signal-travel", "none"], "default": "path-draw" },
      "depth": { "allowed": ["pointer-depth", "scroll-depth", "none"], "default": "scroll-depth" }
    },
    "loops_require_pause_control": true
  }
}
```

Section instance (Studio Page Section row, shown as JSON):

```json
{
  "section_id": "s_7k2m9q4x1a",
  "origin_id": "elevate:home:hero",
  "mode": "inline",
  "component": "hero.product-stage",
  "component_version": "1.0.0",
  "variant": "stage-right",
  "style": { "background": "glow-grid", "path_motif": true },
  "props": {
    "eyebrow": "ERPNext partner",
    "first_line": "Your business,",
    "rotating_words": ["connected.", "automated.", "in control.", "FBR-ready."],
    "accent": "Intelligence",
    "last_words": "built in.",
    "primary_cta": { "label": "Book a consultation", "target": { "type": "page", "page": "contact" } },
    "secondary_cta": { "label": "Explore Abenext AI", "target": { "type": "anchor", "anchor": "abenext-ai" } }
  },
  "animation": {
    "entrance": { "preset": "hero-assemble", "options": { "duration": 900 } },
    "headline": { "preset": "rotator", "options": { "interval": 2600 } },
    "stage": { "preset": "scene-cycle", "options": { "interval": 5500 } }
  },
  "binding_type": "none",
  "visibility": "all",
  "hidden": 0
}
```

---

## 9. Animation registry

### 9.1 Guarantees

1. Content visible without JS; hidden-before-reveal styles apply only under `.stu-motion-ready`.
2. No blank areas: observers start ~20% before the viewport; a sweep reveals anything above 1.2× viewport height on scroll/hashchange/load; tab switches never hide content while an animation initialises.
3. Defaults: reveal 350–500 ms, stagger 60–90 ms (capped at 4 steps).
4. Reduced motion shows final states; loops longer than 5 s get a pause control (WCAG 2.2.2); finite demos get Replay.
5. No scroll hijacking: sticky storytelling uses CSS `position: sticky` and scroll progress, never wheel interception.
6. No executable code in data: presets are code; options are validated JSON emitted by the server as escaped `data-stu-opts`.

### 9.2 Preset definition

```json
{
  "id": "reveal",
  "version": "1.0.0",
  "module": "motion/presets/reveal.js",
  "targets": ["element", "group"],
  "options_schema": {
    "type": "object",
    "properties": {
      "direction": { "enum": ["up", "left", "right", "scale", "fade"], "default": "up" },
      "duration": { "type": "integer", "minimum": 150, "maximum": 900, "default": 450 },
      "delay": { "type": "integer", "minimum": 0, "maximum": 600, "default": 0 },
      "easing": { "enum": ["standard", "entrance", "exit"], "default": "entrance" },
      "stagger": { "type": "integer", "minimum": 0, "maximum": 120, "default": 70 },
      "trigger": { "enum": ["view", "load"], "default": "view" },
      "start": { "type": "number", "minimum": 0, "maximum": 0.5, "default": 0.2 }
    }
  },
  "devices": { "mobile": { "duration_factor": 0.85 }, "disable_on": [] },
  "reduced_motion": "final-state",
  "loops": false,
  "preview": "motion/previews/reveal.webm"
}
```

### 9.3 Preset catalogue (v1, from existing behaviours)

`reveal`, `hero-assemble`, `rotator`, `counter`, `typewriter`, `path-draw`, `signal-travel`, `scene-cycle`, `scroll-sync` (workflow spine, timeline fill), `scroll-depth`, `pointer-depth`, `sticky-showcase`, `marquee`, `hover-lift`, `sheen`, `spotlight`, `demo-sequence`, `gallery-lightbox`.

**Technology (⚑ D4):** vanilla IntersectionObserver, Web Animations API, CSS and SVG. No GSAP dependency unless a later licence review approves it. Publication bundles include only presets used by that website.

---

## 10. Theme and design tokens

### 10.1 Complete token set (validated, all required)

| Group | Tokens |
|---|---|
| Brand | `brand`, `brand-on` (text on brand) |
| Action | `action`, `action-hover`, `action-active`, `action-on`, `action-disabled`, `action-disabled-on` |
| Text | `ink`, `ink-muted`, `ink-subtle`, `ink-inverse`, `link`, `link-hover` |
| Surfaces | `surface`, `surface-alt`, `surface-tint`, `surface-dark`, `surface-dark-elevated` |
| Borders | `border`, `border-strong`, `border-interactive`, `border-dark` |
| Focus | `focus-ring`, `focus-ring-on-dark` |
| Feedback | `success`, `success-tint`, `warning`, `warning-tint`, `error`, `error-tint`, `info`, `info-tint` |
| Type | heading/body/mono families; scale `display, h1, h2, h3, h4, body, small, label` as [mobile, desktop] px |
| Shape | radius `sm, md, lg, xl, 2xl`; shadow `sm, md, lg` |
| Space | base unit, section spacing [mobile, desktop], gutter, container width |
| Motion | `speed` multiplier, easing curves |

The engine derives tints, gradients and hover shades only where a token explicitly allows derivation. Customers can override any token.

### 10.2 Contrast validation at publish

Checked pairs (WCAG 2.2 AA; large-text rules applied where the component declares large text):

- `ink`/`ink-muted` on every surface; `ink-inverse` on dark surfaces
- `action-on` on `action`, `action-hover`, `action-active`; `action-disabled-on` on `action-disabled` (informational)
- `link` and `link-hover` on surfaces; `focus-ring` against adjacent surfaces (≥ 3:1)
- Feedback text on its tint
- Border-interactive against surface (≥ 3:1 for interactive boundaries)

Failures are **blocking** for text pairs and **warnings** for decorative pairs. The report is stored on the theme and in the publication validation report.

### 10.3 Studio shell vs website theme

The Studio shell uses its own fixed Abenext design system (UX spec). Customer website themes never restyle the shell.

---

## 11. Structured content model

### 11.1 Generated collection DocTypes (⚑ D3, with safeguards)

Each collection is a **custom DocType** generated from a Studio Content Type schema.

| Safeguard | Rule |
|---|---|
| Namespace | DocType name `Studio <Label>` with a reserved prefix; table names checked for collisions; module "Studio Content" |
| Stable id | Content type `key` (e.g. `elevate.case-study` or `studio.service`) is the stable identity; DocType name is derived and never reused for a different key |
| Field types allowed | Data, Small Text, Text Editor (sanitised), Int, Float, Currency (display only), Check, Select, Date, Attach Image → **Link Studio Asset**, Link (only to other Studio content types or Studio Asset), Table (child DocType generated in the same namespace) |
| Forbidden | Code, HTML, Password, Dynamic Link, Link to arbitrary DocTypes, Read Only formulas, client/server scripts, permission rules from packages |
| Standard fields added | `studio_status` (Draft/Approved/Archived), `slug` (unique, validated), `order`, `is_sample`, `draft_rev`, `published_rev`, `origin_id` |
| Indexes | `slug` unique; `studio_status`; `order` |
| Permissions | Generated from Studio roles only; packages cannot grant permissions |
| Migrations | Additive only within a major schema version: add field, add select option, widen length, add child table. Renames/removals require an explicit declarative migration plus administrator approval, and keep data in an archive field |
| Creation path | Only the trusted install workflow (Studio Administrator) can create or alter collection DocTypes |

Benefits: native forms and lists for the Desk fallback, native permissions, import/export, reports. The Studio shell edits the same records through the Studio API.

### 11.2 Standard collections (engine)

Service, Industry, Case Study, Product, Testimonial (`permission_confirmed` required to approve), FAQ, Team Member (`permission_confirmed`), Article. Templates may add their own (Canvas: Garment, Print Method).

### 11.3 Shared business data

Company name, contact details, social links and logo live on Studio Website (`site.*`). Switching templates never loses them.

---

## 12. Template packages and library operations

### 12.1 Two kinds of package (resolved)

| Kind | Contains | Installed by | Executes code? |
|---|---|---|---|
| **Declarative template package** (`.studio.zip`) | Manifest, theme tokens, pages/sections/props, blocks, menus, content-type schemas, sample content, forms, assets, previews, declarative migrations | Studio Administrator via Studio UI (local import) | **Never** |
| **Trusted code pack** (Frappe app) | New components, presets, illustrations, capability handlers | System administrator via `bench get-app` / `install-app` | Yes, reviewed like any app |

A declarative package installs **without an engine update only if** every required component/preset major version and capability is present. Otherwise, the library shows a **compatibility report** (missing ids, versions, capabilities) and install is disabled. There is no silent fallback.

### 12.2 Package layout

```
elevate-1.0.0.studio.zip
├── manifest.json
├── theme.json
├── pages/{home,contact,work,work-detail}.json
├── blocks/{header,footer}.json
├── menus/{header,footer}.json
├── content-types/{case-study,industry,service}.json
├── content/<type>/*.json                 sample content, all is_sample = true
├── forms/enquiry.json
├── assets/images/*.webp                  each listed in assets/LICENCES.json
├── previews/{desktop,mobile}.webp, pages/*.webp
├── migrations/<from>-<to>.json           declarative steps only
├── LICENCE.md
└── CHECKSUMS.sha256
```

### 12.3 Manifest example

```json
{
  "format": "abenext-studio-template",
  "format_version": 1,
  "id": "elevate",
  "name": "Elevate",
  "version": "1.0.0",
  "summary": "Technology company website with animated product demos, case studies and services.",
  "author": { "name": "Abenext", "url": "https://abenext.com" },
  "licence": { "type": "commercial", "tier": "premium", "file": "LICENCE.md" },
  "categories": ["technology", "erp-partner"],
  "motion_level": "high",
  "status": "production",
  "engine": ">=1.0.0 <2.0.0",
  "requires": {
    "components": {
      "hero.product-stage": "^1.0.0", "features.highlight-panel": "^1.0.0",
      "features.service-grid": "^1.0.0", "showcase.app-demo-tabs": "^1.0.0",
      "cards.photo-grid": "^1.0.0", "collection.case-study-explorer": "^1.0.0",
      "timeline.progress": "^1.0.0", "cta.band": "^1.0.0", "form.enquiry": "^1.0.0",
      "nav.header-mega": "^1.0.0", "nav.footer-columns": "^1.0.0"
    },
    "presets": { "reveal": "^1.0.0", "path-draw": "^1.0.0", "scroll-sync": "^1.0.0", "demo-sequence": "^1.0.0" },
    "content_types": { "studio.case-study": "^1", "studio.industry": "^1", "studio.service": "^1" },
    "capabilities": { "optional": ["lead-capture"] }
  },
  "pages": [
    { "id": "home", "route": "/", "required": true },
    { "id": "contact", "route": "/contact", "required": true },
    { "id": "work", "route": "/work", "required": false },
    { "id": "work-detail", "route_pattern": "/work/<slug>", "required": false }
  ],
  "seo_defaults": { "title_suffix": " | {site.company_name}" },
  "assets_licences": "assets/LICENCES.json",
  "checksums": "CHECKSUMS.sha256"
}
```

`status` is `production` or `concept`. **Concept** packages can be previewed but never installed (UX rule: unfinished designs are not labelled installable).

### 12.4 Six library operations (one website per site, ⚑ D6)

| Operation | What it changes | Result |
|---|---|---|
| **Add package to library** | Validates and stores the package as a Studio Template Version | Nothing on the website |
| **Create website from package** | Only when no Studio website exists. Creates website, theme, pages, blocks, menus, collections and sample content **as drafts** | Draft website; live site untouched |
| **Import page** | Adds selected page(s) from a package into the existing website as drafts; route conflicts must be resolved first | New draft pages |
| **Add section** | Inserts a section template at a chosen position on a draft page | Draft change |
| **Update installed template** | Three-way comparison (§20) → proposed changes applied to drafts after review | Draft changes |
| **Switch template** | New draft theme/pages/blocks built from another package with content mapping (§20.3); old configuration archived | Draft website alternative; publish when ready |

Browsing or adding packages never creates a second active website.

### 12.5 Transactional, idempotent installation

1. Validate the package (§18.6) and the compatibility report.
2. Create a Studio Template Installation (`Installing`) with an idempotency key (package checksum + target website + operation).
3. Run steps in order, each logged with its created records: content types → assets (private) → theme → blocks → menus → pages → sample content → forms.
4. DB writes run inside a transaction per step. File writes go to a staging folder and are moved on success.
5. On failure: delete records and files created by this installation (from the step log), mark `Failed` with the reason, and allow **Retry** (same key resumes from the last completed step) or **Clean up**.
6. On success: `Installed`, plus a `Template install` Studio Revision for every created draft.

### 12.6 Export (allowlist-based)

Export builds a package from explicit allowlists per DocType field (not secret-name matching):

- **Included:** theme tokens, pages/sections/props, blocks, menus, content-type schemas, forms (fields only), and records the exporter marks as **Export as sample** (copied with `is_sample = true`), plus referenced assets whose licence allows redistribution.
- **Always excluded:** Studio Website contact fields, social links, logos unless marked redistributable, domains, form targets and submissions, Leads, users, roles, data sources, capability settings, API keys, publication history, private files, and any record not explicitly marked.
- Assets without a redistributable licence block export, with a list of what is blocking.

---

## 13. Draft, preview, publish, rollback and concurrency

### 13.1 Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Draft: save (draft_rev+1, revision checks)
    Draft --> Preview: protected preview (token)
    Preview --> Draft
    Draft --> Capturing: Publish (Publisher)
    Capturing --> Validating: consistent snapshot captured
    Validating --> Failed: blocking errors
    Validating --> Rendering: valid
    Rendering --> Failed: render/asset error
    Rendering --> Ready: artifact written + checksummed
    Ready --> Live: CAS live pointer
    Ready --> Failed: CAS lost (another publish won) — artifact kept for audit
    Live --> Superseded: newer publication goes live
    Superseded --> Live: Rollback (CAS pointer)
    Failed --> Draft: fix and retry
    Superseded --> Purged: retention cleanup (unpinned, unreferenced)
```

### 13.2 Consistent capture

- Publish starts by taking the **publish lease** (§13.5), then opens a DB transaction at `REPEATABLE READ` (MariaDB default) and reads all draft records of the website: website, theme, blocks, menus, included pages and sections, approved collection records, forms, redirects, data source definitions and referenced assets.
- It records `captured_revs` (each record's `draft_rev`). A save that commits after capture is simply not included; it remains an unpublished change.
- The capture is serialised into the publication manifest; rendering never reads drafts again.

### 13.3 Validation (before any public change)

Blocking errors: invalid props/style/animation; missing component major or preset; route conflicts or reserved routes; broken internal links/anchors; missing or unapproved assets; sample content without confirmation; form handler or capability unavailable; data source not approved; text contrast failures; missing page titles; required accessibility declarations failing (heading order, alt text on content images, labelled form fields).
Warnings: decorative contrast, missing meta descriptions, large images, unused assets.

### 13.4 Rendering and artifacts — rollback fidelity (resolved)

**Chosen strategy: immutable pre-rendered HTML per publication.**

| Option | Assessment |
|---|---|
| Re-render old snapshot with current code | Rollback after a code upgrade would look different. ✗ |
| Pin/retain old renderer versions | Requires keeping multiple component implementations importable; complex. ✗ |
| **Pre-render every route at publish** | Rollback serves exactly what was published, independent of later code changes. ✓ |

- At publish, the renderer produces **final HTML for every static route and every approved collection detail route** (pre-rendered detail pages; tens to low hundreds of routes in v1).
- Artifacts are stored **privately**: `sites/<site>/private/files/studio/publications/<seq>/routes/<sha>.html.gz` plus `manifest.json` with SHA-256 for every file. The runtime reads them through the page renderer, never as public static files, so superseded versions are not publicly addressable.
- CSS/JS bundles and published media are **public, content-addressed and immutable**: `/files/studio/a/<sha256>.<ext>`. They are shared across publications when identical and retained while any retained publication references them.
- **Dynamic exceptions** are explicitly listed in the manifest:
  - **Forms** post to `/api/method/abenext_studio.api.public.submit_form` with `form`, `form_version` (hash of the published field schema) and `publication` (seq). The server accepts a submission if `form_version` matches the live publication's version **or** a superseded publication within a 24-hour grace window (covers open tabs during publish). Otherwise it returns 409 "This form was updated; please reload". After rollback, the rolled-back publication's form version becomes current automatically.
  - **Live data sources** (e.g. ERPNext catalogue with short TTL) render server-side placeholders filled from `/api/method/abenext_studio.api.public.data_source` using the source definition **pinned in the publication manifest** (fields, filters, limit). Rollback therefore also rolls back what may be queried.
- **Upgrade-then-rollback test** (§23): publish v1 → upgrade a component's code → publish v2 → roll back to v1 → v1 HTML is byte-identical to the original artifact.

### 13.5 Publish concurrency, fencing and atomic switch

- **Publish lease:** Redis key `studio:publish:<site>:<website>` set with `NX`, a random owner token and a 120 s TTL, renewed by heartbeat every 30 s. If the lease expires mid-publish (worker stall), the publish continues to `Ready` but loses at the final step (below).
- **Fencing:** `publication_seq` is incremented in the DB when capture starts and stored on the publication.
- **Compare-and-swap switch:** a single UPDATE sets `live_publication` only if it still equals `base_publication` **and** the lease token is still owned:
  `UPDATE tabStudio Website SET live_publication=:new, modified=… WHERE name=:w AND live_publication <=> :base`, within the same transaction that marks the new publication `Live` and the base `Superseded`. If zero rows are affected, the publish is marked `Failed: superseded by a concurrent publish` and the live site is unchanged.
- **Rollback** uses the same lease + CAS path.

### 13.6 Draft editing concurrency and autosave

- Every save sends `base_rev` (the `draft_rev` the client last saw). The server applies the change only if `base_rev == draft_rev` and returns the new `draft_rev`. Otherwise it returns **409 Conflict** with the current server version and author.
- **Granularity:** saves are per document (page, block, menu, theme, collection record), so two people editing different pages don't conflict.
- **Conflict UI:** keep the local unsaved change, offer *Reload theirs*, *Compare* (field-level diff) and *Copy my changes*. Never silently overwrite.
- **Autosave:** debounced 1.5 s after the last edit, at most one write per 5 s per document, plus a flush on blur/navigation. Offline: changes queue locally (IndexedDB) and the status shows **Offline**; retry with back-off.
- **Revision bounds:** a Studio Revision is written on explicit save points ("Save version"), before publish, before restore, on template install, and as an **autosave checkpoint at most every 10 minutes of active editing** per document. Retention: the last 50 revisions per document + all pre-publish revisions of retained publications.
- **Presence:** Studio Draft Lock heartbeats show "Ayesha is editing this page" via realtime events. Presence is advisory only; correctness comes from revision checks.

### 13.7 Restore vs rollback (resolved)

| Action | Who | Effect |
|---|---|---|
| **Rollback live** | Website Publisher | Re-points live to a retained publication (CAS). Drafts untouched |
| **Restore to draft** | Designer (pages/theme/blocks/menus), Content Editor (collections) | Copies the chosen revision or publication's captured state **into drafts** (new `draft_rev`, pre-restore revision written). Live untouched until published |

### 13.8 Cache and retention

- Runtime cache key: `studio:html:<site>:<host>:<publication_seq>:<route>`. Because the publication sequence is part of the key, a failed post-commit invalidation cannot mix versions. The live pointer is cached for ≤ 10 s and is also refreshed by a realtime "publication changed" event.
- Preview responses are never cached (`Cache-Control: private, no-store`) and never use live keys.
- **Retention policy:** keep the live publication, all pinned publications, the last 20 publications and anything published in the last 90 days. A daily job purges older artifacts and then unreferenced public assets (reference counts from Studio Publication Asset). Purging never touches assets referenced by drafts or retained publications.

---

## 14. Public rendering strategy

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as nginx
    participant F as Frappe · StudioPageRenderer
    participant R as Redis
    participant D as Disk (private artifact)
    B->>N: GET /work/threads-co
    N->>F: proxy (non-static route)
    F->>R: live pointer for site/host (≤10 s cache)
    F->>R: html cache key (site, host, seq, route)?
    alt hit
        R-->>F: gzip HTML
    else miss
        F->>D: routes map → artifact file → verify sha256
        D-->>F: gzip HTML
        F->>R: store (TTL 1 h)
    end
    F-->>B: HTML (ETag = sha256), links to /files/studio/a/<sha>.css|js
    B->>N: GET /files/studio/a/<sha>.css (served statically, immutable)
```

- `StudioPageRenderer.can_render()` returns true only for routes in the live publication's route map (including redirects and detail routes). Reserved and Frappe/ERPNext routes are never captured (§17.2).
- No DB queries on cache hits except the pointer refresh. Misses read one artifact file.
- If the live publication's artifacts are missing or fail checksums: serve the last known good cached HTML if present, otherwise a static maintenance page; alert administrators; never fall back to drafts.
- The public runtime never imports the Studio shell bundle (Vue).

---

## 15. Studio application shell and visual editor

### 15.1 Shell (⚑ D5, D12)

- **Route:** `/studio` and sub-routes. A `www/studio.html` entry checks the session (redirects guests to `/login?redirect-to=/studio`) and loads the shell bundle. The shell is an authenticated single-page app (Vue 3 + frappe-ui + vue-router), built by the Frappe build.
- **Why not a Desk Page:** the design requires an immersive, full-screen canvas without Desk chrome; a standalone authenticated route gives that while still using Frappe sessions, CSRF and permissions. The Desk workspace keeps an **Open Studio** shortcut and the technical/admin forms.
- **Verify:** exact frappe-ui version compatibility with Frappe v15 and its licence.

### 15.2 Information architecture

Sidebar groups from the design baseline: **Workspace** (Overview, Pages, Visual editor, Templates), **Design & content** (Branding, Content, Media library, Motion), **Manage** (Integrations → "Connect", Publish & domains, Revision history). Full routes, screens and states are in `docs/design/ui-ux.md`.

### 15.3 Onboarding wizard (designed now, implemented Phase 3)

Steps: Business → Template → Branding → Pages → Connect (optional) → Review → Generate draft.

- **Persistence:** *superseded by §32.1 (C1–C2)*: progress is stored in a separate **Studio Onboarding Session**, not on Studio Website.
- **Optional ERPNext import:** fetch only allowlisted Company fields (company name, country, default currency, email, phone, website) after the user selects a Company they have read permission for.
- **Generation:** calls the "Create website from package" operation (§12.4) with an idempotency key. On failure it shows the step that failed with Retry/Clean up.
- **Existing site:** if a non-Studio public site exists (any `www` home or `home_page` hook, or Website Settings home page), the wizard says so and creates an **isolated draft**. Cutover is a separate, explicit migration flow (§17.3).
- **Never auto-publish.** After generation, open the editor and show the launch checklist.

### 15.4 Visual editor

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ← Home ▾  Draft · Saved 2 s ago     Content | Designer   🖥 ▭ 📱  fit ▾   ↶ ↷  Preview  Publish │
├───────────────┬──────────────────────────────────────────────┬───────────────────┤
│ PAGE STRUCTURE│  iframe: /studio/preview/<page>?t=<token>     │ SECTION SETTINGS  │
│ ▣ Header 🔒   │  true viewport width (1440/1024/768/390)      │ Hero · v1.0       │
│ ▸ Hero        │  data-stu-section outlines; click selects     │ Content Layout    │
│ ▸ Services ⠿  │  scroll-to-selected; viewport preserved       │ Style Motion Data │
│ ▸ …           │  on re-render                                 │ schema-generated  │
│ ▣ Footer 🔒   │                                               │ controls          │
│ + Add section │                                               │                   │
└───────────────┴──────────────────────────────────────────────┴───────────────────┘
```

- **Same renderer:** the iframe loads server-rendered draft HTML from the component renderer, so there's no client-side reimplementation. After a field change, the server re-renders **only the affected section** (`render_section`), and the shell swaps it in via postMessage. Full re-render happens on theme change.
- **True responsive preview:** the iframe width changes (no CSS scaling of desktop HTML); "fit" zoom only scales the frame visually.
- **Structure panel:** select, drag-and-drop **and** keyboard reorder (Alt+↑/↓), add (drawer at an explicit position), duplicate (new `section_id`), hide/show, delete (confirmation lists references and whether the section is live), Detach block.
- **Inspector:** tabs generated from the schema: Content (`x-role: content`), Layout (variants, responsive), Style (`style_schema`, tokens only), Motion (targets → presets → validated options, Preview/Replay, reduced-motion notice), Data (binding). No raw JSON for ordinary users. Advanced JSON view exists only for Studio Administrators, is read-only by default, and is validated on save.
- **Modes:** Content mode shows only content fields and hides structural controls; Designer mode shows everything the role allows. The server enforces role-based field permissions regardless of mode.
- **Undo/redo:** a client-side operation log per document, which survives autosave. Undo after save creates a new forward save, so server history stays linear.
- **Statuses** come from the server only: Unsaved → Saving → Saved (rev n) · Offline · Failed (retry) · Conflict · Publishing · Published (seq n).

### 15.5 Preview security contract

- Token: HMAC-SHA256 over `{site, website, user, scope: draft|publication:<seq>, page, exp}` with a site secret; TTL 15 minutes; refreshed by the shell. It's valid only for the issuing user's session (cookie + token), and permission is re-checked per request.
- Responses: `Cache-Control: private, no-store`, `X-Robots-Tag: noindex, nofollow`, and a CSP that only allows the shell origin as `frame-ancestors`.
- **postMessage contract:** the shell accepts messages only from the iframe's `contentWindow` **and** the site origin. The schema is a closed set: `select`, `hover`, `ready`, `height`, `error`, each with typed fields; unknown types are ignored. The iframe accepts only `highlight`, `scrollTo`, `replaceSection`, `setViewport` from `window.parent` with the same origin check.

### 15.6 Studio API (whitelisted, all permission- and revision-checked)

| Area | Endpoints (`abenext_studio.api.*`) |
|---|---|
| website | `get_overview`, `get_checklist`, `update_site_info`, `check_domain` (server-side DNS/HTTPS check) |
| pages | `list_pages`, `get_page`, `create_page`, `save_page(base_rev, ops)`, `delete_page`, `set_page_seo` |
| sections | `add_section(page, position, component|block|template)`, `move_section`, `duplicate_section`, `set_hidden`, `remove_section`, `detach_block`, `render_section(draft)` |
| blocks | `get_block`, `save_block(base_rev)` |
| menus | `get_menu`, `save_menu(base_rev)` |
| theme | `get_theme`, `save_theme(base_rev)`, `contrast_report` |
| registry | `list_components`, `get_component_schema`, `list_presets`, `list_icons`, `list_illustrations` |
| content | `list_types`, `list_records`, `get_record`, `save_record(base_rev)`, `set_status` |
| media | `upload` (chunked), `list_assets`, `update_asset_meta`, `replace_asset`, `archive_asset`, `asset_references` |
| templates | `list_library`, `get_package`, `compatibility_report`, `add_package`, `create_website`, `import_pages`, `plan_update`, `apply_update`, `plan_switch`, `apply_switch`, `export_package` |
| publish | `validate`, `publish`, `publication_status`, `list_publications`, `rollback`, `pin`, `restore_to_draft`, `compare_revisions` |
| preview | `get_preview_token` |
| connect | `list_capabilities`, `test_capability`, `set_capability`, `list_forms`, `save_form`, `list_submissions` |
| onboarding | `get_onboarding`, `save_onboarding_step`, `generate_draft` |
| public (guest) | `submit_form`, `data_source` |

---

## 16. Media management

### 16.1 Studio Asset (new DocType; Frappe File lacks the metadata)

| Field | Notes |
|---|---|
| `file` | Link File (**private** original) |
| `kind` | Image · SVG · Font · Video (link only in v1) · Document |
| `sha256`, `mime` (sniffed), `width`, `height`, `bytes` | Set by the pipeline |
| `alt`, `credit`, `licence_ref`, `is_illustrative`, `focus_x`, `focus_y`, `caption` | Editorial metadata |
| `redistributable` | Check; required for template export |
| `status` | Processing · Ready · Failed · Archived |
| `derivatives` | Table Studio Asset Derivative: width, format (webp/avif later), sha256, private path, public path (set when promoted) |

### 16.2 Pipeline

1. **Upload:** chunked upload to a private temp file → size limit → **magic-byte MIME sniffing** (allowlist: JPEG, PNG, WebP, GIF (static), SVG, WOFF2, PDF) → images decoded with Pillow under a decompression-bomb guard (`Image.MAX_IMAGE_PIXELS`) → re-encoded (strips EXIF and metadata) → dimension limits.
2. **SVG:** parsed with an allowlist sanitiser (no scripts, event handlers, `foreignObject`, external references, or data URIs other than images); only Studio Administrators and Media Managers may upload.
3. **Derivatives:** WebP at 480/960/1600/2400 px (never upscale), stored privately.
4. **Quotas:** per-site storage quota in Studio Settings; upload refused with a clear message when exceeded.

### 16.3 Publication promotion and retention

- Drafts and preview reference **private** derivative URLs, served through a permission-checked endpoint.
- At publish, the derivatives actually referenced are **copied** to `/files/studio/a/<sha256>.webp` (public, immutable, content-addressed) and recorded in Studio Publication Asset.
- Deleting or replacing an asset in drafts never removes public files referenced by retained publications. Cleanup uses reference tracking (§13.8).
- Credits, licence references and the illustrative flag travel with the asset into publications (the illustrative label renders where components show it) and into export licence manifests.

---

## 17. Routing, domains and SEO

### 17.1 Routes

All current abenext.com URLs remain: `/`, `/contact`, `/work`, `/work/<slug>` and anchors `#solutions`, `#erpnext-implementation`, `#erpnext-customization`, `#fbr-e-invoicing`, `#cloud-hosting`, `#support`, `#abenext-ai`, `#industries`, `#projects`, `#approach`, `#why-abenext`.

### 17.2 Reserved routes and conflict detection

Reserved (never captured by Studio): `/app`, `/api`, `/assets`, `/files`, `/private`, `/login`, `/logout`, `/update-password`, `/me`, `/desk`, `/socket.io`, `/website_script.js`, `/studio` (shell), `/printview`, `/print`, `/unsubscribe`, `/contact-us` handlers of other apps, and **every route served by installed apps' `www` folders, `website_route_rules` and portal menu items** (ERPNext portal: `/orders`, `/invoices`, `/quotations`, `/projects`, `/addresses`, `/issues`, etc.). These are discovered at install and on each publish.

A publish with a conflicting route is blocked with the owning app and route. Page creation warns early.

### 17.3 Existing website detection and cutover

- On install, Studio records the current home page source (`home_page` hooks, Website Settings, `www/index` of other apps) and **does not change it**.
- Studio serves only its own routes until the Publisher runs **Cutover**: a reviewed list of routes Studio will take over, the hooks/settings that will change, and a rollback button. For abenext.com this replaces `abenext_website` routes (§22).

### 17.4 Domains

v1: one website per site, so the domain is the Frappe site domain. The Publish screen shows **verified** DNS (A/AAAA/CNAME lookups), HTTPS (certificate presence, expiry and issuer, via a server-side check) and route ownership. Studio never provisions DNS or certificates itself in v1; it shows the commands and status.

### 17.5 SEO

Per-page title/description/canonical/OG/`noindex`; structured data (Organization, BreadcrumbList, Article/CreativeWork for case studies, Product); XML sitemap and route map generated per publication; editable robots.txt (Studio Administrator); redirects from Studio Redirect served by the runtime; preview never indexable.

---

## 18. Permissions and security

### 18.1 Principles

Least privilege; server-side enforcement on every API; no executable code from data; drafts private until published; and an audit trail for every live change.

### 18.2 Authorisation layers

1. **DocType permissions** (role-based) for Studio DocTypes and generated collections.
2. **Website scope:** every API resolves the website and checks User Permission (future multi-website ready).
3. **Field-level:** props with `x-role: design`, style, animation, order, visibility and bindings require Website Designer. Content Editors are limited to `x-role: content` props and collection records.
4. **Action-level:** publish, rollback and pin need Website Publisher; package add/install/update/switch, data sources and capabilities need Studio Administrator.

### 18.3 Output safety

Jinja autoescape everywhere; rich text sanitised on save **and** at render; URLs restricted to `http`, `https`, `mailto`, `tel` and internal links; JSON in attributes via `tojson`. **No custom HTML/CSS/JS fields in v1** (⚑ D14): embeds come from an allowlist of providers (YouTube, Vimeo, Google Maps) rendered by components with sandboxed iframes.

### 18.4 HTTP security

- **CSP for public pages:** `default-src 'self'`; scripts and styles self-hosted only (hashed bundles); `img-src 'self' data:`; `frame-src` limited to allowlisted embed providers; `frame-ancestors 'none'`; `form-action 'self'`. Inline JSON-LD is allowed by hash.
- **Studio shell:** strict CSP; `frame-ancestors 'self'`.
- CSRF on all authenticated APIs (Frappe). Public form POST uses a CSRF token when a session exists, plus honeypot, rate limits (per IP and per form) and payload limits. Captcha is optional later.

### 18.5 Generated DocType safeguards

As §11.1: trusted workflow only, namespaced, allowlisted field types and link targets, no scripts or permission grants from packages, additive migrations, and a diff shown to the administrator before applying.

### 18.6 Package import safety

Maximum compressed size (e.g. 200 MB), maximum uncompressed size (e.g. 1 GB), maximum file count (e.g. 5,000), **compression ratio limit** (e.g. 100:1 per file), no absolute paths, `..`, symlinks or **duplicate normalised paths**, extension and MIME allowlist (`.json`, `.webp`, `.png`, `.jpg`, `.svg` sanitised, `.woff2`, `.md`), and no executable formats (`.py`, `.js`, `.html`, `.sh`). The manifest is validated against the format schema, and checksums are verified before any write. Signatures are planned before remote distribution (§20.4): a checksum proves integrity, not authenticity.

### 18.7 Data protection

Snapshots and artifacts never include form submissions, Leads, users, credentials or private files. Logs redact form payloads, emails and phone numbers. Preview tokens and capability credentials are never written to logs or exported.

### 18.8 Isolation

External customers: separate Frappe sites/databases (⚑ D6). Multiple websites per site are deferred and require a dedicated design and test suite.

---

## 19. Optional ERPNext integration

### 19.1 Capabilities

`studio_connect` registers **capabilities**. Each declares required apps, permissions, a configuration schema and a handler implemented in code.

| Capability | Requires | v1? |
|---|---|---|
| `lead-capture` | ERPNext (Lead) — falls back to Studio Form Submission without ERPNext | Yes (Phase 1) |
| `company-import` (wizard) | ERPNext Company | Phase 3 |
| `item-catalogue` | ERPNext Item with `show_in_website` | Phase 5 |
| `appointment-request` | ERPNext/HRMS appointment DocTypes | Later |

Capability status in the UI is from a real **Test** call (permissions present, DocType exists, mapping valid). "Disable" stops use immediately, and forms switch to Studio Form Submission storage.

### 19.2 Data sources

```json
{
  "name": "Public catalogue items",
  "capability": "item-catalogue",
  "ref_doctype": "Item",
  "allowed_fields": ["item_code", "item_name", "item_group", "website_image", "web_long_description"],
  "fixed_filters": [["Item", "show_in_website", "=", 1], ["Item", "disabled", "=", 0]],
  "user_filters_allowed": ["item_group"],
  "order_by": "item_name asc",
  "limit_max": 48,
  "cache_ttl_seconds": 600,
  "approved_by": "admin@example.com"
}
```

Fixed filters are server-side only; user filters are limited to allowlisted fields with type-checked values; queries run through approved query code (no general query endpoint); prices, stock levels and costs are never in default allowlists. The definition used at runtime is the one pinned in the live publication (§13.4).

---

## 20. Template versioning, updates and switching

### 20.1 Versions

Engine (SemVer), components/presets (SemVer, one implementation per major), content-type schemas (major versions), template packages (SemVer). Compatibility is checked on add, install, update and publish.

### 20.2 Three-way update

Inputs: **Base** (package version originally installed, kept in Studio Template Installation), **Theirs** (new package version), **Ours** (current customer drafts).

| Base → Ours | Base → Theirs | Proposal |
|---|---|---|
| unchanged | changed | apply theirs (auto-selected) |
| changed | unchanged | keep ours |
| changed | changed | **conflict**: show both; default keep ours |
| deleted by customer | changed | do not re-add; show as "available" |
| — | new section/page | offer as optional addition |

Matching uses `origin_id`. Applying an update writes drafts only, after an automatic **pre-update backup** (export of current drafts + revision). The customer previews, then publishes. Customers may stay on the old version indefinitely; installed websites never depend on the package being present.

### 20.3 Template switching

Build a new draft configuration from the target package. Map content types by key and fields by name/type (with a manual mapping UI for mismatches). The report lists unsupported sections, unmapped fields and lost styling. The previous configuration is archived, not deleted. Content records are never deleted or rewritten; fields unused by the new template stay in their DocTypes. Rollback = publish/restore the archived configuration.

### 20.4 Future remote distribution (Phase 5)

A remote catalogue (signed index JSON) lists packages with checksums and **publisher signatures** (Ed25519; trust policy with Abenext root key and optional partner keys). Installations verify the signature before adding to the local library. Published websites never depend on the remote server.

---

## 21. Development, staging and release environment

### 21.1 Environments (⚑ D7, D10)

| Environment | Spec | Purpose |
|---|---|---|
| **Local dev** | WSL2 Ubuntu 22.04/24.04 on your PC; new **v15** bench (separate from the existing v16 bench); Python 3.11, Node 18 LTS, MariaDB 10.6, Redis 6/7 | Day-to-day development, unit tests |
| **Staging** | New VPS, **8 GB RAM preferred** (4 GB minimum), 2–4 vCPU, 80 GB SSD; Ubuntu 22.04/24.04; production setup (nginx, supervisor), `staging.abenext.com` with Let's Encrypt | Integration and E2E tests, migration rehearsal, client demos |
| **Production (target)** | **New dedicated clean bench** for abenext.com (same VPS as staging is *not* recommended; separate VPS or a separate bench user on a server with enough RAM) | Live abenext.com on Studio |
| **Current shared bench** | Unchanged | Stays untouched during development. abenext.com moves off it at cutover (⚑ D10) |

Sites on staging: `studio-frappe.local` (Frappe only), `studio-erp.local` (Frappe + ERPNext), `staging.abenext.com` (restored copy of abenext.com for migration rehearsal), and later `canvas.staging…` (clean site for Canvas).

### 21.2 Versions

Frappe and ERPNext `version-15`, pinned to the same minor versions as production at rehearsal time. v16 compatibility is tested in Phase 4 (CI matrix). ERPNext is optional: CI runs on Frappe-only and Frappe+ERPNext sites.

### 21.3 Release process (resolved)

- **Standard Frappe process** on clean benches: tagged release → `bench get-app`/`bench update --apps abenext_studio` (or `git pull` + `bench setup requirements`) → `bench --site <site> migrate` → `bench build --app abenext_studio` → `bench restart`. Studio ships its own `patches.txt`, fixtures and migrations.
- `reload_doc` is **not** the release process. It's used only in emergencies.
- Because the current shared bench can't safely run `bench migrate` (modified ERPNext, other apps' patches), **Studio is not deployed there**. The dedicated clean production bench removes that constraint.
- Never modify ERPNext core. Studio needs no ERPNext changes.

### 21.4 Repository and CI (⚑ D8)

- Private GitHub repo `Abenext/abenext_studio`; branches `main` (released), `develop`, `feature/*`; signed tags `vX.Y.Z`; protected branches; PR reviews (even solo: CI gate).
- CI (GitHub Actions): Python lint and tests on Frappe-only and ERPNext matrices; JS unit tests (motion core, shell stores); package validator tests; Playwright E2E + visual + axe against an ephemeral bench (Docker) and against staging nightly; Lighthouse budgets.
- First-party template packages are built from `packages/` into versioned zip artifacts on release.

### 21.5 Backups

- Staging and production: nightly `bench backup --with-files`, copied **off-server** (object storage), 14 daily + 8 weekly retention.
- Before every production release: an extra backup and a verified restore on staging (monthly restore drill).
- Studio publication artifacts are included via `--with-files` (private files).

---

## 22. Migration of the existing website

```mermaid
flowchart LR
    A[Today: abenext_website<br/>on shared bench] --> B[Staging: restore abenext.com backup]
    B --> C[Install abenext_studio<br/>migrate on staging]
    C --> D[Build Elevate components<br/>from current markup/CSS/JS]
    D --> E[Seed drafts: pages, blocks, menus,<br/>collections from Website Project, settings]
    E --> F[Visual + SEO + form regression<br/>vs live abenext.com]
    F -->|diffs| D
    F -->|pass| G[Prepare clean production bench<br/>new VPS / bench]
    G --> H[Rehearse full cutover on staging twice]
    H --> I[Approval ⚑]
    I --> J[Low-traffic window: backup,<br/>restore to new bench, install Studio, publish]
    J --> K[Switch DNS to new bench<br/>low TTL set 48 h before]
    K --> L[Monitor 2 weeks<br/>old bench kept warm]
    L --> M[Retire abenext.com from shared bench]
```

| Step | Detail |
|---|---|
| Inventory | Routes, anchors, metadata, JSON-LD, forms, Lead mapping, images, Website Project records, settings, redirects |
| Seed script | Deterministic: current homepage → Studio Page with sections and props; Website Projects → Case Study records (Approved); settings → Studio Website; nav/footer → menus + blocks |
| Regression gate | Playwright at 1440/1024/768/390 per section; pixel diff ≤ 2% with animations frozen; link and SEO checks; Lead creation on staging |
| DNS prep | Lower the abenext.com TTL to 300 s 48 h before cutover |
| Cutover | Backup the shared-bench site; restore to the new bench; install Studio; migrate; publish v1; switch DNS; issue the certificate; smoke tests |
| Rollback | Switch DNS back to the shared bench (unchanged, still serving abenext_website). Data created during the window (Leads) is exported from the new bench and imported back |
| No-touch guarantee | Until approval, no change to the production bench, DNS or the live website |

Fallback if a new production server is not approved: deploy Studio to the shared bench **only after** ERPNext's local changes are moved into their own apps and a full-bench staging rehearsal of `bench migrate` passes. This path is riskier and not recommended.

---

## 23. Automated testing strategy

| Layer | Must-have tests |
|---|---|
| Schema | Manifests, presets, token sets, package manifests validate; invalid props rejected with paths; major migrations transform fixtures |
| Concurrency | Save with stale `base_rev` → 409; two editors on different pages don't conflict; autosave rate limit respected; offline queue replays |
| Publishing | Validation failure → live unchanged; crash during rendering → live unchanged; lease expiry mid-publish → CAS fails safely; concurrent publishes → exactly one Live; rollback restores pointer; **upgrade-then-rollback byte-identical HTML**; cache keys include seq (no mixed versions) |
| Artifacts | Checksum mismatch → last good/maintenance, never drafts; retention never purges pinned/live/referenced |
| Forms | Matching form_version accepted; superseded within grace accepted; stale → 409; rate limit 429; honeypot silently accepted; Lead created/commented; no ERPNext → Studio Form Submission |
| Security | XSS payloads in every text/rich field escaped; Content Editor cannot change design props (403); guest cannot reach preview or drafts; preview token bound to user/scope/expiry; postMessage from wrong origin ignored; data source cannot return non-allowlisted fields/records; package bombs, zip-slip, symlinks, duplicate paths, executables rejected; export contains no contact details, users, Leads, keys or non-redistributable assets |
| Generated DocTypes | Forbidden field types/links rejected; additive migration applied; destructive change requires approval |
| Media | MIME spoofing rejected; decompression bomb rejected; EXIF removed; SVG scripts stripped; private drafts not publicly reachable |
| Rendering | Golden HTML per component; same renderer output in preview and publish (modulo preview attributes) |
| Front end | Motion core: visible without JS, reduced motion final state, sweep, pause control; editor keyboard reorder, focus management, dialog traps |
| E2E | Wizard → draft → edit → preview → publish → rollback on Frappe-only and ERPNext sites; template install failure → retry/clean-up |
| Visual/a11y/perf | Playwright visual baselines for Elevate and Canvas; axe-core; Lighthouse budgets (LCP ≤ 2.5 s, CLS ≤ 0.1, JS ≤ ~40 KB gz on Elevate home) |

---

## 24. Licensing considerations

> Not legal advice. A qualified review is required before external distribution (⚑ D8).

| Item | Licence | Notes |
|---|---|---|
| Frappe Framework | MIT | Permissive |
| ERPNext | GPL-3.0 | Studio does not import ERPNext code in core; capability handlers that call ERPNext APIs are isolated in `studio_connect`. **Review** distribution implications before sale |
| Frappe Builder | MIT from v1.31.0; earlier AGPL-3.0 | Not a dependency; reuse only verified MIT code with attribution |
| frappe-ui, Vue 3, vue-router | **Verify** exact versions (expected MIT) | Studio shell only |
| Animation | Own vanilla code | GSAP not used; **verify** its current licence terms before any future use |
| Lucide | ISC | Keep notice |
| Manrope, Inter, IBM Plex Mono | SIL OFL 1.1 | May be bundled; not sold separately; licence files kept |
| AI-generated photos | **Verify** current provider terms for commercial use and redistribution in paid templates | Mark illustrative; avoid trademarks/people likeness |
| Design 360 photos | Owned by Design 360 Services LLC | Written permission record before use in Canvas (⚑ D9) |
| Client names/logos | Client permission | Elevate ships with sample content only |
| Frappe Cloud Marketplace | Marketplace terms | **Verify** before choosing distribution |

**Licence register** (`docs/licences/register.md`, ⚑ D9): every dependency, font, icon set, image and client permission, with source, version, licence, permitted uses, evidence and review date. CI fails if a package asset lacks a register entry.

**Model options (decide before Phase 6):** open-core engine (MIT/GPL) with premium templates, packs, hosting and support; or source-available engine with a commercial licence. The repository stays private until then.

---

## 25. Technical risks and trade-offs

| Risk | L | I | Mitigation |
|---|---|---|---|
| Scope creep | H | H | Phase gates; Elevate + Canvas before library growth |
| Visual drift during migration | M | H | Pixel-diff gate; old bench kept warm; DNS rollback |
| Editor complexity | H | M | Section-based; Desk fallback in Phase 1; reuse renderer |
| Rollback fidelity after code upgrades | M | H | Pre-rendered immutable artifacts (§13.4) |
| Concurrency bugs (lost edits, double publish) | M | H | Revision tokens, lease + CAS, dedicated tests |
| Generated DocType schema evolution | M | M | Additive-only; approved migrations; archive fields |
| Media privacy leaks | M | M | Private originals; promotion at publish; tests |
| Package-based attacks | M | H | Declarative-only packages; strict extraction; signatures before remote |
| Shared bench fragility | H | H | Not used for Studio; dedicated production bench |
| Single developer | H | H | Documentation, tests, CI, small releases |
| Licence surprises | M | H | Register; optional ERPNext module; legal review |
| Template update conflicts | M | M | Three-way diff, drafts, backups, never auto-apply |
| Artifact storage growth | L | M | Retention and reference-counted cleanup |

**Trade-offs accepted:** section-based + composition primitives over a free-form canvas; generated DocTypes over a generic JSON store; pre-rendered artifacts over dynamic rendering (fidelity and speed over instant data freshness, with explicit dynamic exceptions); vanilla motion over GSAP; one website per site; a standalone shell route over a Desk page.

---

## 26. Phased roadmap

| Phase | Goal | Main deliverables |
|---|---|---|
| **0A** | Architecture | This v0.2 approved; decisions recorded; licence register started; staging VPS and repo created |
| **0B** | Product UX | UX baseline (handoff) + `ui-ux.md` + implementation matrix approved |
| **1** | Core engine + Elevate on staging | Core DocTypes, registry, ~16 Elevate components, motion core + presets, theme compiler with contrast checks, collections, Studio Asset pipeline, renderer, immutable publications, preview, rollback, revisions, concurrency, forms → Lead, reserved routes; abenext.com migrated **on staging**; Desk forms as temporary editor |
| **2** | Studio UI | `/studio` shell: dashboard, pages, visual editor (content/designer modes, responsive preview, add/reorder/duplicate/hide, inspector tabs, motion preview), branding, media, content, publish & history, connect (lead capture). Production cutover of abenext.com after approval |
| **3** | Templates + Canvas | Declarative package import/export, library operations (§12.4), wizard, composition primitives, Canvas on a separate clean site; non-technical onboarding usability test |
| **4** | Private beta + library growth | Beta with 2–3 customers/partners; usability fixes; Forge; update flow; v16 compatibility |
| **5** | Distribution + ERP packs | Signed remote catalogue; item catalogue capability; more components and packs |
| **6** | Commercial | Licensing decision, entitlements, pricing, docs, onboarding, hosting, agency features |
| **7** | AI drafts | Optional AI-assisted drafts; never auto-publish |

## 27. Effort estimate, assumptions and dependencies

Assumptions: one developer working with Claude at recent pace; decisions within ~2 working days; staging available from Phase 1 start; no major Frappe API changes during the period. Ranges, not commitments.

| Phase | Estimate | Depends on |
|---|---|---|
| 0A + 0B | 1–2 weeks | Your review; VPS purchase; repo |
| 1 | 7–9 weeks | Approved v0.2; staging |
| 2 | 8–10 weeks | Phase 1 renderer and APIs stable |
| 3 | 7–9 weeks | Design 360 content, photos and written permission; Canvas design direction |
| 4 | 6–8 weeks + ~2–4 weeks per new template | Beta participants |
| 5 | 6–10 weeks | Signing approach; ERPNext test data |
| 6 | 2–3 months | Legal review; pricing |
| 7 | 4–6 weeks | AI provider choice and costs |

v0.2 is ~2–3 weeks larger than v0.1 overall because of immutable artifacts, the Studio shell, concurrency and the asset pipeline. That's the cost of the safety requirements.

## 28. Acceptance criteria per phase

**0A/0B**
- [ ] v0.2, `ui-ux.md` and implementation matrix approved; decisions recorded in §31.
- [ ] Staging VPS running; `staging.abenext.com` restored from backup; private repo with CI skeleton and licence register.

**1 (on staging)**
- [ ] abenext.com renders from a Studio publication; visual diff ≤ 2% at four widths; all routes, anchors, metadata, JSON-LD and forms preserved.
- [ ] Content, sections (order/visibility), menus, footer, contact details, SEO, images editable without code (Desk fallback acceptable).
- [ ] Theme token change restyles the whole site after one publish; contrast checks block failing text pairs.
- [ ] Drafts never affect live; protected preview; rollback; upgrade-then-rollback byte-identical; concurrent publish and stale-save tests pass.
- [ ] Clean install on a Frappe-only site and on a Frappe+ERPNext site; lead capture works in both (Submission vs Lead).
- [ ] Security, publishing, media and form test suites pass in CI.

**2**
- [ ] A non-developer changes a heading, photo and brand colour, adds and reorders a section, sets a motion preset, previews on desktop/tablet/mobile and publishes, without raw JSON.
- [ ] Conflict protection, offline status, keyboard reorder, focus management and all mandatory UI states (ui-ux.md §9) implemented.
- [ ] No second implementation of any component for the editor; public pages don't load the shell bundle.
- [ ] Production cutover completed after approval; monitoring clean for two weeks.

**3**
- [ ] Elevate exports with no customer data; Canvas created on a clean site from packages without engine changes.
- [ ] Wizard creates a complete draft; resume and failure recovery work; no auto-publish.
- [ ] A non-technical operator completes onboarding in a moderated usability test.
- [ ] Malicious package suite rejected.

**4–7:** criteria written at phase start from beta evidence.

---

## 29. Glossary

| Term | Meaning |
|---|---|
| Website | Studio Website record; one per Frappe site in v1 |
| Section | Row on a page: inline component instance or block reference |
| Block | Reusable section (header, footer, shared CTA) referenced by pages |
| Component | Code-defined section type with schema, template, styles |
| Preset | Code-defined animation behaviour with validated options |
| Package | Declarative template zip; never contains code |
| Code pack | Frappe app adding components/presets/capabilities |
| Publication | Immutable artifact set + manifest; live pointer selects one |
| Capability | Optional integration (lead capture, catalogue) with real test status |

## 30. Open questions

1. Budget and timing for the staging VPS (8 GB preferred) and the dedicated production bench.
2. Should Elevate's AI demo copy stay Abenext-specific in the package, or become neutral sample "software product" copy? (Recommended: neutral in package, Abenext copy only in abenext.com's data.)
3. Preferred analytics (none, Plausible self-hosted, or Google Analytics) for the dashboard "configured analytics" state.
4. Who besides you will use Studio in Phase 2 (for role setup and usability testing)?

## 31. Decision record

| # | Decision | Status | Conditions / notes |
|---|---|---|---|
| D1 | Independent section-based engine; Builder not a dependency | **Approved** | Reuse only verified MIT code with attribution |
| D2 | `abenext_studio` app; Frappe required, ERPNext optional | **Approved** | |
| D3 | Generated custom collection DocTypes | **Approved with safeguards** | §11.1 namespace, field allowlist, additive migrations, trusted workflow |
| D4 | Vanilla motion engine; no GSAP | **Approved** | Revisit only after licence review |
| D5 | Vue 3 + frappe-ui for authenticated UI only | **Approved pending licence/version check** | Public pages never load it |
| D6 | One website per site; separate sites per customer | **Approved** | |
| D7 | Isolated local v15 bench + staging | **Approved** | 8 GB preferred |
| D8 | Private repo during development; licence model decided before external distribution | **Approved** | |
| D9 | Dependency/asset/permission register; no private material in templates | **Approved** | CI enforcement |
| D10 | Dedicated clean production bench for abenext.com | **Approved in principle** | Explicit approval of the migration plan (§22) required |
| D11 | Limited composition primitives (`layout.compose`) | **Approved (29 Nov 2026)** | Phase 3; limited, validated primitives only |
| D12 | Studio shell as authenticated standalone route `/studio` (not a Desk Page) | **Approved (29 Nov 2026)** | Built in Milestone 1.1 |
| D13 | Role set (§6.5) | **Approved (29 Nov 2026)** | Built in Milestone 1.1 (`abenext_studio/permissions.py`) |
| D14 | No custom HTML/CSS/JS in v1; allowlisted embeds only | **Approved (29 Nov 2026)** | Release gate |
| D15 | Immutable pre-rendered publications with private artifact storage | **Approved (29 Nov 2026)** | Milestone 1.4; snapshot completeness per C8 |
| D16 | Studio deployed only to clean benches with standard migrations; not to the shared bench | **Approved (29 Nov 2026)** | Standard Frappe migrations; never the shared bench |

## 32. Approved corrections (C1–C10, 29 Nov 2026)

These corrections were set when the architecture was approved. They refine earlier sections without reopening
approved decisions. Where a correction changes an earlier section, the earlier text is superseded.

### 32.1 C1–C2 Onboarding persistence, resume, retry and duplicate prevention (supersedes §15.3 persistence)

The wizard no longer stores progress on `Studio Website` (which must not exist until generation). A separate
DocType holds the temporary setup state. It is built with the wizard in Phase 3; the model is fixed now.

**Studio Onboarding Session** (module Studio Core)

| Field | Type | Purpose |
|---|---|---|
| `session_id` | Data, unique (UUID) | Stable id the shell resumes from |
| `status` | Select: In Progress, Generating, Completed, Failed, Abandoned | Lifecycle |
| `current_step` | Select (business, template, branding, pages, connect, review) | Resume point |
| `data` | JSON | Validated answers per step (schema-checked on each save) |
| `draft_rev` | Int | Optimistic revision; every save sends `base_rev` (C10) |
| `idempotency_key` | Data, unique | Generated once per session; reused on retry |
| `website` | Link Studio Website | Set when generation completes |
| `attempts`, `last_error`, `failed_step` | Int / Small Text / Data | Retry and support information |
| `expires_on` | Datetime | Abandoned sessions are cleaned up after 30 days |

Rules:

1. **One active session per site.** Starting the wizard returns the existing In Progress or Failed session
   instead of creating another (checked under a row lock).
2. **Save and resume.** `save_onboarding_step(session_id, step, data, base_rev)` validates the step, stores it
   and increments `draft_rev`. A stale `base_rev` returns a conflict, never a silent overwrite.
3. **Idempotent generation.** `generate_draft(session_id)` sets status Generating and calls *Create website from
   template* (§32.7) with the session's `idempotency_key`. If a website was already created with that key, the
   existing website is returned. A site that already has a Studio Website refuses generation (one website per
   site, D6).
4. **Failure and retry.** Generation runs in one database transaction where possible; media and artifact steps
   are compensated on failure. The session moves to Failed with `failed_step` and `last_error`, and Retry
   re-runs generation with the same key. *Clean up* removes partial records created under that key.
5. **Completion.** On success the session is Completed and linked to the website; the shell opens the editor.
   Nothing is ever auto-published.

### 32.2 C3 Create a website in Studio, then export it as a template

The internal template workflow needs no hand-written package files:

1. Build the website in Studio (pages, sections, theme, motion, collections).
2. **Export as Template** (Studio Administrator / Website Designer with `manage_templates`):
   - choose pages, blocks, theme, menus and collection *schemas*;
   - **content replacement step**: every record and asset marked as customer content must be replaced with
     neutral sample content, or explicitly confirmed as neutral, before export continues;
   - the exporter generates the manifest (§12.3), dependency list (components, presets, illustrations and
     their versions) and checksums automatically.
3. **Validate**: the same validator used for imports (schema, dependencies, allowlisted files, size limits,
   no secrets, no private files, no executable code).
4. **Preview assets**: desktop and mobile previews rendered from the package by the shared renderer
   (headless capture in development/CI).
5. **Version**: semantic version and changelog entry; the previous version stays installable.
6. **Publish to library**: stored as a Studio Template Version in the local library. The online marketplace is
   future work and published sites never depend on it.

### 32.3 C4 Engine independence check in Phase 1

Milestone 1.3 includes a small unrelated sample website (fictional *Juniper Bakery*: different colours, type,
layout and content) built only from generic components. It must render without any Abenext asset, text or
style. A test fails if Abenext-specific identifiers appear in its output.

### 32.4 C5 Neutral Elevate content

The commercial **Elevate** template ships with neutral sample content for a fictional technology company.
Abenext's real content, product information and client case studies are migrated as **site data** of the
abenext.com website (Milestone 1.6), never inside the template package. A package validation rule rejects
known Abenext identifiers (company name, domains, client names, real case-study slugs).

### 32.5 C6 Analytics are optional

The engine has no analytics dependency. An optional *analytics provider* setting (default: none) can add a
privacy-respecting snippet through an allowlisted integration, only after an administrator turns it on. No
tracking is added to the Studio shell.

### 32.6 C7 Separate, clearly defined template operations

| Operation | What it changes | Precondition | Permission |
|---|---|---|---|
| Install template into library | Library only; no website change | Valid package | `manage_templates` |
| Create website from template | Creates the site's Studio Website and draft | No Studio Website exists | `administer` or onboarding |
| Switch template | New draft with a planned, reviewed diff | Website exists | `design` |
| Import page(s) | Adds pages to the existing draft | Website exists; route check | `design` |
| Import section | Adds a section to one draft page | Page exists | `design` |
| Update template version | Planned three-way update into a draft | Newer version installed | `manage_templates` + `design` |

Each operation has its own API, validation, idempotency key and preview of changes. None of them publishes.

### 32.7 C8 Complete publication snapshots

A publication artifact contains everything needed to serve it again exactly:

- rendered HTML for every route, plus the 404 page;
- compiled theme CSS and the component CSS/JS bundle actually used, content-addressed (hashed);
- the motion runtime and presets used;
- every published media derivative referenced by the HTML;
- a manifest with checksums, engine version and component versions.

Artifacts are copied into private publication storage and never reference mutable app `/assets/...` paths, so
rollback still works after app upgrades. Rollback re-points the live pointer to an existing artifact after an
integrity check; it does not re-render.

### 32.8 C9 Drafts and draft media are never public

Studio Asset originals are private Frappe files. Draft pages render only through the permission-checked preview
(token + session, `noindex`, `no-store`). Publication promotes only the media derivatives referenced by
published pages to public, content-addressed paths. The public renderer reads only the current publication, so
unpublished content cannot reach a public URL. Tests cover direct-URL access to draft media and preview routes.

### 32.9 C10 No silent overwrites during concurrent editing

Every editable draft document has an integer `draft_rev`. Saves send `base_rev` and the server updates with a
compare-and-swap (`... WHERE draft_rev = base_rev`). A mismatch returns a conflict with the current server
version; the shell offers reload, compare or copy-my-changes. Publishing uses a lease lock with a fencing token
(§13.5). Revision foundations arrive in Milestone 1.2; conflict tests are part of 1.2 and 1.4.

*End of Phase 0 architecture v0.3.*

