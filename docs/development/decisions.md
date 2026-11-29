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
