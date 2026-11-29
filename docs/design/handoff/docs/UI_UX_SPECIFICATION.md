# Abenext Studio — Product UI/UX specification (design baseline)

## Product principles

The editor should feel like professional creative software inside the Frappe ecosystem, not an ERP transaction. Keep the application UI calm and efficient and let the customer's website be visually expressive. Lead with the outcome: **Beautiful websites. Connected businesses.** Target business owners, marketing staff, designers, and implementation partners. One site/customer initially; ERPNext optional.

## Visual system

Use the original Abenext wordmark with a separate `studio` descriptor, never redraw the logo. Keep the editor shell branding separate from the editable customer theme. The supplied demo uses a green fictional manufacturing theme to demonstrate that independence. Use the existing approved production font assets rather than embedding fonts from this package.

| Token | Value / intent |
|---|---|
| Brand accent | #F2115C — emphasis, selection outline, decorative motif |
| Action primary | #C20D49 — accessible pink CTA with white text; verify contrast |
| Action hover | #A90B40 |
| Navy / text | #000B20 |
| Secondary text | #526178 |
| Canvas | #FFFFFF |
| Frost / app background | #F5F7FA |
| Selected tint | #FDE7EF |
| Borders | #E2E8F0 |
| Success / tint | #16794B / #E6F6EC |
| Warning / tint | #925400 / #FFF3D6 |
| Error / tint | #B42318 / #FDE8E8 |
| Focus | Visible pink outline plus contrast-tested offset, never color alone |
| Typography | Manrope headings; Inter body/UI; IBM Plex Mono technical labels |
| Type sizes | 32–40px app page title; 24px section title; 17px card title; 13–14px UI; 12px labels; avoid tiny text for core actions |
| Spacing | 4px base; 8/12/16/24/32/40px; dense settings controls, generous page spacing |
| Radius | 7–9px controls; 12–14px cards; modest shadows only for floating or selected UI |
| Layout | 230px navigation, 64px shell header; editor toolbar ~60px, structure 240–260px, inspector 300–340px, flexible canvas |
| Motion | 120–200ms microinteraction; 180–260ms panels; reduced-motion support; don't animate every control |

Use consistent line icons (approved Lucide library where appropriate), semantic status text, modest elevation, keyboard focus and WCAG AA contrast. Primary action in each screen is clear; destructive actions require confirmation and explain impact. Prefer one meaningful CTA over multiple conflicting actions. Do not use decorative numeric dashboards.

## Screens and reference mapping

| PNG reference | Screen / purpose | Key production behaviour |
|---|---|---|
| 01-welcome | First run | Create, explore, manage existing, detect existing public site without changing it |
| 02-template-library | Template gallery | Search/filter, real previews, version, compatibility, installed status, free/premium later |
| 03-template-preview | Full template detail | Interactive desktop/mobile view, pages, component dependencies, install into draft |
| 04-onboarding-business | Wizard | Company/industry; optional approved ERP Company import; save/resume |
| 05-onboarding-branding | Wizard | Logo, theme, colour, fonts; visible preview and contrast checks |
| 06-onboarding-review | Wizard | Review template, selected pages, brand and optional integration; idempotent draft generation |
| 07-dashboard | Website overview | Actual state, quick actions, launch checklist, draft/live preview, no fake analytics |
| 08-visual-editor-desktop | Visual editing | Section list, selection, inspector, same renderer, autosave, undo/redo, preview/publish |
| 09-visual-editor-mobile | Responsive preview | True viewport, responsive layout and mobile controls |
| 10-component-library | Add section drawer | Search/category, variant preview, insert compatible section at desired location |
| 11-branding-studio | Global design tokens | Logo, palette, fonts, type scale, spacing, accessible preview |
| 12-motion-studio | Presets | Actual per-preset preview, configurable validated settings, reduced motion |
| 13-media-library | Media | Private uploads, public publication status, credits, alt text, licence, reference tracking |
| 14-content-management | Business records | Collection forms, filters, role access, draft/published state, revision coverage |
| 15-integrations | Studio Connect | Optional ERPNext capabilities, authorized mapping, test connection, disable safely |
| 16-publish-and-domains | Publishing | Real validation checks, domain ownership, DNS/HTTPS, explicit publish, progress/error recovery |
| 17-revision-history | Versions | Publication identity, preview/diff, restore draft vs rollback live, permission and retention |

Additional production screens not fully drawn: pages list (included in demo), page SEO settings, form builder, enquiries list, navigation/menu editor, role/settings, permissions/error states, route conflict/migration dialog, asset picker, template update/switch diff, protected preview, template import/export. Apply the same shell and design tokens. Do not treat absence of screenshot as absence of requirement. Do not build future marketplace billing or AI prematurely.

## Onboarding journey

Install on clean Frappe site -> Workspace Open Studio -> welcome -> create new draft -> business info -> choose template -> brand -> pages -> optional Connect -> review -> generate draft -> editor -> review content/responsive/SEO -> validate domain/route -> publish. Existing Studio website opens dashboard. Existing non-Studio public website must remain live until explicit migration/cutover. Existing ERPNext /login /app /api and portal routes must not be captured.

Design a resumable wizard with clear step count. Allow skip optional steps. Preserve input and explain validation near the affected control. Template previews must be real in production and identify uninstalled dependencies. Use safe placeholder content and identify it as sample. After creation show meaningful next actions and an actual checklist. No auto-publish. Domain setup must show DNS/HTTPS results from verified checks, not assumed readiness.

## Editor interaction contract

- Select a section either in canvas or left hierarchy; synchronize highlight, keyboard focus and inspector. Global header/footer have explicit global edit affordance. Show the selected component name, supported variant and relevant properties.
- Inspector tabs: Content, Layout, Style, Motion and Data where supported. Use schema-generated validated inputs; keep invalid state with clear reason and disable unsafe actions. Text edit, media picker, brand tokens, supported layout variants, responsive options, safe link picker and motion controls. Do not show raw JSON to ordinary users.
- Content mode hides/protects design controls; Designer mode permits authorized layout changes. Enforce on server. Explicit permission to publish, rollback, modify integrations and install packages.
- Add sections from searchable drawer; preview variant; insert at explicit position; duplicate with unique ID; hide without deleting; reorder with drag/drop AND keyboard up/down controls. Delete confirmations must consider global references and published content.
- Canvas desktop/tablet/mobile should use actual responsive iframe viewports. Preview uses same public renderer, but authorized draft data, with no live cache leakage. Support canvas fit/zoom, collapsible panels, scroll to selected section, and preserve viewport during edits. Use trusted postMessage origin/source validation.
- Undo/redo local edits and save draft independently; distinguish saving, saved, failed, offline, conflict and unsaved. Do not show saved before server confirms. Use optimistic revision check; on conflict offer reload/compare/copy changes, not silent overwrite. Draft saves must not publish.
- Preview animation using named preset and options, replay/pause and system reduced-motion. Preset catalogue shows actual supported preview; disable incompatible presets with reason. Motion is secondary to readable content.
- Publish opens review screen; present blocking errors vs warnings. Verify affected route/domain permissions, content, assets, forms, public data, SEO/accessibility. Show real progress, immutable publication ID and result. Failed publish leaves previous site intact.

## Responsive and accessible behaviour

Desktop is the main design environment. At <=1280px allow collapsing side panels and fitting canvas. At tablet widths use drawer inspector/structure, not tiny fixed columns. On phones prioritize content management, review, publish and simple edits; clearly indicate advanced desktop-only actions while preserving accessible alternatives. Responsive public templates must be tested at 390, 768 and 1440px or more. WCAG AA colour/keyboard/focus, visible labels, error descriptions, logical tab order, dialog focus trap and escape, live status announcements, no reliance on drag/drop alone, no forced animation or scroll hijacking. All meaningful public content visible without JS; use reduced-motion and pause for appropriate loops.

## Mandatory UI state designs before frontend completion

First-run/no website, existing site detected, missing template/dependency, template invalid, onboarding resume/failure, empty collection, upload progress/error, offline autosave, conflict, unsupported device, no permission, ERPNext absent, integration mapping invalid, form spam/error, publication building, publication failed with retained live state, domain/DNS pending, published confirmation, revision rollback confirmation, no analytics configured. Show actual system state and recovery actions. No false status badges or fake statistics.

## Customer value and product measures

Use evidence rather than promising a specific creation time. During private beta test first-run completion, time to first editable draft, ability to change headline/image/brand, successful preview/publish, frequency of developer help, failed publish recovery and template-install errors. Gather feedback from at least one nontechnical operator and an ERPNext partner. Track privacy-conscious, opt-in analytics only as appropriate. Future central library can offer more templates, trusted component packs, premium motion, hosting and agency support; do not force a live marketplace dependency for published sites.

## Delivery quality bar

Match reference composition and visual hierarchy but implement accessible, production-quality controls. Test actual flows on clean staging, capture before/after screenshots, review keyboard and mobile layout, protect all role permissions and guest data, and provide a clear mapping from each mock screen to real APIs/DocTypes. The prototype has mock thumbnails and in-memory state; do not confuse it with a Frappe app. The production visual editor should be more complete than the prototype, not limited by its demo shortcuts.
