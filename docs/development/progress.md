# Abenext Studio — Master development tracker

> **Start here in every new session.** This file is the single source of truth for where the project stands.
> Update it at the end of every milestone (and when anything below changes).

| | |
|---|---|
| **Last updated** | 29 Nov 2026 |
| **Current phase** | Phase 1 — Core engine + Elevate (isolated development) |
| **Current milestone** | 1.2 Website data model — **Implemented and tested, awaiting your review** |
| **Next milestone** | 1.3 Component and animation registries (starts after 1.2 is approved) |
| **App version** | 0.1.0.dev2 |
| **Branch** | `main` |
| **Environment** | Isolated Frappe v15 dev bench (see `setup.md`). Nothing deployed to abenext.com or any client site |

## Status legend

✅ Implemented and tested · 🟡 Implemented, not fully tested · 🟠 Partially implemented · ⬜ Planned · ⛔ Blocked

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
| Studio Block, Redirect, collection bindings, logo/asset fields | ⬜ | Later milestones (need Studio Asset, components, collections) |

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
| CI workflow (GitHub Actions) | ✅ | Passing on `main` since run #4 (install, server tests, shell tests, build on Node 20) |
| ERPNext-enabled install test | ⬜ | Planned in 1.7 (also needs the vendored GitHub dependency workaround, see Known issues) |

## Architecture corrections (C1–C10)

All recorded in `docs/architecture/phase-0.md` §32. Implementation happens in the milestone that owns the
feature: C1–C2 Phase 3 (wizard), C3 Phase 3, C4 Milestone 1.3, C5 Milestone 1.6, C6 1.6, C7 Phase 3, C8 1.4,
C9 1.4/1.5, C10 1.2 and 1.4.

## Decisions taken during development

See `decisions.md`. New in 1.2: R8–R12 (route registry, starting records, props as content until schemas exist, Desk saves and revisions, destructive tests on test sites only). New in 1.1: R1 (no frappe-ui dependency yet), R2 (System Manager needs an explicit Studio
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

See `known-issues.md`. Summary: K1 (phone drawer focus) fixed in 1.2. Open: the content/design guard treats
all section props as content until component schemas mark design props (1.3); deleting a website removes all its
Studio records (Administrator only, confirmation UX in Phase 2); GitHub tarball downloads blocked in the dev
workspace (workaround documented).

## Blockers

None.

## Next recommended action

1. Review Milestone 1.2 (screenshots and walkthrough in the milestone report).
2. Approve the start of **Milestone 1.3 — Component and animation registries**: component folder format and
   manifests, property schemas with content/design roles (replaces the coarse props guard), variants, style and
   responsive options, animation presets with reduced-motion rules, initial generic components, and the
   unrelated *Juniper Bakery* sample page (C4).
