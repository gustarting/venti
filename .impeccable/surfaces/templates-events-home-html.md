---
version: 1
slug: "templates-events-home-html"
primary_target: "templates/events/home.html"
related_targets: ["static/app.css","static/app.js","templates/base.html"]
---

# Agenda Venti
Mode: Operate. Scope: home, shared navigation, controls, cards, account and source surfaces.
Audience: primarily developers finding real upcoming technology events in Peru.
Owner delegated palette/style decisions and explicitly requested half-height navigation and event entrances in threes. Preserve real events, compact introduction, search and registration links. As requested on 2026-11-06, public accounts and presence are paused; bookmarks are browser-local, and the community directory is local-only. Code-led implementation, with a static public export for Cloudflare Pages.

## Direction contract
THESIS: A compact conference programme: the search makes the next choice clear, and the event posters carry the variety. No oversized marketing introduction.
OWN-WORLD: Plum-black ink, warm white, soft citron for primary actions, muted lavender for secondary controls, mint for confirmed/free status. Sora headings and Source Sans 3 reading text, self-hosted. Filled, outlined and quiet controls share shape and interaction states.
STORY: Read the short invitation, search, compare artwork and dates, open the organizer's registration or save an event.
FIRST VIEWPORT: Desktop navigation 30 px plus border, mobile bar 48 px with disclosed navigation; compact hero, full-width labeled search, chronological three-column event grid with the first three images fully visible at 1366 × 768. Mobile keeps one column.
FORM: Conference programme, candidate 5; seed:947e1a6d46a7bd97. Catalogue unavailable after retry. Grounded alternatives considered: technical journal, community festival, cultural cinema programme, campus wayfinding, conference programme, library catalogue, digital exhibition. Palette decisions delegated by owner; no additional approval round.
SIGNATURE: On entering the viewport, visible event siblings arrive in batches of at most three, 70 ms apart over 440 ms, once only. Content remains visible without JavaScript; reduced motion skips entrances and preserves control state feedback. Keyboard focus cancels motion on the active card.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
