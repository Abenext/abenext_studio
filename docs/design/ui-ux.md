# Abenext Studio — UI/UX Design

| | |
|---|---|
| **Version** | 0.2 (Phase 0B) |
| **Date** | 28 November 2026 |
| **Baseline** | Abenext Studio UI/UX handoff (17 screens 1600×1000, offline prototype, `UI_UX_SPECIFICATION.md`) |
| **Companion** | `docs/architecture/phase-0.md` v0.2 · `docs/design/implementation-matrix.md` |
| **Status** | Draft for review |

This document turns the design baseline into a buildable specification: routes, screen flows, state machines, responsive and accessibility rules, the mandatory UI states, and every deliberate deviation from the prototype with its reason. The prototype is a design reference with in-memory state; nothing here assumes its simulated behaviour.

---

## 1. Product principles

1. **Calm tool, expressive websites.** The Studio shell is quiet and efficient; the customer's website carries the visual drama.
2. **Outcome first.** "Beautiful websites. Connected businesses." Every screen leads with the next useful action.
3. **Drafts are safe.** Nothing a user does in Studio changes the live website until they Publish (or Roll back) with the Publisher role.
4. **Truthful status.** Saving, Saved, Conflict, Publishing, Published, Connected, Verified: all of these come from the server. No fake metrics, no simulated readiness.
5. **No code for normal work.** Business owners never see JSON, HTML, CSS or JavaScript.
6. **Shell ≠ theme.** Studio always uses the Abenext Studio design system; the website theme only affects the canvas.

## 2. Design system (Studio shell)

The token table in the baseline specification is adopted unchanged. Summary:

| Token | Value | Use |
|---|---|---|
| Brand accent | `#F2115C` | Selection outline, decorative motif, active nav marker |
| Action primary / hover | `#C20D49` / `#A90B40` | Primary buttons (white text, AA) |
| Ink / secondary | `#000B20` / `#526178` | Text |
| Canvas / app bg | `#FFFFFF` / `#F5F7FA` | Surfaces |
| Selected tint | `#FDE7EF` | Selected nav item, selected list row |
| Border | `#E2E8F0` | 1 px borders |
| Success / warning / error | `#16794B` / `#925400` / `#B42318` with tints | Status text always paired with an icon + label |
| Focus | 2 px `#C20D49` ring, 2 px offset, plus 1 px white inner on dark | Never colour-only |
| Fonts | Manrope (titles), Inter (UI), IBM Plex Mono (technical labels: routes, versions, ids) | Production font files from the licensed set |
| Sizes | Page title 32–40, section title 24, card title 17, UI 13–14, labels 12 | No core action below 13 px |
| Spacing | 4 px base: 8/12/16/24/32/40 | Dense inspector, generous page layouts |
| Radius | Controls 7–9, cards 12–14 | |
| Layout | Sidebar 230, header 64, editor toolbar ~60, structure 240–260, inspector 300–340 | |
| Motion | Micro 120–200 ms, panels 180–260 ms; reduced motion respected | Don't animate every control |

Icons are Lucide (ISC), 16/20 px, 1.75 px stroke. Logo: original Abenext wordmark with a separate "studio" descriptor, never redrawn.

## 3. Information architecture and routes

The shell lives at `/studio` (authenticated SPA, architecture §15.1). The Desk workspace "Abenext Studio" keeps admin and technical forms and an **Open Studio** shortcut.

| Route | Screen | Ref PNG | Phase |
|---|---|---|---|
| `/studio` | Router: no website → `/studio/welcome`; otherwise `/studio/overview` | — | 2 |
| `/studio/welcome` | First run | 01 | 3 (Phase 2 shows a minimal version for abenext.com) |
| `/studio/new/:step` | Wizard (`business`, `template`, `branding`, `pages`, `connect`, `review`) | 04–06 | 3 |
| `/studio/overview` | Dashboard | 07 | 2 |
| `/studio/pages` | Pages list | (demo) | 2 |
| `/studio/pages/:page/settings` | Page settings and SEO | — | 2 |
| `/studio/editor/:page` | Visual editor (full screen, no sidebar) | 08–10 | 2 |
| `/studio/templates` | Template library | 02 | 3 |
| `/studio/templates/:id` | Template detail and preview | 03 | 3 |
| `/studio/branding` | Branding studio | 11 | 2 |
| `/studio/motion` | Motion studio | 12 | 2 |
| `/studio/media` | Media library | 13 | 2 |
| `/studio/content` · `/studio/content/:type` · `/studio/content/:type/:record` | Content | 14 | 2 |
| `/studio/navigation` | Menus and global header/footer | — | 2 |
| `/studio/forms` · `/studio/enquiries` | Forms and enquiries | — | 2 |
| `/studio/connect` | Integrations ("Studio Connect") | 15 | 2 (lead capture); later capabilities 5 |
| `/studio/publish` | Publish and domains | 16 | 2 |
| `/studio/history` | Publications and draft history | 17 | 2 |
| `/studio/settings` | Website settings, roles overview, restart onboarding, retention (admin) | — | 2 |
| `/studio/templates/updates/:installation` | Template update / switch review | — | 4 |
| `/studio/import` · `/studio/export` | Package import / export | — | 3 |
| `/studio/preview/:page` | Server-rendered preview (iframe target, not SPA) | — | 2 |

Sidebar groups (from the baseline): **Workspace**: Overview, Pages, Visual editor, Templates. **Design & content**: Branding, Content, Media library, Motion. **Manage**: Connect, Publish & domains, Revision history. Footer: Settings (admin), Help.

## 4. Core flows

### 4.1 First run → first draft → publish

```mermaid
flowchart TD
    A[Desk: Open Studio] --> B{Studio website exists?}
    B -- yes --> OV[Overview]
    B -- no --> W[Welcome]
    W -->|Create my website| N1[Business]
    W -->|Explore templates| L[Template library] -->|Use this template| N1
    W -.->|Existing non-Studio site detected| X[Notice: your live site stays as is;<br/>Studio builds an isolated draft]
    X --> N1
    N1 --> N2[Template] --> N3[Branding] --> N4[Pages] --> N5[Connect - optional, skippable] --> N6[Review]
    N6 -->|Generate draft| G{Generation}
    G -- failed --> GF[Failed step + Retry / Clean up]
    GF --> G
    G -- done --> E[Editor: homepage]
    E --> CK[Launch checklist on Overview]
    CK --> P[Publish review]
    P -->|blocking errors| E
    P -->|Publish| PR[Progress]
    PR -->|failed| PF[Failed: live site unchanged + reason]
    PR -->|live| PD[Published #seq]
```

### 4.2 Everyday edit

```mermaid
flowchart LR
    OV[Overview] -->|Edit website| ED[Editor]
    ED -->|select section| IN[Inspector]
    IN -->|edit field| AS[Autosave]
    AS -->|409| CF[Conflict panel]
    AS -->|ok| ED
    ED -->|Preview| PV[Protected preview tab]
    ED -->|Publish| PB[Publish review]
```

### 4.3 Existing non-Studio website (abenext.com migration path)

```mermaid
flowchart LR
    D[Detect existing home/routes] --> I[Isolated Studio draft]
    I --> R[Route conflict report]
    R --> C[Cutover review: routes Studio will take over, hooks that change, rollback]
    C -->|Publisher approves| CU[Cutover + publish]
    CU -->|problem| RB[Rollback to previous routing]
```

The automatic import of arbitrary HTML websites is **not** offered in v1. The abenext.com migration uses a dedicated seed script (architecture §22).

## 5. State machines

### 5.1 Document save status (editor, branding, content forms)

```mermaid
stateDiagram-v2
    [*] --> Saved
    Saved --> Unsaved: local edit
    Unsaved --> Saving: debounce 1.5 s / blur / Ctrl+S
    Saving --> Saved: 200 (new draft_rev)
    Saving --> Conflict: 409
    Saving --> Failed: 4xx/5xx
    Saving --> Offline: network error
    Offline --> Saving: reconnect (queued edits replay)
    Failed --> Saving: Retry
    Conflict --> Saved: Reload theirs
    Conflict --> Unsaved: Copy my changes after reload
```

The status chip shows: `Saved · rev 41` · `Saving…` · `Unsaved changes` · `Offline — changes kept on this device` · `Couldn't save — Retry` · `Conflict — someone else changed this page`.

### 5.2 Publish dialog

```mermaid
stateDiagram-v2
    [*] --> Review
    Review --> Validating: open (server validate)
    Validating --> Blocked: blocking errors
    Validating --> Ready: no blocking errors
    Blocked --> [*]: Go to issue
    Ready --> Publishing: Publish (Publisher only)
    Publishing --> Live: server Live
    Publishing --> Failed: server Failed
    Failed --> Review: Try again
    Live --> [*]
```

Progress steps are mapped from publication status: Capturing → Validating → Rendering → Going live.

### 5.3 Wizard

States per step: `untouched → editing → valid → saved`. Navigation: Back is always allowed; Continue saves the step (server) before moving on; closing resumes at `onboarding_state.current_step`. Generate draft is idempotent: double-click and refresh safe.

### 5.4 Template install / update

`Compatibility check → Ready to install | Blocked (missing components/capabilities) → Installing (step list) → Installed | Failed (Retry / Clean up)`.

## 6. Screen specifications

Each screen uses the shell header: breadcrumb (`Studio / Screen`), environment badge (only on staging: "Staging"), **Open editor** (primary context action), user menu.

### 6.1 Welcome (01)
- Left: headline "Beautiful websites. Connected businesses.", supporting line, **Create my website** (primary), **Explore templates** (secondary), note "No coding needed for supported content and design changes."
- Right: a **real rendered preview** of a production template's homepage (not a concept image), labelled with the template name.
- If a non-Studio public site exists: info banner "Your current website at {domain} stays live. Studio builds a separate draft; you decide when to switch."
- Footer: "Built for Frappe · ERPNext optional".

### 6.2 Template library (02)
- Header: title, subtitle, **Create website** (only when no website exists; otherwise **Import page** / **Update template** contextual actions).
- Filters: industry chips; search; motion level; "Installed".
- Cards: thumbnail from package previews, name, category, status chip (**Production** / **Concept** / **Installed v1.2** / **Update available**), motion level, **Preview**.
- Concept templates: preview only; Install disabled with reason "Concept design — not yet installable".

### 6.3 Template detail (03)
- Live interactive preview (desktop/tablet/mobile toggle) rendered from the package sample data by the real renderer (sandboxed, noindex).
- Right panel: **compatibility report**: pages included, components (id + version: ✓ installed / ✗ missing), presets, capabilities (optional/required), licence, version and changelog.
- Primary: **Use this template** (wizard pre-filled) or **Import pages…** for an existing website. Disabled with a reason when incompatible.

### 6.4 Wizard (04–06)
- Stepper "Get started · n of 6": Business, Template, Branding, Pages, Connect, Review.
- Left: form card; right: **live preview** of the selected template with the user's name, colours and logo applied (rendered server-side from a temporary draft theme; refresh is debounced).
- **Business:** company name, industry, country, short description, contact email/phone (optional); "Import from ERPNext Company" (only if the capability is available and the user has permission; shows exactly which fields will be copied).
- **Template:** the library grid filtered by industry; selected-state outline.
- **Branding:** logo upload (Studio Asset pipeline), primary colour (swatches + custom input), secondary/surface/ink, heading/body fonts from the licensed font list, motion style (Calm / Standard / Expressive presets for defaults). **Inline contrast results** ("Text on buttons: AA ✓").
- **Pages:** checklist of template pages (required pages locked on), with route preview.
- **Connect:** optional; "Send website enquiries to CRM" toggle shown only if available, with an explanation of what will be created. Skippable.
- **Review:** summary table, "This creates a draft only. Your live website stays untouched." → **Generate draft**.
- Generation view: step list with real progress; on failure, the failed step plus Retry / Clean up.

### 6.5 Overview / dashboard (07)
- Card 1: website preview (**live** publication if one exists, else draft), status chip (Draft / Live · published #seq · date), unpublished changes count with link, **Edit website**.
- Card 2: **Launch checklist** computed by the server: template chosen, brand set, content reviewed (no sample content left), SEO basics, domain and HTTPS verified, first publication. Each item: status + action.
- Card 3: Connect: enquiries capability status and enquiries this week (only if configured; otherwise "Not set up").
- Quick actions: Manage pages, Edit branding, Explore templates, Manage images.
- Recent activity: latest saves and publications (real audit data).
- No analytics card unless analytics is configured (then: provider name + link).

### 6.6 Pages list
Table: title, route (mono), status (Draft changes / Live / Excluded), last edited by/at; actions: Edit, Settings (SEO), Duplicate, Exclude/Include, Delete (confirmation shows route impact and redirect suggestion). **New page** offers Blank (designer) or From template page.

### 6.7 Visual editor (08–10)
- **Toolbar:** back, page selector (with search), status chip, Content | Designer segmented control (Designer hidden for Content Editors), device toggle (Desktop 1440 / Tablet 1024 / Tablet portrait 768 / Mobile 390), fit/zoom, Undo/Redo, Preview (opens protected preview in a new tab), **Publish** (Publisher) or **Request publish** (others; notifies Publishers; later phase).
- **Structure panel:** page title; Header (global block, lock icon → "Edit global header" with a warning that changes apply to every page); sections list with drag handle, visibility icon, kebab menu (Duplicate, Hide/Show, Move up/down, Detach block, Delete); insertion "+" between sections; Footer (global). Keyboard: ↑/↓ to move selection, Alt+↑/↓ to reorder, Enter to open inspector, Delete with confirmation.
- **Canvas:** iframe at the true viewport width; hover outline (1 px brand), selected outline (2 px brand) with a label chip "Hero · Section"; clicking text in Content mode focuses the matching inspector field (inline editing deferred, §10.3); scroll position preserved during re-renders; "Scroll to selected".
- **Inspector:** header with component name, variant, version (mono); tabs Content, Layout, Style, Motion, Data (only those the component supports). Controls are generated from the schema; validation messages sit next to fields; invalid fields keep their value and block publish (not save). The image field opens the **asset picker** (search, upload, alt text required for content images). The link field opens the **link picker** (page, anchor, collection item, external URL).
- **Add section drawer (10):** slides over the canvas from the structure panel; search; categories (Hero, Features, Showcase, Collections, Gallery, Testimonials, FAQ, Contact, CTA, Layout); cards with variant thumbnails; inserts at the chosen insertion point. Components the role can't add are hidden; incompatible ones show the reason.
- **Mobile canvas (09):** a true 390 px viewport; the inspector shows a "Mobile" badge on responsive fields.

### 6.8 Branding studio (11)
Left: Brand identity (name, logo, logo on dark, favicon), colour roles (Primary/action, Surface, Ink, Accent, plus an "Advanced tokens" disclosure with the full token list), Typography (heading/body/mono from licensed fonts; scale preset), Shape and spacing (radius scale, density). Right: **Brand preview** rendered with the draft theme: hero sample, buttons in all states, links, cards, form fields, and a dark section if allowed. A contrast report panel lists each checked pair with ✓/✗ and suggestions. Save = draft; publish applies it.

### 6.9 Motion studio (12)
Grid of the **real v1 presets** (architecture §9.3), each tile with an actual live preview (plays on hover/focus, static frame when reduced motion is on). The detail panel shows validated options (duration, delay, easing, stagger, trigger, direction, scroll start/end where applicable, mobile behaviour) with **Replay**. A note says presets are registered code; editors configure options only. When opened from the editor, the panel targets the selected section's animation target and disables incompatible presets with a reason.

### 6.10 Media library (13)
Grid/list toggle; filters (All, Images, SVG, Fonts, Illustrative, Unused, Published); upload (drag-and-drop + button) with per-file progress and errors. Card: thumbnail, name, chips (Draft only / Published / Illustrative), dimensions. Detail drawer: alt text, caption, credit, licence reference, illustrative toggle, focus point picker, redistributable flag (admin), **Where used** (pages/sections/publications), Replace, Archive (blocked while referenced by drafts; allowed for published-only references with an explanation). As a **picker** (from the editor), cards show **Insert**.

### 6.11 Content (14)
Collections overview cards (Services, Products, Projects…: record counts by status, sample count). Collection list: search, filters (status, sample), columns from the content type's list fields, bulk Approve/Archive (Publisher/Designer per role). Record editor: side panel form generated from the schema (tables for steps, deliverables, gallery), status control, "Sample content" badge with **Replace sample** guidance. A note explains that approved records go live on the next publish.

### 6.12 Navigation
Menu editor for Header and Footer: tree with one nesting level, drag + keyboard reorder, item editor (label, link picker, icon, description, badge). The global header/footer block settings are linked here too.

### 6.13 Forms and enquiries
Forms list (contact/enquiry forms used on the site), field editor (labels, required, help text; types from an allowlist), target (CRM Lead when available / Studio inbox), spam protection settings (read-only defaults + rate limit), success message. Enquiries inbox: list with status, opened from Lead (ERPNext) or Studio Form Submission; personal data visible only to permitted roles.

### 6.14 Connect (15)
Capability cards: **Enquiries to CRM**, **Company details import**, **Product catalogue** ("Coming later": disabled, no fake status). Each card: description, requirements, real status (Not set up / Connected — tested {time} / Error with reason), **Set up** → mapping form → **Test** → Enable; **Disable** with an impact note ("Enquiries will be stored in Studio instead").

### 6.15 Publish and domains (16)
Left: **Publication readiness**: the real validation report grouped into Blocking (must fix) and Warnings, each with a "Go to" link. Right: **Domain**: current domain, DNS records found, HTTPS certificate status and expiry (from a server-side check, with a timestamp and Re-check), route ownership. **Publication**: notes field, **Publish** (Publisher), and during publishing a progress list. Results: Published #seq with time and a link to the live site, or Failed with the reason and "Your live website was not changed."

### 6.16 Revision history (17)
Tabs: **Publications**: list (#seq, date, author, notes, Live/Pinned badges), actions Preview (protected), Roll back live (Publisher; confirmation explains that drafts are untouched), Pin/Unpin, Restore to draft. **Draft history**: per document (page, theme, menu, block, collection record) with author/time/reason, Compare (field diff), Restore to draft. The retention policy is shown ("Live, pinned, last 20 and last 90 days are kept").

### 6.17 Settings (admin)
Website info (company, contact, social), roles overview (who has which Studio role, with a link to the Desk user permissions), restart onboarding (confirmation; creates a new draft website only if none exists), retention, upload limits, reserved routes (read-only), Studio version and installed components/presets.

## 7. Responsive behaviour (shell)

| Width | Behaviour |
|---|---|
| ≥ 1440 | Full layout: sidebar + content; editor three columns |
| 1280–1439 | Editor: structure and inspector collapsible (toggle buttons); canvas fits |
| 1024–1279 | Sidebar collapses to icons; editor panels become **drawers** (left: structure, right: inspector) over the canvas |
| 768–1023 | Editor in drawers; Designer mode allowed but advanced items marked "Best on desktop"; tables become cards |
| < 768 (phones) | **Content mode only** in the editor (text, images, collection records, review), plus Overview, Content, Media, Publish review and History. Designer actions show "Available on a larger screen" with an explanation; no tiny fixed columns |

Public templates are tested at 390, 768, 1024 and 1440 px.

## 8. Accessibility (WCAG 2.2 AA)

- Visible labels on every control; error text tied with `aria-describedby`; required fields indicated in text.
- Logical tab order; skip link to main content; focus returned after dialogs; focus trap and Esc in dialogs and drawers.
- Live status via an `aria-live="polite"` region (save status, publish progress, upload progress).
- Drag-and-drop always has keyboard alternatives (Move up/down, Alt+↑/↓) and screen-reader announcements ("Hero moved to position 2 of 8").
- Canvas selection is mirrored in the structure tree (`aria-selected`); the inspector heading announces the selected section.
- Colour is never the only signal (icons + text on status chips).
- Reduced motion: shell micro-animations off; motion previews show static frames with a Play button.
- Target sizes ≥ 24×24 px (most ≥ 32 px).

## 9. Mandatory UI states

| State | Where | Design |
|---|---|---|
| First run / no website | `/studio` | Welcome screen |
| Existing site detected | Welcome, wizard, publish | Info banner; cutover only via explicit review |
| Missing template/dependency | Library, detail, install | Compatibility report; Install disabled with reason |
| Template invalid | Import | Validation errors per file; package not added |
| Onboarding resume | Wizard | "Continue where you left off" with the step name |
| Onboarding failure | Wizard generation | Failed step, Retry / Clean up |
| Empty collection | Content | Explanation + **Add first record** + "Use sample records" (designers) |
| Upload progress/error | Media, pickers | Per-file progress; specific reason (type, size, dimensions, quota) |
| Offline autosave | Editor, forms | Offline chip; edits queued on device; Retry |
| Conflict | Editor, forms | Conflict panel: Reload theirs / Compare / Copy my changes |
| Unsupported device | Editor on phones (designer) | "Available on a larger screen", with what is possible here |
| No permission | Any action/route | Explain which role is needed; hide unavailable actions where possible |
| ERPNext absent | Connect, wizard, forms | Capabilities show "Requires ERPNext"; forms store enquiries in Studio |
| Integration mapping invalid | Connect | Field-level errors; capability stays disabled |
| Form spam/error | Public site + enquiries | Public: friendly error, rate-limit message; admin: blocked counts only |
| Publication building | Publish | Progress steps from the server |
| Publication failed | Publish | Reason + "Your live website was not changed" |
| Domain/DNS pending | Publish | Records found vs expected; Re-check; never "Verified" without a check |
| Published confirmation | Publish | #seq, time, View live site, Revision history |
| Rollback confirmation | History | What changes (live), what doesn't (drafts), publication shown |
| No analytics configured | Overview | No numbers; "Analytics not set up" with a link to settings |
| Unavailable component | Editor | Section shows a placeholder with the component id/version; publish blocked for that page |
| Session expired | Anywhere | Modal login preserving unsaved edits (queued) |

## 10. Deviations from the prototype (with rationale)

| # | Prototype | Production | Reason |
|---|---|---|---|
| 1 | Website switcher dropdown in the sidebar | Static website name (no dropdown) | v1 is one website per site (D6); a switcher implies multi-site |
| 2 | "Demo workspace" badge | Environment badge only on staging ("Staging") | Truthful environment status |
| 3 | "Restart onboarding" in the sidebar footer | In Settings, with confirmation | Destructive-sounding action shouldn't be one click from every screen |
| 4 | Template "Included in this concept" checklist | Real compatibility report (components, versions, capabilities, licence) | Spec requires dependency visibility |
| 5 | Branding step: colour only | Logo, colours, fonts, motion style, inline contrast | Spec §Onboarding; contrast must be visible |
| 6 | "Replace image" select | Asset picker dialog (search, upload, alt text) | Real media library; alt text required |
| 7 | Add section inserts at the end | Insertion point between sections | Spec: "insert at explicit position" |
| 8 | Header/Footer lock icon only | "Edit global header/footer" affordance with an all-pages warning | Global blocks affect every page |
| 9 | Motion tiles partly illustrative | Only real presets, each with a live preview | Spec: actual supported previews |
| 10 | Media "Use in hero" on library cards | Insert only in picker mode; library shows a details drawer and where-used | Context-correct actions; reference tracking |
| 11 | Content table with "Prototype record" | Status Draft/Approved/Archived + sample flag + schema form | Content publication model |
| 12 | "Request connection" | Set up → Test → Enable with real status | No fake connected badges |
| 13 | "Simulate publish" | Publish review with server validation, progress, result | Real publishing |
| 14 | Revision history: single restore | Publications (rollback, pin, preview) and Draft history (restore to draft, compare) | Restore vs rollback are different actions |
| 15 | Canvas scaling for devices | True iframe viewport widths; fit is visual zoom only | Accurate responsive preview |
| 16 | Inline text edits apply on blur | Inline canvas editing deferred; edits via inspector, synchronised highlight | Safety and accessibility first; inline editing for plain text in a later Phase 2 iteration |
| 17 | Desktop-first only | Defined tablet and phone behaviour (§7) | Spec requirement |

No other redesign is intended. Visual composition, typography and hierarchy follow the screenshots.

## 11. Open UX questions

1. Should Content Editors see a read-only Designer view (to understand layout), or nothing? (Recommended: read-only view.)
2. "Request publish" workflow for non-Publishers: Phase 2 or later? (Recommended: Phase 4, after beta feedback.)
3. Analytics provider preference (affects §6.5 only when configured).
