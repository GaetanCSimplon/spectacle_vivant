# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
- **Primary:** self-produced musicians, duos and collectives, small companies and loi 1901 associations in live performance (mostly music) who put on a few to a few dozen gigs a year **without an administrator**. One person (often the artist) does booking, contracts, invoicing, logistics and payroll preparation alone, at a desk, between rehearsals and tours.
- **Secondary:** a "member" of the structure (production help) with restricted access; the promoter (organisateur) and team members, who only see public pages reached by secret link (roadmap, completion forms, team space), often on a phone.
- Users are not administrators or accountants and have little web vocabulary.

## Product Purpose
Manage gigs ("dates") from booking to payment in one place: cession contract (PDF), quote and invoice, roadmap (feuille de route), payments and expenses, team and payroll preparation ("Social"). Success: a new user is productive in under 5 minutes, enters a gig once, and the documents follow.

## Positioning
Built for the artist-entrepreneur and the micro-structure, not for institutions (Orfeo, Bob Booking are too heavy). Each gig is the central object, followed through four volets: C · Contrats, B · Budget, S · Social, R · Régie. A copilot (Radar, "Ce qui coince") watches the facts and warns without blocking.

## Operating Context
- Signed-in screens are used on a computer (desktop-first, 1280–1920 px); public pages must work at 375 px.
- Real artifacts: cession contract, quote, invoice, credit note, roadmap, monthly payroll handoff ("Navette sociale") to a payroll provider (GUSO or accountant).
- French interface, trade vocabulary: date, cachet, cession, feuille de route, organisateur, lieu.

## Capabilities and Constraints
- Django templates + HTMX + Alpine.js + Tailwind (no SPA, no heavy JS library). Server-rendered fragments.
- Issued invoices are immutable; signed contracts keep a frozen PDF; amounts to the cent.
- No social-charge computation, no maps/itineraries, no ticketing (out of scope).
- Tenant isolation is the first priority; no personal data in logs.

## Brand Commitments
- Name: **Bòrd Pro** (with the accent; never "Bord Pro"). Slogan: « Prenez le contrôle de votre tournée. »
- Voice: direct, short sentences, action verbs, formal "vous". Avoid: "assistant", "carnet de route", maritime metaphors, show-business clichés, "solution innovante".
- Warm without being amateur; professional without being austere.
- Colors kept: Nuit #102440, Corail #FF695B (primary action, navy text on it), Océan #007299, Crème #F5F2EA, Bleu clair #E2F1F6, plus state colors. Fonts kept: Archivo (titles), Instrument Sans (text), IBM Plex Mono (dates, times, amounts).
- Logos from the graphic designer, never modified: new set of 2026-11-29 in `docs/produit/sources-associees/logos-11-29-2026/`.
- A color never carries meaning alone (icon + word). No microphones, music notes, curtains or guitars as icons.
- Contract, quote and invoice PDFs are the user's documents and do not carry the Bòrd Pro look.

## Evidence on Hand
- Demo data: `python manage.py seed_demo` (fictional company "Compagnie des Nuits d'été", 15 dates).
- Partner mockups: `docs/produit/sources-associees/maquettes/` (mes dates, équipe, navette sociale, fiche date).
- Previous UX/UI audit: `docs/produit/sources-associees/Bord-Pro_Audit-UX-UI_2026-11-12.md`.
- No real customer testimonials or usage metrics yet.

## Product Principles
1. Radical simplicity: fewer choices on screen, trade vocabulary, no accounting jargon.
2. The gig is the center: everything is reachable from it, and its progress is visible at a glance.
3. Warn, never block: alerts inform; serious cases ask for confirmation.
4. What is issued is frozen and traceable.
5. Desktop work screens, phone-friendly public pages.

## Accessibility & Inclusion
WCAG AA contrast checked by test (`test_brand_contrast.py`); 48 px touch targets; visible focus ring (3 px); status = icon + word.
