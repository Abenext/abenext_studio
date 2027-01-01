# Industry templates: final audit (2 January 2027)

| Stage | Count | Evidence |
|---|---|---|
| Design approved | 50 of 50 | Owner, 1 Jan 2027 (R110) |
| Implemented | 50 of 50 | Pull requests #26 to #35 |
| Validated | 50 of 50 | The checks below |
| Approved for production | 0 | Every manifest says `concept`, 0.1.0. The owner decides. |
| Merged into `main` | 0 | |
| Deployed | 0 | |

## Results

| Check | Result |
|---|---|
| Catalog | Numbers 01 to 50 each have exactly one package with the catalog's name |
| Server tests, local | 609 run, OK, 14 skipped |
| Shell tests, local | 76 of 76 |
| GitHub CI | Passed on the head of each of #26 to #35 (609 tests on #35) |
| Industry suite | Every template is valid, draws every page, and installs, is edited and goes live on a test site |
| Every page at 1440, 768 and 390 px | 249 pages: none scrolls sideways; no missing picture or console error |
| Accessibility (axe, WCAG 2.1 A and AA) | 249 pages at 1440 and 390 px: no violation |
| Keyboard | First 14 stops of every page at 1440 px: focus always visible |
| Reduced motion | 249 pages at 768 and 390 px: nothing keeps moving and no heading, text or picture stays hidden |
| Links | 5,997 links: every page link leads to a page of the same template. Only other addresses: example.com |
| Right to left | Salaam, Remedy, Verdict and Outline as Arabic and Urdu, 40 pages at 1440 and 390 px: direction right, nothing cut off. Sample texts stay English |
| Weight | Home page 184 KB (median), 342 KB (largest, Nocturne). All pictures together 4.2 MB |
| Older templates | Elevate, Canvas, Forge and Stitch: 44 screenshots (1440 and 390 px) identical to `main` |
| Existing screens | Start wizard 16/16, editor 35/35, template preview 8/8, shell 19/19, menus and blocks 15/15 (on a website made from Salaam) |
| Release rehearsal | On a test bench all 50 were switched to `production` 1.0.0: industry suite OK, then switched back |
| Pictures and licences | All original drawings from `scripts/template_pictures/`; each package has a LICENCE.md; in the licence register |

The browser audit is `scripts/template_audit.py`. Automated accessibility checks find only part of all problems; no
screen reader was used. Speed was measured as bytes on a local site, not with Lighthouse or on a real server.

## Fixed during the audit

- The moving ticker lost its list for screen readers, in every template that uses it, older ones included.
- `e2e/start_check.py` expected exactly three templates.

## Open points

1. **Library and start wizard have no search or filter.** With 54 templates both are long lists. Worth building before
   the release.
2. **Concepts are visible on customer sites**, greyed out as "can be previewed but not used yet". Merging and deploying
   without releasing shows 50 templates nobody can use.
3. Canvas: the small text in its call-to-action band has a contrast of 4.45 on phones (4.5 needed). Same on `main`.
4. Parts of two older browser checks fail on `main` in the same way: one in `publish_check.py` (34 pass) and
   the public page in `language_check.py`. Stale expectations or setup of the test site; not looked into further.
5. Nobody has tried the templates with real customer content or on a real server yet.
