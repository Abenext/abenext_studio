# Known issues and limitations

| # | Since | Area | Issue | Severity | Plan |
|---|---|---|---|---|---|
| K1 | 1.1 | Shell / accessibility | The phone navigation drawer closes on Escape and on navigation, but doesn't trap focus while open | Low | Add focus trap with the dialog component in 1.2 |
| K2 | 1.1 | Dev environment | The development workspace's network blocks `codeload.github.com`, so Frappe's `air-datepicker` dependency (a GitHub tarball) is vendored by `git clone` and referenced with `file:` in the bench's Frappe checkout. This affects **only** the dev bench, never the app | Info | ERPNext installation in 1.7 may need the same workaround. Not needed on normal servers |
| K3 | 1.1 | Install | During a manual `install-app` straight after editing `apps.txt` without clearing the cache, the workspace wasn't imported (stale module cache). Fresh installs and `bench get-app` flows are fine | Low | Covered by the fresh-site install test; documented in `setup.md` |
| K4 | 1.1 | Uninstall | Roles remain after uninstall (decision R3) | Info | — |
| K5 | 1.1 | Website | "Create my website" is disabled: the website data model arrives in 1.2 and creation with the wizard in Phase 3 | Expected | 1.2 / Phase 3 |
| K6 | 1.1 | Repo | The GitHub repository doesn't exist yet; history is delivered as a git bundle | Blocker for CI | Create `Abenext/abenext_studio` (private) |
