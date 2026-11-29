# Changelog

All notable changes to Abenext Studio. Dates are in Asia/Karachi time.

## [Unreleased]

## [0.1.0.dev2] — 29 Nov 2026 — Milestone 1.2: Website data model

### Added
- DocTypes: Studio Website, Studio Settings, Studio Theme, Studio Theme Font, Studio Page, Studio Page Section,
  Studio Menu, Studio Menu Item, Studio Route, Studio Revision, Studio Social Link, with permissions for the six
  Studio roles.
- One website per site with an idempotent creation key, and a starting theme, home page and menus.
- Compare-and-swap saving: every save sends the revision it started from; stale saves get HTTP 409 with the current
  server state. Revisions (created, manual, checkpoints) with pruning.
- Stable section and menu item ids; route rules, reserved routes discovered from installed apps, and a route
  registry with a database unique index.
- Theme token validation (complete set, strict values) and a WCAG contrast report.
- Server-side content/design guard: Content Editors can change words and search settings but not routes, status,
  structure, layout, style or motion, from Desk or the API.
- Studio API: overview, website, pages, theme and menus.
- Shell: Overview with the real website and launch checklist; Pages list with New page, page settings drawer,
  conflict handling (reload latest / copy my changes), saved versions and delete.

### Fixed
- Phone navigation drawer now keeps keyboard focus inside it (K1). Dialogs close on Escape even after the focused
  element disappears.

## [0.1.0.dev1] — 29 Nov 2026 — Milestone 1.1: Application foundation

### Added
- Independent Frappe app `abenext_studio` (Frappe v15 required; ERPNext optional).
- Studio roles: Studio Administrator, Website Designer, Content Editor, Website Publisher, Media Manager,
  Analytics Viewer, created on install and by patch; the site Administrator gets Studio Administrator.
- Server-side capability model (`permissions.py`).
- Desk workspace **Abenext Studio** with Open Studio.
- Authenticated `/studio` app: guests are redirected to login; users without a Studio role get 403.
- Shell boot API `abenext_studio.api.shell.get_boot` (GET).
- Studio shell (Vue 3): design tokens, buttons, cards, badges, empty states, skeletons; collapsible
  navigation remembered per browser; breadcrumb; user menu; phone navigation drawer; Overview with live status
  checks; Access & roles; honest "not available yet" and "no access" states for areas still to be built.
- Tests: 25 server tests, 8 shell unit tests, 19 browser checks; fresh-site install, uninstall and reinstall.
- Documentation: architecture v0.3 (D11–D16 approved, corrections C1–C10), design baseline and handoff,
  development tracker, backlog, decisions, setup, testing, deployment and licence register.
