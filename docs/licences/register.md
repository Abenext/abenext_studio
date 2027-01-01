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
| Lucide icons (subset) | 0.460 | ISC | `abenext_studio/engine/icons.json` | 63 icons for server-rendered pages, extracted by `scripts/extract_icons.py`; source and licence noted in the file |
| bleach | 6.x (Frappe dependency) | Apache-2.0 | Rich-text sanitiser | Already required by Frappe; no new dependency |
| Jinja2, MarkupSafe | Frappe dependencies | BSD-3-Clause | Sandboxed component templates | Already required by Frappe |
| Placeholder images | — | Abenext proprietary (own work) | `public/images/placeholders/` | Neutral SVGs drawn for component defaults |
| Juniper Bakery illustrations | — | Abenext proprietary (own work) | `public/images/samples/juniper/` | Original SVGs for the fictional sample website; no stock imagery |
| Pictures in the templates Verdict, Dentara, Ledger, Nocturne and Crumb | — | Abenext proprietary (own work) | `packages/<id>/media/` | 25 original drawings made by `scripts/template_pictures/batch_1.py`; no stock photos, no pictures from ChatGPT. `preview.webp` is a screenshot of our own template |
| Component thumbnails | — | Abenext proprietary (own work) | `components/*/preview.webp` | Screenshots of our own components, made by `e2e/make_component_previews.py` |
| Inter | variable | SIL OFL 1.1 | `public/fonts/inter.woff2` | Licence file included |
| Manrope | variable | SIL OFL 1.1 | `public/fonts/manrope.woff2` | Licence file included |
| IBM Plex Mono | 400, 500 | SIL OFL 1.1 | `public/fonts/` | Licence file included |
| Website font library: Inter, Manrope, Plus Jakarta Sans, DM Sans, Outfit, Sora, Poppins, Montserrat, Work Sans, Nunito Sans, Source Sans 3, Space Grotesk, Rubik, Lora, Playfair Display, Fraunces, Source Serif 4, IBM Plex Mono, JetBrains Mono, Cairo, Tajawal, IBM Plex Sans Arabic, Noto Sans Arabic, Noto Kufi Arabic, Noto Naskh Arabic, Noto Nastaliq Urdu | Fontsource 5.3 | SIL OFL 1.1 | `public/fonts/site/` | One licence file per family included; built by `scripts/update_fonts.py` |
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
