---
version: 1
slug: "templates-gigs-gig-detail-html"
primary_target: "templates/gigs/gig_detail.html"
related_targets: []
---

# Fiche date (/dates/<id>/)

Mode: Operate. Audience: artist or small-structure admin, at a desk, preparing one gig. Job: see where the gig stands and do the next thing. Constraints: one coral action per screen; status = icon + word; Django + HTMX, no SPA; volet detail stays on the page (deep links #contrats, #budget, #social, #regie from the sidebar).

Decisions (2026-11-29): tone "affirmé" (navy header band, volet colours as full tiles and section headers). Header is a plain rounded box, NOT a ticket (no notches, no perforation). Width: max 1280 px recommended, to confirm.

## Direction contract
THESIS: the date is a header box and a to-do list, not a stack of same-weight cards; refuses the generic admin page of white boxes with hairlines.
OWN-WORLD: navy header box with a cream date block and a progress column carrying the C/B/S/R progress; tinted ground (#EEF1F5) under white work surfaces; volet colours own whole tiles and section headers; mono only for dates and amounts.
STORY: the visitor sees the date at a glance, reads one ordered list of what to do across volets, acts on the first item, and drops to a volet's detail only when needed.
FIRST VIEWPORT: ticket band full width at top; below, left two thirds the "À faire pour cette date" list (first item highlighted with the only coral button), right third four volet tiles 2x2 linking to the sections, then contacts.
FORM: dealt structure 7 of 7 (lead), seed:d4c4f3826f33d334.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
