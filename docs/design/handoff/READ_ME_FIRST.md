# Abenext Studio — Product Design & Implementation Handoff

**Private design handoff for Abenext and Claude · 28 November 2026**

This package establishes a proposed premium Studio application experience and consolidates the Phase 0 architecture review. It is a design reference, not an installable Frappe app or approval to alter production.

## Start here

1. Extract the entire ZIP.
2. Read `CLAUDE_IMPLEMENTATION_BRIEF.md`. This is the complete message to send to Claude, including the architecture decisions and UI requirements. Ask Claude to review the included screenshots and prototype, then revise the Phase 0 architecture to v0.2.
3. Open `OPEN_STUDIO_DEMO.html` directly in a desktop browser. This is a self-contained, offline interaction prototype; no installation or server is needed.
4. Review the 17 numbered PNGs in `ui-screens/` (1600 × 1000). They show the actual prototype, not stock UI references.
5. Read `docs/UI_UX_SPECIFICATION.md` for design tokens, interaction behaviour and acceptance criteria. `docs/DEMO_WALKTHROUGH.md` explains what works and what is illustrative.
6. `docs/PHASE_0_ARCHITECTURE_V0.1_SOURCE.md` is Claude's original supplied document, unchanged. It contains private infrastructure information; keep this package internal.

## Key product decisions

- A dedicated premium Studio experience launched from Frappe, with an independent section-based engine and optional ERPNext integration.
- A growing library of reusable templates, components and motion presets, with one website per Frappe site initially.
- A guided first-run customer journey, safe drafts, accurate preview, publishing and rollback.
- Preserve the existing abenext.com design, routes, business functions and animations; do not change the live server while developing this product.

## Package scope and limitations

The original Abenext logo and previously generated illustrative industry photographs are reused. Northstar Industries and northstar.example are fictional demo identifiers. Template thumbnails are conceptual; Canvas uses a temporary product-oriented photograph, not approved apparel imagery. The demo uses available font fallbacks if Manrope, Inter or IBM Plex Mono are absent; the production application should use its existing approved licensed font assets. No font files are included.

The prototype uses local in-memory state, not Frappe, authentication, databases, a real domain connection, a remote template library or an ERPNext API. Publication and revision restore are simulations. Its source is in `prototype/`, while the standalone HTML is convenient for review. The prototype is not production code and is not a security audit or evidence of live website migration. The reference UI assumes desktop-first design; production must implement accessible compact and mobile editing modes.
