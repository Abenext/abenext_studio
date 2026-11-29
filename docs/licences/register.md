# Licence register

Every third-party dependency, font and asset shipped with or used to build Abenext Studio (D9). Add an entry
before adding the dependency.

## Runtime (shipped in the app or its built shell)

| Item | Version | Licence | Where | Notes |
|---|---|---|---|---|
| Frappe Framework | v15 | MIT | Required app | Not modified |
| Vue | ^3.5 | MIT | Shell bundle | |
| vue-router | ^4.5 | MIT | Shell bundle | |
| lucide-vue-next (Lucide icons) | ^0.460 | ISC | Shell bundle | Icons imported individually |
| Inter | variable | SIL OFL 1.1 | `public/fonts/inter.woff2` | Licence file included |
| Manrope | variable | SIL OFL 1.1 | `public/fonts/manrope.woff2` | Licence file included |
| IBM Plex Mono | 400, 500 | SIL OFL 1.1 | `public/fonts/` | Licence file included |
| Abenext logo | — | Abenext proprietary | `public/images/abenext-logo.png` | Original approved logo, unmodified |
| Studio app mark | — | Abenext proprietary | `public/images/studio-mark.svg` | Created for the Frappe apps screen; uses brand colours, not the logo |

## Build and test only (not shipped)

| Item | Licence | Use |
|---|---|---|
| Vite, @vitejs/plugin-vue | MIT | Shell build |
| Vitest, @vue/test-utils, jsdom | MIT | Shell unit tests |
| Playwright (Python) | Apache-2.0 | Browser checks |
| flit_core | BSD-3-Clause | Python packaging |

## Design references (in `docs/design/handoff/`, not shipped)

The UI handoff screens, prototype and illustrative industry photographs are internal design references.
Northstar Industries and northstar.example are fictional. The prototype's photographs must not be used in
templates without separate approval.

## Abenext Studio itself

Proprietary, all rights reserved, until the commercial licence is decided (D8). See `license.txt`.
