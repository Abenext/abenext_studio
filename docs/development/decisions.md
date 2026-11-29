# Decisions

Architecture decisions D1–D16 are recorded in `docs/architecture/phase-0.md` §31 (all approved as of
29 Nov 2026). Corrections C1–C10 are in §32. This file records **development decisions** (R-numbers): choices
made while building that stay inside the approved architecture. Major architectural changes still need your
approval and are added to §31, not here.

| # | Date | Decision | Why | Revisit when |
|---|---|---|---|---|
| R1 | 29 Nov 2026 | The `/studio` shell uses Vue 3 + vue-router + our own token-based components. **frappe-ui is not a dependency yet** (refines D5) | The approved design is a distinct product look; frappe-ui would bring its own Tailwind design layer and a larger bundle. Avoids an unnecessary dependency | A specific frappe-ui feature saves significant work (licence and v15 compatibility re-checked first) |
| R2 | 29 Nov 2026 | **System Manager alone does not open Studio.** Access needs an explicit Studio role; the site Administrator gets Studio Administrator on install | Least privilege; clean separation between ERP administration and website work | Customer feedback shows this is confusing |
| R3 | 29 Nov 2026 | Studio roles are **kept** when the app is uninstalled | Frappe convention; reinstalling keeps users' role assignments. Roles have no effect without the app | — |
| R4 | 29 Nov 2026 | The shell is built by Vite into `abenext_studio/public/studio/` (git-ignored) through the app's `package.json` `build` script, which `bench build --app abenext_studio` runs. `www/studio.py` reads the Vite manifest for hashed file names | Standard Frappe app pattern; cache-safe file names | — |
| R5 | 29 Nov 2026 | Development runs on an isolated bench in the Claude development workspace (Ubuntu 24.04), not on any Abenext server | Approved "local first"; no change to production or client servers. Fully reproducible from `setup.md` | A persistent shared dev server or staging is approved |
| R6 | 29 Nov 2026 | Lucide icons via `lucide-vue-next`, imported per icon | Approved icon family; tree-shaken; ISC licence | — |
| R7 | 29 Nov 2026 | Areas not built yet are shown in navigation with an honest "not available yet" state and the planned milestone; areas a role can't use show a "no access" state | Matches the UX rule "show actual system state"; lets reviewers see the full information architecture | Each area is replaced by its real screen as it's built |
| R8 | 29 Nov 2026 | Route uniqueness is kept in a **Studio Route** registry maintained by page saves, backed by a database unique index on (website, route) | Redirects and collection patterns (later) share the same namespace; the index makes duplicates impossible even under concurrent saves | — |
| R9 | 29 Nov 2026 | A new website gets a neutral starting theme, an empty home page and two menus (`engine/scaffold.py`) | The finished product creates websites from templates (Phase 3); until then every website starts valid | Templates replace the scaffold in Phase 3 |
| R10 | 29 Nov 2026 | Until component schemas exist (1.3), all section `props` count as content; `component`, `variant`, `style`, `animation`, `anchor`, `visibility`, `hidden`, order and membership count as design | Keeps the server guard strict where it matters without guessing per-component roles | 1.3 adds per-property `x-role` and the guard uses it |
| R11 | 29 Nov 2026 | Desk saves also increment `draft_rev`; Desk relies on Frappe's own "document was modified" check, Studio APIs on compare-and-swap | One revision counter for every entry point | — |
| R12 | 29 Nov 2026 | Tests that reset the website (`test_data_model.py`) are run on a dedicated test site (`studio-clean.localhost`, CI's `test_site`), never on a site with content to keep | The suite deletes and recreates the site's website | — |
