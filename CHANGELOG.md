# Changelog

All notable changes to Abenext Studio. Dates are in Asia/Karachi time.

## [Unreleased]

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
