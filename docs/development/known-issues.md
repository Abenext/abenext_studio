# Known issues and limitations

| # | Since | Area | Issue | Severity | Plan |
|---|---|---|---|---|---|
| K1 | 1.1 | Shell / accessibility | ~~The phone navigation drawer didn't trap focus~~ **Fixed in 1.2** (shared focus trap, browser-tested) | — | — |
| K2 | 1.1 | Dev environment | The development workspace's network blocks `codeload.github.com`, so Frappe's `air-datepicker` dependency (a GitHub tarball) is vendored by `git clone` and referenced with `file:` in the bench's Frappe checkout. This affects **only** the dev bench, never the app | Info | ERPNext installation in 1.7 may need the same workaround. Not needed on normal servers |
| K3 | 1.1 | Install | During a manual `install-app` straight after editing `apps.txt` without clearing the cache, the workspace wasn't imported (stale module cache). Fresh installs and `bench get-app` flows are fine | Low | Covered by the fresh-site install test; documented in `setup.md` |
| K4 | 1.1 | Uninstall | Roles remain after uninstall (decision R3) | Info | — |
| K5 | 1.1 | Website | "Create my website" is disabled: the website data model arrives in 1.2 and creation with the wizard in Phase 3 | Expected | 1.2 / Phase 3 |
| K6 | 1.1 | Repo | ~~The GitHub repository didn't exist~~ **Resolved 29 Nov 2026**: pushed to `Abenext/abenext_studio` | — | — |
| K7 | 1.2 | Data model | Deleting a Studio Website deletes all its pages, menus, themes, routes and revisions (Studio Administrator only; Desk asks for confirmation) | Medium | Phase 2 adds a Studio confirmation that lists what will be deleted |
| K8 | 1.2 | Permissions | The content/design guard treats every section property as content (R10) | Low | 1.3 component schemas mark design properties |
| K9 | 1.2 | Tests | `test_data_model.py` deletes the site's Studio website (R12) | Info | Run on test sites only |
