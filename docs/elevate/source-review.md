# Elevate: source review and build plan (Milestone 1.6)

Reviewed on 1 Dec 2026, before any Elevate code was written.

## 1. Which website source is the latest

| Source | State |
|---|---|
| Live abenext.com | Home page with product hero, services, Abenext AI demos, industries, projects, **live demos** (`/dashboard`, `/customer-portal`, `/yarn-dyeing`, `/hospital-management`), approach, why section, CTA; `/work`, `/work/<slug>`, `/contact` |
| GitHub `Abenext/abenext_website` (`develop`, 7446f631, pushed 27 Nov) | **Behind the live site**: no demo pages, no `abx_demo_base.html`, older `abx.css` (92 KB) |
| Local website work (29 Nov, v13–v16) | Matches the live site: demo pages and their assets, `abx.css` 125 KB, `abx.js` 29 KB |

Fact: the live site's code is not in GitHub. **Blocker B5 (owners):** push the live website source to its repository so
the migration in 1.7 compares against a versioned baseline. Elevate is built from the local copy, which matches live.

## 2. Design authority (in order)

1. Owners' latest corrections (no standalone app development, no named-system migration offering).
2. `docs/abenext-brand/BRAND_GUIDELINES.md`, `MOTION_SPEC.md`, `design-tokens.css`.
3. Primary references 01–03 (light brand board, product-led hero, full homepage), used as inspiration only. Their
   service cards for custom/web/mobile development and "ERP migration" are **out of scope** and are not reproduced.

## 3. Elevate is a template, not a copy

* Elevate ships with **neutral sample content** for a fictional company ("Northwind Systems", example.com addresses,
  the reserved 555 phone range, every record `is_sample = 1`). No Abenext text, logo, colour, client or number.
* Elevate's default theme is its own (navy ink, one accent, light surfaces). Abenext's brand colours and fonts are
  **site data**, applied when abenext.com is set up from Elevate in the isolated environment.
* Abenext's real services, industries and projects become **collection records** on that site, not template content.
* Live demo pages stay with `abenext_website` (their own routes) until the cutover; Studio's reserved-route check already
  refuses to take them.

## 4. Section inventory → Elevate components

| Live section | Elevate component | Kind |
|---|---|---|
| Header with mega menus, keyboard support, mobile drawer | `nav.header-mega` | new |
| Hero: headline with rotating word, CTAs, product stage with tabbed scenes and KPI counters | `hero.product-stage` | new |
| "One technology partner": service list + highlight panel | `features.service-grid` | new |
| AI tools with scripted demos | `showcase.app-demo-tabs` | new |
| Industries photo cards | `collection.cards` (photo variant) bound to Industries | extend |
| Projects explorer with step-by-step workflow | `collection.case-study-explorer` bound to Case studies | new |
| Live demos | `cards.list` | existing |
| Approach (five steps) | `timeline.progress` | new |
| Why section (four reasons) | `content.split-list` | new |
| CTA band | `cta.band` | existing |
| Footer columns | `nav.footer-columns` | new |
| Contact form → Lead | `form.enquiry` + enquiry handler | new |

Presets to add: `path-draw` (Next Path motif), `scene-cycle` (hero scenes), `demo-sequence` (scripted demos),
`scroll-sync`. All follow the existing guarantees: content visible without JavaScript, reduced motion respected,
pause control for loops.

## 5. Build order

| Part | Content | Status |
|---|---|---|
| 1.6a | Template package format and installer (declarative, no code, transactional, idempotent); Elevate theme, pages, menus and sample records; `nav.header-mega`, `nav.footer-columns`, `timeline.progress`, `content.split-list` | In progress |
| 1.6b | `hero.product-stage`, `features.service-grid`, `showcase.app-demo-tabs`; presets `path-draw`, `scene-cycle`, `demo-sequence` | Planned |
| 1.6c | `collection.case-study-explorer`, photo variant, `form.enquiry` → Lead, analytics setting (default none, C6), abenext.com as site data in the isolated environment, side-by-side screenshots | Planned |

Nothing here changes the publishing engine, media library, collections, permissions or revisions; Elevate uses them.
