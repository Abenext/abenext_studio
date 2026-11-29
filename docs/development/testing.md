# Testing

Every milestone ends with automated tests plus browser checks. A feature isn't complete because its code
exists; it's complete when these pass on a **fresh** site as well as the development site.

## Layers

| Layer | Tool | Location | Command |
|---|---|---|---|
| Server unit/integration | Frappe test runner (unittest) | `abenext_studio/tests/` | `bench --site <site> run-tests --app abenext_studio` |
| Shell unit | Vitest + jsdom | `frontend/tests/` | `cd frontend && yarn test` |
| Browser (permissions, layout, keyboard, screenshots) | Playwright (Python) | `e2e/shell_check.py`, `e2e/pages_check.py` | see below |
| Clean install | bench | — | see "Fresh-site check" |
| CI | GitHub Actions | `.github/workflows/ci.yml` | runs on every push to `main` and on pull requests |

## Browser checks

```bash
python3 e2e/seed_users.py
python3 e2e/shell_check.py --base http://studio.localhost:8000 --out e2e/output
python3 e2e/pages_check.py --base http://studio.localhost:8000 --out e2e/output   # needs a Studio website
```

`abenext_studio/tests/test_data_model.py` deletes and recreates the site's Studio website: run the server tests on a
test site (R12).

Screenshots are written to `e2e/output/` (git-ignored).

## Fresh-site check

```bash
bench new-site studio-clean.localhost --install-app abenext_studio --admin-password <pw> --mariadb-root-password <pw>
bench --site studio-clean.localhost set-config allow_tests true
bench --site studio-clean.localhost run-tests --app abenext_studio
bench --site studio-clean.localhost uninstall-app abenext_studio --yes --no-backup
bench --site studio-clean.localhost install-app abenext_studio
bench --site studio-clean.localhost run-tests --app abenext_studio
```

## Results log

| Date | Milestone | Server | Shell unit | Browser | Fresh site |
|---|---|---|---|---|---|
| 29 Nov 2026 | 1.1 | 25/25 pass (dev site and fresh site) | 8/8 pass | 19/19 pass | install ✓, uninstall ✓, reinstall ✓ + 25/25 |
| 29 Nov 2026 | 1.1 (CI) | GitHub Actions run #4 green: install, server tests, shell tests, build (Node 20) | | | |
| 29 Nov 2026 | 1.2 | 57/57 pass (test site and brand-new site) | 12/12 pass | 15/15 (1.2) + 19/19 (1.1) | install ✓ (11 DocTypes, route index) + 57/57 |
