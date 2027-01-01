# Testing

Every milestone ends with automated tests plus browser checks. A feature isn't complete because its code
exists; it's complete when these pass on a **fresh** site as well as the development site.

## Layers

| Layer | Tool | Location | Command |
|---|---|---|---|
| Server unit/integration | Frappe test runner (unittest) | `abenext_studio/tests/` | `bench --site <site> run-tests --app abenext_studio` |
| Shell unit | Vitest + jsdom | `frontend/tests/` | `cd frontend && yarn test` |
| Browser (permissions, layout, keyboard, motion, publishing, media, collections, screenshots) | Playwright (Python) | `e2e/shell_check.py`, `e2e/pages_check.py`, `e2e/components_check.py`, `e2e/publish_check.py`, `e2e/content_media_check.py` | see below |
| Clean install | bench | — | see "Fresh-site check" |
| CI | GitHub Actions | `.github/workflows/ci.yml` | runs on every push to `main` and on pull requests |

## Browser checks

```bash
python3 e2e/seed_users.py
python3 e2e/shell_check.py --base http://studio.localhost:8000 --out e2e/output
python3 e2e/pages_check.py --base http://studio.localhost:8000 --out e2e/output   # needs a Studio website
# 1.3 checks need the Juniper Bakery sample on the site:
bench --site studio.localhost execute abenext_studio.samples.loader.install
python3 e2e/components_check.py --base http://studio.localhost:8000 --out e2e/output
python3 e2e/publish_check.py --base http://studio.localhost:8000 --out e2e/output   # publishes and switches the site to serve /
python3 e2e/content_media_check.py --base http://studio.localhost:8000 --out e2e/output   # uploads images, adds services, publishes
python3 e2e/forms_check.py --base http://studio.localhost:8000 --out e2e/output   # publishes /talk-to-us and sends the enquiry form
python3 e2e/branding_check.py --base http://studio.localhost:8000 --out e2e/output   # needs a published website; puts the old theme back
python3 e2e/menus_blocks_check.py --base http://studio.localhost:8000 --out e2e/output   # changes the header and menu, then puts them back
python3 e2e/editor_check.py --base http://studio.localhost:8000 --out e2e/output   # creates a page and deletes it again
python3 e2e/template_preview_check.py --base http://studio.localhost:8000 --out e2e/output   # changes nothing
python3 e2e/redirects_check.py --base http://studio.localhost:8000 --password '<admin password>' --out e2e/output   # adds, publishes and removes /e2e-… pages and redirects
```

After changing a component, regenerate its library thumbnail and commit it:

```bash
python3 e2e/make_component_previews.py --base http://studio.localhost:8000
```

`abenext_studio/tests/test_data_model.py`, `test_components.py` and `test_publishing.py` delete and recreate the site's Studio website: run the server tests on a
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
| 29 Nov 2026 | 1.3 | 79/79 pass (test site and brand-new site) | 13/13 pass | 36/36 (1.3) + 15/15 (1.2) + 19/19 (1.1) | new site ✓ (install, registry loads 9 components + 5 presets, 79/79) |
| 29 Nov 2026 | 1.4 | 98/98 pass (test site and brand-new site) | 13/13 pass | 35/35 (1.4) + 37/37 (1.3) + 15/15 (1.2) + 19/19 (1.1) | new site ✓ (install, 14 DocTypes, publish, 98/98) |
| 1 Dec 2026 | 1.5 | 117/117 pass (test site and brand-new site) | 13/13 pass | 34/34 (1.5) + 35/35 (1.4) + 37/37 (1.3) + 15/15 (1.2) + 19/19 (1.1) | install ✓, 117/117, uninstall removes every Studio DocType incl. generated collections ✓, reinstall ✓ |
| 22 Dec 2026 | 1.8b | 197/197 pass (test site and brand-new site; local, not CI) | 14/14 pass | 23/23 (redirects and robots.txt) + 15/15 (1.2) | install ✓, 197/197, uninstall ✓ |
| 22 Dec 2026 | 1.8c | 203/203 pass (test site; local, not CI) | 14/14 (unchanged) | visual regression 0 of 30 changed on repeat runs (the home page at 1440 px is intermittent, K42); 11 of 11 demo case studies checked | — |
| 22 Dec 2026 | licensing | 229/229 pass (test site; local, not CI) | 18/18 pass | 13/13 (`e2e/licence_check.py`, against abenext_server running locally) | install and uninstall without a licence ✓ |
| 22 Dec 2026 | release kit | 211/211 pass (test site; local, not CI) | 14/14 | update rehearsed from the 1 Dec version; nginx + gunicorn: pages, redirects, sitemap, robots.txt, caching; backup restored on a second site ✓ | — |
| 23 Dec 2026 | 1.8d | 219/219 pass (test site; local, not CI) | 16/16 | 8/8 (`e2e/template_preview_check.py`); visual regression 0 of 30 changed (home page at 1440 px differs on some runs, K42) | — |
| 23 Dec 2026 | 2.1 visual editor | 229/229 pass (test site; local, not CI) | 28/28 | 35/35 (`e2e/editor_check.py`), template preview 8/8; visual regression 0 of 30 changed (K42 on some runs) | — |
| 23 Dec 2026 | 2.2 shared header and footer, menus | 240/240 pass (test site; local, not CI) | 32/32 | 15/15 (`e2e/menus_blocks_check.py`), editor 35/35; visual regression 0 of 30 changed | — |
| 23 Dec 2026 | 2.3 branding | 254/254 pass (test site; local, not CI) | 36/36 | 14/14 (`e2e/branding_check.py`), editor 35/35, menus 15/15, template preview 8/8; reference screenshots renewed because pages now show their real fonts, then 0 of 30 changed | — |
| 23 Dec 2026 | 2.4 history, settings, integrations | 275/275 pass (test site; local, not CI) | 40/40 | 26/26 (`e2e/settings_history_check.py`), editor 35/35, menus 15/15, branding 14/14, template preview 8/8, shell 19/19; Leads tried on ERPNext v15 and rolled back; visual regression 0 of 30 changed | — |
| 23 Dec 2026 | 2.5 enquiries | 284/284 pass (test site; local, not CI) | 42/42 | 15/15 (`e2e/enquiries_check.py`), settings and history 26/26, shell 19/19, editor 35/35 | — |
| 23 Dec 2026 | 2.6 client review | 297/297 pass (test site; local, not CI) | 45/45 | 15/15 (`e2e/reviews_check.py`), enquiries 15/15, settings and history 26/26, shell 19/19, editor 35/35 | — |
| 23 Dec 2026 | 2.7 cookie consent | 302/302 pass (test site; local, not CI) | 45/45 | 17/17 (`e2e/consent_check.py`, Google's script pretended), settings and history 26/26, client review 15/15, shell 19/19, editor 35/35 | 0 of 30 differ |
| 23 Dec 2026 | 2.8 start wizard | 314/314 pass (test site; local) | 49/49 | 15/15 (`e2e/start_check.py`, on the empty test site), template preview 8/8, settings and history 26/26, client review 15/15, shell 19/19, editor 35/35, cookie banner 17/17 | 0 of 30 differ on the second run (home page timing, K42) |
| 23 Dec 2026 | 2.9 Canvas | 351/351 pass (test site; local) | 53/53 | Canvas 14/14 (`e2e/canvas_check.py`), start wizard 16/16, template preview 8/8, editor 35/35, shell 19/19, menus and blocks 15/15 | 0 of 30 differ |
| 23 Dec 2026 | 2.10 Forge | 357/357 pass (test site; local) | 53/53 | Forge 11/11 (`e2e/forge_check.py`), Canvas 14/14, start wizard 16/16, template preview 8/8, editor 35/35, shell 19/19 | 0 of 30 differ |
| 23 Dec 2026 | 2.11 Arabic and Urdu | 372/372 pass (test site; local) | 53/53 | Language 15/15 (`e2e/language_check.py`), editor 35/35, settings and history 26/26, shell 19/19, consent 17/17, start wizard 16/16, reviews 15/15, enquiries 15/15, menus 15/15, branding 14/14, Canvas 14/14, Forge 11/11, template preview 8/8. Every template photographed in Arabic and Urdu at 1440 and 390 px. English demo unchanged: 0 of 30 (home at 1440 px flickers, K42) |
| 24 Dec 2026 | 2.12 SVG and own fonts | 392/392 pass (test site; local) | 54/54 | Own files 19/19 (`e2e/own_files_check.py`, needs `fonttools[woff]`), editor 35/35, settings and history 26/26, start wizard 16/16, language 15/15, reviews 15/15, branding 14/14. Demo unchanged: 0 of 30 (K42 on some runs) |
| 24 Dec 2026 | 2.13 Who else is editing | 402/402 pass (test site; local) | 60/60 | Two people at once 16/16, three runs (`e2e/presence_check.py`), editor 35/35, settings and history 26/26, shell 19/19, own files 19/19, menus 15/15, branding 14/14 |
| 24 Dec 2026 | Production templates | 407/407 pass (test site; local) | 60/60 | Start wizard 16/16, template preview 8/8; all three templates published with developer mode off (`test_leftovers.py`) |
| 24 Dec 2026 | 2.14 Background publishing | 419/419 pass (test site; local) | 63/63 | 9/9 with a real worker on a website of 1,511 pages (`e2e/background_publish_check.py`), which took about 40 to 50 seconds |
| 24 Dec 2026 | 3.1 ERPNext products | 446/446 pass on two sites: without ERPNext (14 skipped) and with ERPNext 15.129 (1 skipped); local | 68/68 | 16/16 with a real ERPNext (`e2e/seed_erp_products.py`, then `e2e/erp_products_check.py`), editor 35/35, settings and history 26/26, enquiries 15/15, reviews 15/15, language 15/15, shell 19/19, start wizard 16/16, Canvas 14/14, Forge 11/11. Demo unchanged: 0 of 30 |
| 24 Dec 2026 | 3.2 Sign-up | 474/474 pass (test site, 14 skipped; local); the 28 new ones on the ERPNext site too | 68/68 | 19/19 (`e2e/signup_check.py`), once with the development server and once over nginx, HTTPS and gunicorn, with a local licensing server and a stand-in mail server; shell 19/19, editor 35/35, start wizard 16/16 |
| 24 Dec 2026 | 3.3 Writing help | 491/491 pass (test site, 14 skipped; local); the 17 new ones on the ERPNext site too | 72/72 | 18/18 (`e2e/serve_fake_ai.py`, then `e2e/ai_check.py`) with a stand-in for the AI service; shell 19/19, editor 35/35, settings and history 26/26. Demo unchanged: 0 of 30 |
| 24 Dec 2026 | 3.4 People | 504/504 pass (test site, 14 skipped; local); the 13 new ones on the ERPNext site too | 72/72 | 13/13 twice (`e2e/people_check.py`): with a stand-in mail server and on a site that can't send email; shell 19/19, editor 35/35 |
| 24 Dec 2026 | 3.5 Own domain | 517/517 pass (test site, 14 skipped; local) | 72/72 | 9/9 five times in a row (`e2e/own_domain_check.py`) with real nginx, bench and certbot; renewing, adding www and disconnecting by hand; shell 19/19, editor 35/35 |
| 24 Dec 2026 | 3.6 Customers | 529/529 pass (test site, 14 skipped; local) | 75/75 | 14/14 (`e2e/seed_customers.py`, then `e2e/customers_check.py`) on a sign-up site with 8 real sites beside it; shell 19/19, editor 35/35 |
| 26 Dec 2026 | 4.1 Quote form and Stitch | 542 (test site, 14 skipped; local) | 75/75 | 20/20 (`e2e/seed_stitch.py`, then `e2e/stitch_check.py`) with a published website, with and without JavaScript |
| 1 Jan 2027 | Industry templates, batch 1 | 608/608 pass (test site, 14 skipped; local) | 76/76 | All 24 pages of the five templates opened at 1440 and 390 px: no sideways scrolling, missing pictures or console errors (by hand-run script, not in `e2e/`) |
| 2 Jan 2027 | Industry templates, final audit | 609/609 pass (test site, 14 skipped; local) | 76/76 | 249 pages at three widths with `scripts/template_audit.py`; start wizard 16/16, editor 35/35, template preview 8/8, shell 19/19, menus and blocks 15/15; 0 of 44 older template screenshots differ. Details: `industry-templates-audit.md` |
