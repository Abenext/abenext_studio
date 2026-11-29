# Abenext Studio — Master development tracker

> **Start here in every new session.** This file is the single source of truth for where the project stands.
> Update it at the end of every milestone (and when anything below changes).

| | |
|---|---|
| **Last updated** | 29 Nov 2026 |
| **Current phase** | Phase 1 — Core engine + Elevate (isolated development) |
| **Current milestone** | 1.1 Application foundation — **Implemented and tested, awaiting your review** |
| **Next milestone** | 1.2 Website data model (starts after 1.1 is approved) |
| **App version** | 0.1.0.dev1 |
| **Branch** | `main` |
| **Environment** | Isolated Frappe v15 dev bench (see `setup.md`). Nothing deployed to abenext.com or any client site |

## Status legend

✅ Implemented and tested · 🟡 Implemented, not fully tested · 🟠 Partially implemented · ⬜ Planned · ⛔ Blocked

## Milestone 1.1 — Application foundation

| Item | Status | Notes |
|---|---|---|
| Isolated Frappe v15 dev bench (Frappe 15.128.0, Python 3.11, MariaDB 10.11, Redis, Node 22) | ✅ | `setup.md` |
| Independent app `abenext_studio` (Frappe only, ERPNext optional) | ✅ | `required_apps = ["frappe"]` |
| Repository structure and git history | ✅ | Local repo; GitHub push blocked (see Blockers) |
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
| CI workflow | 🟡 | `.github/workflows/ci.yml` written; runs once the repo is on GitHub |
| ERPNext-enabled install test | ⬜ | Planned in 1.7 (also needs the vendored GitHub dependency workaround, see Known issues) |

## Architecture corrections (C1–C10)

All recorded in `docs/architecture/phase-0.md` §32. Implementation happens in the milestone that owns the
feature: C1–C2 Phase 3 (wizard), C3 Phase 3, C4 Milestone 1.3, C5 Milestone 1.6, C6 1.6, C7 Phase 3, C8 1.4,
C9 1.4/1.5, C10 1.2 and 1.4.

## Decisions taken during development

See `decisions.md`. New in 1.1: R1 (no frappe-ui dependency yet), R2 (System Manager needs an explicit Studio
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

See `known-issues.md`. Summary: the phone navigation drawer does not trap focus yet; GitHub tarball
downloads are blocked in the development workspace (workaround documented); roles remain after uninstall by
design.

## Blockers

| Blocker | Impact | What's needed |
|---|---|---|
| Private GitHub repository `Abenext/abenext_studio` doesn't exist yet, and this workspace can't create GitHub repositories | Work is in a local git repo and delivered as a git bundle | Create the empty private repo on GitHub, then either push the bundle (instructions in `setup.md`) or give this workspace push access to it |

## Next recommended action

1. Review Milestone 1.1 (screenshots and walkthrough in the milestone report).
2. Create the private GitHub repository and push the bundle.
3. Approve the start of **Milestone 1.2 — Website data model**: Studio Website, Studio Settings, Studio Theme,
   Studio Page, Studio Page Section, Studio Menu; validation, stable ids, `draft_rev` revision foundation (C10),
   website-level permissions; the shell's Overview and Pages screens wired to real data.
