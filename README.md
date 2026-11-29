# Abenext Studio

**Beautiful websites. Connected businesses.**

Abenext Studio is a Frappe application for creating, customising, managing and publishing premium, animated
websites, without ordinary users writing code. ERPNext integration is optional.

> Private, proprietary software of Abenext. Not for redistribution until the commercial licence is finalised.

| | |
|---|---|
| App name | `abenext_studio` |
| Version | 0.1.0.dev2 (Phase 1, Milestone 1.2) |
| Requires | Frappe v15 (ERPNext v15 optional) |
| Studio app | `/studio` (authenticated) |
| Desk workspace | **Abenext Studio** |

## Where to start

| If you want to… | Read |
|---|---|
| Know where the project stands right now | [`docs/development/progress.md`](docs/development/progress.md) (master tracker) |
| Set up a development bench | [`docs/development/setup.md`](docs/development/setup.md) |
| Understand the architecture | [`docs/architecture/phase-0.md`](docs/architecture/phase-0.md) |
| See the approved UI design | [`docs/design/ui-ux.md`](docs/design/ui-ux.md) and [`docs/design/handoff/`](docs/design/handoff/) |
| See what's planned | [`docs/development/roadmap.md`](docs/development/roadmap.md), [`docs/development/phase-1-backlog.md`](docs/development/phase-1-backlog.md) |
| Run the tests | [`docs/development/testing.md`](docs/development/testing.md) |

## Repository layout

```
abenext_studio/            Frappe app (Python package)
  api/                     whitelisted endpoints (shell boot, later pages, publish…)
  permissions.py           Studio roles and capabilities (server-side, D13)
  install.py               role creation and install hooks
  studio_core/             module: workspace and the website data model DocTypes
  engine/                  ids, routing, theme tokens, revisions, content/design guard, scaffold
  www/studio.(html|py)     authenticated entry for the /studio app
  public/                  logo, fonts; public/studio/ is the built shell (git-ignored)
  tests/                   Python unit/integration tests
frontend/                  Studio shell source (Vue 3 + vue-router + Vite)
e2e/                       Playwright browser checks and screenshots
docs/                      architecture, design, development, deployment, licences
```

## Install on a bench

```bash
bench get-app <repository-url> --branch main
bench --site <site> install-app abenext_studio
bench build --app abenext_studio
```

Then open `https://<site>/studio`. The site's Administrator gets the **Studio Administrator** role on install;
assign other Studio roles to users in Desk.
