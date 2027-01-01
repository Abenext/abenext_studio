# Changelog

All notable changes to Abenext Studio. Dates are in Asia/Karachi time.

## [Unreleased]

### Added (industry templates)
- Batch 1 of 10: Verdict (law firms), Dentara (dental clinics), Ledger (accountants), Nocturne (restaurants) and Crumb (cafés and bakeries), with 25 original pictures (R110).
- Batch 2 of 10: Haven (estate agents), Forgeworks (builders), Axis (architects), Stillroom (interior designers) and Rep (gyms).
- Batch 3 of 10: Still (yoga studios), Veloura (salons and spas), Clip (barbers), Cedar (schools) and Skillpath (online academies).
- Batch 4 of 10: Nimble (software companies), Uptime (IT companies), Signal (marketing agencies), Exposure (photographers) and Vow (wedding planners).
- Batch 5 of 10: Roam (travel agencies), Solara (hotels), Motorline (car dealers), Pitlane (garages) and Route (freight companies).
- Batch 6 of 10: Weft (textile makers), Grain (furniture makers), Imprint (printers and packaging), Torque (machinery suppliers) and Daylight (solar installers).
- Batch 7 of 10: Careline (hospitals and clinics), Remedy (pharmacies), Pawcare (vets), Freshspace (cleaning companies) and Fixpoint (plumbers and electricians).
- Batch 8 of 10: Thread (fashion boutiques), Aurelia (jewellers), Basket (grocers), Circuit (electronics shops) and Fieldnote (farms).
- Batch 9 of 10: Common (charities), Salaam (mosques and community centres), Perspective (consulting firms), Match (recruitment agencies) and Coverline (insurance brokers).
- Batch 10 of 10: Sentinel (security companies), Dash (couriers), Sprout (daycares), Tempo (music and art schools) and Outline (freelancers).
- Centred heroes and centred call-to-action bands keep their small heading in the middle.
- The moving ticker stays a list for screen readers.
- Audit of all fifty (`docs/development/industry-templates-audit.md`), release and rollback guide (`docs/deployment/industry-templates-release.md`) and the browser audit `scripts/template_audit.py`.

### Added (one login)
- Customers open the Studio console straight from their Abenext account, with no second password, sign-up form or activation code. The account is made from the purchase the first time (R109).

### Added (deleting test sites)
- Customers screen: **Delete website** and **Delete account** for account websites. The owner types the address to confirm; the server helper deletes the website within a minute. Deleting an account closes it and switches its login off, without a payment email.

### Added (accounts that stop paying)
- Accounts for several websites that stop paying: after the grace period their websites show a paused page, and 30 days later the server helper deletes them with their data and closes the account. Emails before each step; paying brings everything back; **Hold** on the Customers screen stops it. Removed websites are deleted 30 days after removal (R107).

### Added (Abenext Engage)
- Integrations: a card "Chat and phone (Abenext Engage)". Paste the line from Engage, switch it on, publish: Engage's chat and phone buttons appear on every page. Only the exact line from Engage is accepted (R108).

### Changed
- Publishing no longer stops at example content from a template; each example item is listed as a warning (R106).
- The account console has a new design: plan at a glance, websites as cards, a clearer new-website form, and a welcome page for visitors.

### Added (accounts for several websites)
- Software houses and other customers with a plan for several websites sign up once and create their clients' websites in the Studio console (`/studio-account`): new website, Open Studio without a second password, Remove. The plan decides how many websites and how much storage each one has. Off until switched on in Studio Sign-up Settings (`docs/deployment/accounts.md`).
- The server helper keeps spare sites ready, connects customers' own domains with HTTPS and updates every website from a button on the Customers screen, without commands (`docs/deployment/server-helper.md`).

### Added (Stitch and quote forms)
- Enquiry forms can ask your own questions (text, number, date, choice) and let visitors send files, which stay private.
- Stitch, a template for makers of patches, embroidery and uniforms (concept).
- New section "Short promises"; products as wide cards; a hero with one framed picture; text values in the capabilities table.

### Fixed
- Questions beside a heading now line up with the rest of the page.

### Added (customers)
- Customers, only on the sign-up site: every website on the server with its licence, last use and waiting domain, new requests to approve or decline, and the commands for what has to be done.

### Added (own domain)
- Publish & domains: ask for a domain of your own. Studio shows the DNS records, looks every hour and says when it's ready. The server's owner connects it with one command (`docs/deployment/own-domain.md`), without stopping other websites.

### Fixed (sign-up)
- A new customer's address opened a login page instead of their published home page.

### Added (people)
- Access & roles: invite colleagues by email, choose what they may do, and take access away. No need for Desk.

### Added (writing help)
- "Write with AI" for sections, products and other records, and search results: write from notes, improve, shorten or translate. You choose which suggestions go into the draft. Off until a key for Google Gemini or Anthropic Claude is set.

### Added (sign-up)
- Customers can create their own website: they confirm their email, you approve them, they enter an activation code and choose a password. Off until the server's owner sets it up (`docs/deployment/self-service.md`).

### Added (ERPNext products)
- Add ERPNext items to the website as products: name, picture, description and category are filled in, and you can change them.
- Prices from the price list you choose, and "In stock" or "Out of stock", follow ERPNext within a minute, without publishing. Quantities, costs and suppliers are never shown.
- An enquiry sent from a product names it in Enquiries and on the ERPNext Lead.

### Fixed (times)
- "5 minutes ago" was hours wrong when the site and the browser were in different time zones.

### Added (background publishing)
- Websites with more than 60 pages are published in the background, with a progress bar and a Stop button. You can close the screen meanwhile.

### Fixed (large collections)
- Approved entries after the first 2,000 of a collection were left out of a publication without a word. The limit is now 10,000, and Studio says when it's reached.

### Changed (templates)
- Elevate, Canvas and Forge are production templates (1.0.0) and can be used on every site.
- The checks before publishing point out texts, example figures and names that are still the template's. Values left open, such as "Add your size", stop the publication.

### Added (who else is editing)
- The page list, visual editor, content, menus and Branding show who else is editing the same thing; the editor also shows the section.
- When someone else saves, the visual editor shows their version by itself if you have nothing unsaved.

### Added (SVG and own fonts)
- SVG logos, icons and drawings in the media library, sharp at every size. Studio redraws each file without scripts or outside links.
- Your own fonts in Branding: WOFF2, WOFF, TTF or OTF, sent from the website itself. They also appear in the start wizard.

### Added (Arabic and Urdu)
- Websites in Arabic or Urdu: pages run from right to left, and form labels, messages, the cookie banner and "Page not found" are translated. Choose the language in Settings or in the start wizard.
- Seven fonts with Arabic letters, including Noto Nastaliq Urdu. If the brand's font has no Arabic letters, a matching one is added for them.
- Arabic and Urdu page titles suggest addresses in Latin letters.

### Fixed (tables)
- Values such as "+18,400" keep their sign on the correct side in right-to-left pages.

### Added (Forge)
- Forge, a technical template for manufacturers and engineering companies (concept).
- Sections: hero on drawing paper, capabilities table, close-up with numbered points, picture rows.
- The start wizard replaces a template's sample limits, such as sizes and tolerances, with "Add your size".

### Added (Canvas)
- Canvas, a bold template for print shops, makers and small brands (concept), with products and a page for each product.
- Products collection: category, price text, pictures, choices. "Ask for a quote" puts the product's name in the enquiry.
- Sections: hero with a picture collage, moving word band, products with categories, product page, picture gallery.
- The template library and the start wizard show a picture of each template; the wizard asks for the template first.

### Fixed (footer)
- Long email addresses in the footer wrap instead of widening the page on small laptops.

### Added (start wizard)
- Create a website in five steps: business details, template, logo and colour, parts, review. A live preview shows the
  result all along, answers are kept when the wizard is closed, and the outcome is a draft (R85). With ERPNext, the
  details can be copied from a company.

### Changed (Elevate 0.3.0)
- The contact page has the enquiry form. The template names its optional parts.

### Fixed (keyboard)
- Buttons that open another Studio screen are real links again: reachable with the keyboard and openable in a new tab.

### Added (cookie banner)
- Websites with Google Analytics ask visitors first. Nothing loads from Google until a visitor accepts, and everyone can
  change their choice at the end of every page. Text and privacy page are set under Website analytics (R84). Websites
  already published with Google Analytics need publishing again.

### Added (client review)
- Client review: send a private link to the draft website. Clients look through it without a login, comment on each page
  and approve it. The team answers, marks comments done and sees what changed since an approval (R83).

### Fixed (header, enquiries)
- Mega menu header 1.1.2: a full menu no longer runs off the screen between 1024 and 1110 pixels wide.
- Messages with < or > show as they were typed.

### Added (enquiries)
- Enquiries screen: read, search, reply, set a status, add notes, sort out spam, delete and export. The menu shows how
  many are new, and the Overview shows numbers (R82).

### Changed (enquiries)
- The Analytics Viewer role no longer reads visitors' messages, only numbers (R82).

### Added (revision history, settings, integrations)
- Revision history: versions of pages, header and footer, menus, design, business details and content. Compare with the
  draft in plain words, preview a page version and put one back. Publications are there too (R78).
- Settings: business and contact details, social links, domain, title ending; limits for administrators (R81).
- Integrations: who gets enquiries by email, with a test; ERPNext Leads on or off, and adding enquiries that were missed;
  analytics (R80).

### Fixed (versions)
- The end of an editing session, the first edit of a draft and every publication now keep a version (R79).
- An enquiry that couldn't be added to ERPNext completely no longer leaves half a Lead.

### Added (branding)
- Branding screen: logo, logo for dark headers, browser icon, colours, fonts, text size, corners and spacing, with a
  live preview of the home page (R76, R77).
- A readable palette from one or two colours, contrast checks in plain words and a one-click fix.

### Fixed (fonts)
- Published websites now deliver their fonts. Before, visitors without the font installed saw a standard one (R75).
  Publish existing websites again to include them.

### Added (shared header and footer, menus)
- One header and one footer for the whole website, edited from any page. A page can still have its own (R73).
- Menus screen: add, reorder and nest items; link to pages, sections of a page or web addresses; icons, descriptions
  and badges.
- `/about` and `/contact` can be Studio pages (R74). Elevate 0.2.2 uses `/contact`.

### Added (visual editor)
- Edit a page on the page itself: click text or a picture to open its setting and see the change while typing (R70).
- Add, reorder (drag or Alt + arrows), duplicate, hide and delete sections; undo and redo.
- Content, Layout, Style and Motion settings for every component, with pickers for images (including upload), links,
  icons and collections. Content Editors see content settings only.
- True desktop, tablet and phone previews. On phones, text and images can be edited.
- Automatic saving, with problems shown next to the field. Edits survive a lost connection or a closed tab, and two
  people can't overwrite each other (R71, R72).

### Added (template preview)
- Preview a template's real pages, links and animations at desktop, tablet and phone size before creating a website
  from it (R69).

### Fixed (templates)
- Elevate 0.2.1: the Projects page has a main heading (`h1`). A test now checks every template page for exactly one.
- Page header: the small heading lines up with the main heading in themes without a dash.

### Fixed (menus)
- Menu links to a section of a page (`/#services`) lost the section when a menu was saved or a template installed, so
  they opened the top of the page. Save such links again on existing websites. Publishing warns when the section doesn't
  exist.

### Added (release kit)
- `abenext_studio.upgrade.run`: updates a site for a new Studio version without `bench migrate`; and
  `abenext_studio.upgrade.readiness`: what's still missing before visitors arrive (R68).
- Guides: updating, a separate bench for client websites, client launch checklist.

### Fixed
- **Backups were incomplete.** `bench backup --with-files` never contained published pages and picture sizes. They now
  live in `private/files/studio` (R67). Update, then make a new backup.
- The deployment guide's nginx caching rule gave 404 for every style and script.

### Added (licensing)
- Studio licence through the shared licensing API v2: activation code, six-hourly refresh, seven days offline, grace
  period with reminders, and view-only afterwards. Published websites and enquiry forms are never affected (R44, R66).
- Licence page and banner. **A site without a licence is view-only**: activate it after updating.

### Added (Milestone 1.8, part c)
- Case study pages carry CreativeWork structured data, built only from what the page shows; the client isn't named (R65).

### Added (Milestone 1.8, part b)
- Redirects (Studio Redirect): permanent or temporary, to an address on the site or another website; published, checked
  and rolled back with the website. Managed on the Pages screen, which offers a redirect when a live page moves or is
  deleted (R63).
- Editable robots.txt for Studio Administrators on the Publish screen, with line-by-line checks and warnings about what
  it hides (R64).

### Fixed
- Pages whose address only starts like a system address (`/apparel`, `/apply`, `/studios`) were accepted but never
  served; the standard robots.txt also hid them from search engines.

### Added (Milestone 1.6, part c)
- `form.enquiry` (1.0.0): enquiry form (split or centred) with optional company, phone and interest list; sends
  without JavaScript too; thank-you and error messages that screen readers announce.
- Studio Enquiry DocType and `api.forms.submit_enquiry`: honeypot, field checks, 10 messages per hour per address,
  ERPNext Lead created or reused by email, notification to the website's contact email; not affected by licence state.
- Component manifest key `capabilities` (`forms`) and the engine form helper `runtime/forms.js` (R45).
- `collection.case-study-explorer` (1.0.0): projects as accessible tabs beside or above the chosen project's cover,
  challenge, numbered steps with kinds, results and pictures; without JavaScript every project is shown in turn.
- Site data packages (`"kind": "site"`), package pictures from `media/`, installation from a folder (R49).
- `collection.detail` 1.1.0 shows list fields (steps, pictures); `showcase.app-demo-tabs` 1.1.0 allows 8 tabs;
  `collection.case-study-explorer` 1.1.0 shows short names, sectors and a site's own names for kinds of step.
- Case Study: Short name and Sector fields. Menus: links to paths on the same site. 12 more icons.
- Fix: installing standard collections no longer fails when the website that created them was deleted.
- Templates screen: template library, review dialog with compatibility, where each page will go and colours,
  "Use this template" for administrators, template history.
- Template installation moves pages off addresses already used on the site (R48; closes K31).
- `collection.cards` 1.1.0: photo variant (wide picture or icon on a gradient, icon badge, hover bar and arrow).
- Collection field types Icon and List (R47); the Case Study type gains icon, steps and gallery; the Content screen
  edits lists (add, remove, reorder, pictures from the media library).
- Website analytics setting (None by default, Plausible or Google Analytics 4) on the Publish screen, for Studio
  Administrators; applied with the next publication; Overview shows the provider and a link to its reports (R46).

### Added (Milestone 1.6, part a)
- Declarative template packages with validation, a compatibility report and "Create website from package"
  (transactional, idempotent, undone on failure); Studio Template Installation; templates API.
- Elevate 0.1.0 (concept) with neutral sample content.
- Components `nav.header-mega`, `nav.footer-columns`, `timeline.progress`, `content.split-list`; menu icons and badges;
  26 more icons.

### Added (Milestone 1.6, part b)
- `hero.product-stage` (1.0.0): headline with rotating words, buttons, an illustrated product window with tabbed scenes
  (rows, score, message or chat layouts), floating notes, key figures that count up, and a decorative drawn line.
- `features.service-grid` (1.0.0): a highlighted service with a connection diagram and points, beside service cards
  written in the section or read from a collection (with "leave out the first records").
- `showcase.app-demo-tabs` (1.0.0): accessible tabs, each with text, points, a link and a product window that plays a
  scripted demo; upcoming items marked and never animated.
- Presets `path-draw`, `scene-cycle` and `demo-sequence` (1.0.0); shared product window styles; 11 more icons.
- Elevate 0.2.0 uses the new sections and adds a "Product" menu item.

### Changed
- Media thumbnails show the whole image; collection counts show total, approved, draft and archived.

## [0.1.0.dev5] — 1 Dec 2026 — Milestone 1.5: Content and media management

### Added
- Media library: Studio Asset with a private original and private WebP sizes (480/960/1600/2400, never upscaled);
  type checked by content, decompression-bomb guard, EXIF orientation applied and metadata removed; alt text,
  caption, credit, licence, illustrative and export flags, focus point; upload limit and storage quota settings.
- Draft images only through `/studio-preview/media/<asset>` for signed-in Studio users. Publishing copies the sizes a
  page uses to `/files/studio/a/<sha256>.webp` with srcset and alt text.
- Replace, archive, restore and delete with reference tracking (pages, records, retained publications).
- Collections: Studio Content Type generating safe custom DocTypes (allowlisted fields, standard fields, Studio roles,
  additive changes only, administrator only); standard Services, Industries and Case studies.
- Records with slug, Draft/Approved/Archived, order and sample flag; sanitised rich text; compare-and-swap saves.
- Components `collection.cards` (1.0.0) and `collection.detail` (1.0.0); collection detail pages published once per
  approved record (`/services/{slug}`); pre-publish checks for images, sample records and detail routes.
- Shell: Media library and Content screens. Desk workspace links.

### Fixed
- The public HTML cache key includes the publication's name (R37).

## [0.1.0.dev4] — 29 Nov 2026 — Milestone 1.4: Rendering and publishing foundation

### Added
- Publishing: a publish lease, a fencing token, one consistent capture of the drafts, pre-publish checks, every route
  pre-rendered into an immutable private artifact with checksums, content-addressed public CSS/JS and images, and a
  compare-and-swap switch of the live publication. A failure at any step leaves the live website unchanged.
- Public runtime serving only the live publication's routes, with ETags, a strict CSP, checksum verification and a
  maintenance page instead of anything unverified. "Serve the published website" setting (off / pages / pages and home).
- Rollback to an earlier publication after an integrity check (byte-identical, even after component upgrades);
  keep (pin) publications; daily retention clean-up of old publications and unreferenced files.
- Signed, expiring, user-bound preview links for drafts and for earlier publications; expired-link page.
- Route conflicts with published Web Pages and Web Forms are refused when saving and when publishing.
- Restore a saved page version to the draft.
- DocTypes: Studio Publication, Studio Publication Asset, Studio Publish Log; website publishing fields.
- Shell: Publish screen; signed "Preview draft" links and "Restore" on page versions.
- `e2e/seed_users.py` takes `--base` and `--password` and updates existing users in place.

### Changed
- Text component 1.1.0 can provide a page's main heading.
- Uploaded SVG images are refused (SVG only from app folders).

## [0.1.0.dev3] — 29 Nov 2026 — Milestone 1.3: Component and animation registries

### Added
- Component registry: component folders (`component.json`, `template.html`, `style.css`, optional
  `behaviour.js`, `preview.webp`) from the engine and from apps that declare `studio_components`. Strict manifest
  validation with clear reasons, SemVer and engine ranges, one implementation per major version, dependency checks.
- Property schemas (a strict JSON Schema subset) with `x-role` content/design on every property, editor hints,
  built-in link, image, icon and rich-text types; variants, token-only style options and phone settings.
- Animation registry and runtime: presets `reveal`, `hover-lift`, `counter`, `rotator`, `marquee`; content visible
  without JavaScript, reveal before entering view, final states for reduced motion, pause control for loops.
- Nine generic components: site header, hero, feature grid, card list, key numbers, call to action, text, image,
  site footer.
- Shared renderer (sandboxed templates, sanitised rich text, theme tokens as CSS variables, only the CSS/JS a page
  uses) and protected draft previews at `/studio-preview/` (signed-in Studio users only, no-store, noindex, strict
  CSP with a per-response nonce).
- Field-level content/design permissions for section properties (replaces the 1.2 rule that all props are content).
- Section validation on save: schemas, variants, styles, animation options, phone settings, links to pages of the
  same website; rich text sanitised on save and again on render; unavailable components kept but frozen.
- APIs: `list_components`, `get_component_schema`, `list_presets`, `add_section`, `validate_section`.
- Juniper Bakery sample website (fictional, C4) and an identifier-leak test.
- Shell: Motion screen with live previews from the real runtime; page sections list, "Preview draft" and an
  "Add a section" component library on the Pages screen.
- Contrast check also covers the brand colour on light surfaces and the subtle text colour.

### Changed
- Switching a section to another component starts from that component's defaults.

## [0.1.0.dev2] — 29 Nov 2026 — Milestone 1.2: Website data model

### Added
- DocTypes: Studio Website, Studio Settings, Studio Theme, Studio Theme Font, Studio Page, Studio Page Section,
  Studio Menu, Studio Menu Item, Studio Route, Studio Revision, Studio Social Link, with permissions for the six
  Studio roles.
- One website per site with an idempotent creation key, and a starting theme, home page and menus.
- Compare-and-swap saving: every save sends the revision it started from; stale saves get HTTP 409 with the current
  server state. Revisions (created, manual, checkpoints) with pruning.
- Stable section and menu item ids; route rules, reserved routes discovered from installed apps, and a route
  registry with a database unique index.
- Theme token validation (complete set, strict values) and a WCAG contrast report.
- Server-side content/design guard: Content Editors can change words and search settings but not routes, status,
  structure, layout, style or motion, from Desk or the API.
- Studio API: overview, website, pages, theme and menus.
- Shell: Overview with the real website and launch checklist; Pages list with New page, page settings drawer,
  conflict handling (reload latest / copy my changes), saved versions and delete.

### Fixed
- Phone navigation drawer now keeps keyboard focus inside it (K1). Dialogs close on Escape even after the focused
  element disappears.

## [0.1.0.dev1] — 29 Nov 2026 — Milestone 1.1: Application foundation

### Added
- Independent Frappe app `abenext_studio` (Frappe v15 required; ERPNext optional).
- Studio roles: Studio Administrator, Website Designer, Content Editor, Website Publisher, Media Manager,
  Analytics Viewer, created on install and by patch; the site Administrator gets Studio Administrator.
- Server-side capability model (`permissions.py`).
- Desk workspace **Abenext Studio** with Open Studio.
- Authenticated `/studio` app: guests are redirected to login; users without a Studio role get 403.
- Shell boot API `abenext_studio.api.shell.get_boot` (GET).
- Studio shell (Vue 3): design tokens, buttons, cards, badges, empty states, skeletons; collapsible
  navigation remembered per browser; breadcrumb; user menu; phone navigation drawer; Overview with live status
  checks; Access & roles; honest "not available yet" and "no access" states for areas still to be built.
- Tests: 25 server tests, 8 shell unit tests, 19 browser checks; fresh-site install, uninstall and reinstall.
- Documentation: architecture v0.3 (D11–D16 approved, corrections C1–C10), design baseline and handoff,
  development tracker, backlog, decisions, setup, testing, deployment and licence register.
